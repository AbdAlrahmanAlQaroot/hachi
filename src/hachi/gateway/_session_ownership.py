"""Persistence and in-memory cache helpers for gateway session ownership."""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Protocol


class SessionOwnerStore(Protocol):
    """Minimal SessionStore protocol needed for durable session ownership."""

    def set_session_owner(self, session_id: str, owner_token_hash: str) -> None:
        """Persist the owner token hash for a session."""

    def get_session_owner(self, session_id: str) -> str | None:
        """Return the persisted owner token hash for a session, or None."""


@dataclass
class OwnerAccess:
    """Thread-safe ownership cache backed by durable callbacks."""

    writer: Callable[[str, str], str | None] | None = None
    reader: Callable[[str], str | None] | None = None
    bulk_reader: Callable[[], dict[str, str]] | None = None
    _lock: threading.Lock = field(default_factory=threading.Lock, init=False, repr=False)
    _cache: dict[str, str | None] = field(default_factory=dict, init=False, repr=False)
    _hydrated: bool = field(default=False, init=False, repr=False)

    def write(self, session_id: str, owner_token_hash: str) -> None:
        """Persist the owner hash and update the in-memory cache."""
        persisted_id: str | None = None
        if self.writer is not None:
            persisted_id = self.writer(session_id, owner_token_hash)
        with self._lock:
            self._cache[session_id] = owner_token_hash
            if isinstance(persisted_id, str) and persisted_id:
                self._cache[persisted_id] = owner_token_hash

    def evict(self, session_id: str) -> None:
        """Remove a closed or deleted session from the ownership cache."""
        with self._lock:
            self._cache.pop(session_id, None)

    def refresh(self, *, force: bool = True) -> None:
        """Hydrate or refresh the in-memory ownership cache from bulk storage."""
        if self.bulk_reader is None:
            return
        with self._lock:
            if not force and self._hydrated:
                return
        owners = self.bulk_reader()
        with self._lock:
            self._cache.clear()
            self._cache.update(owners)
            self._hydrated = True

    def read(self, session_id: str, record: dict[str, Any] | None) -> str | None:
        """Return the live connection owner hash or look it up in the hydrated cache."""
        owner = record.get("owner_token_hash") if record is not None else None
        if isinstance(owner, str):
            return owner
        with self._lock:
            if session_id in self._cache:
                return self._cache[session_id]
            hydrated = self._hydrated
        if hydrated:
            return None
        if self.bulk_reader is not None:
            self.refresh(force=False)
            with self._lock:
                return self._cache.get(session_id)
        if self.reader is None:
            return None
        resolved = self.reader(session_id)
        with self._lock:
            self._cache[session_id] = resolved
        return resolved


def build_owner_access(
    set_handler: Callable[[str, str], str | None] | None,
    get_handler: Callable[[str], str | None] | None,
    session_store: SessionOwnerStore | None,
    *,
    bulk_reader: Callable[[], dict[str, str]] | None = None,
) -> OwnerAccess:
    """Construct an :class:`OwnerAccess` from explicit callbacks or a SessionStore.

    Args:
        set_handler: Optional runtime callback that persists owner hashes.
        get_handler: Optional runtime callback that looks up a single owner hash.
        session_store: Optional SessionStore fallback when callbacks are unset.
        bulk_reader: Optional callback returning all persisted ``{id: hash}`` pairs.

    Returns:
        Configured :class:`OwnerAccess` cache wrapper.
    """
    writer = set_handler
    reader = get_handler
    resolved_bulk = bulk_reader
    if session_store is not None:
        if writer is None:

            def _write_store(sid: str, owner_hash: str) -> str:
                session_store.set_session_owner(sid, owner_hash)
                return sid

            writer = _write_store
        if reader is None:
            reader = session_store.get_session_owner
        if resolved_bulk is None:
            bulk_attr = getattr(session_store, "get_all_session_owners", None)
            if callable(bulk_attr):
                resolved_bulk = bulk_attr
    return OwnerAccess(writer=writer, reader=reader, bulk_reader=resolved_bulk)
