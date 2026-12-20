"""Session ownership persistence helpers and mixin for the in-process gateway runtime."""

from __future__ import annotations

import threading
from collections.abc import Callable
from typing import TYPE_CHECKING, Any, TypeVar

from hachi.core.sessions import SessionStore

if TYPE_CHECKING:
    from hachi.gateway.orchestrator import AgentSession

_T = TypeVar("_T")


def run_with_session_store(
    agents_lock: threading.Lock,
    agents: dict[str, AgentSession],
    get_paths_fn: Callable[[], Any],
    fn: Callable[[SessionStore], _T],
    *,
    create_if_missing: bool = True,
) -> _T | None:
    """Run *fn* using a live agent's SessionStore or a single cold-boot SessionStore."""
    with agents_lock:
        stores = [getattr(agent, "_session_store", None) for agent in agents.values()]
    for live_store in stores:
        if isinstance(live_store, SessionStore):
            return fn(live_store)

    db_path = get_paths_fn().sessions_db
    if not create_if_missing and not db_path.exists():
        return None
    store = SessionStore(db_path=str(db_path))
    try:
        return fn(store)
    finally:
        store.shutdown()


class _OwnershipMixin:
    """Persist and look up session owner token hashes across live and cold restarts."""

    _agents: dict[str, AgentSession]
    _agents_lock: threading.Lock

    if TYPE_CHECKING:

        def _with_session_store(
            self, fn: Callable[[SessionStore], _T], *, create_if_missing: bool = True
        ) -> _T | None: ...

    def set_session_owner(self, session_id: str, owner_token_hash: str) -> str | None:
        """Persist *owner_token_hash* for the live agent or an existing stored session.

        Args:
            session_id: Gateway connection ID or persisted SessionStore row ID.
            owner_token_hash: Hex-encoded SHA-256 digest of the caller bearer token.

        Returns:
            The persisted SessionStore ID when stamped, else None.
        """
        with self._agents_lock:
            agent = self._agents.get(session_id)
        if agent is not None:
            setter = getattr(agent, "set_session_owner", None)
            if callable(setter):
                persisted = setter(owner_token_hash)
                if isinstance(persisted, str) and persisted:
                    return persisted

        def _write(store: SessionStore) -> str:
            store.set_session_owner(session_id, owner_token_hash)
            return session_id

        return self._with_session_store(_write, create_if_missing=False)

    def get_session_owner(self, session_id: str) -> str | None:
        """Return the persisted owner token hash for *session_id*, or None.

        Args:
            session_id: Persisted SessionStore ID or session identifier to inspect.

        Returns:
            Hex-encoded SHA-256 digest if set, or None for unowned/legacy sessions.
        """
        return self._with_session_store(
            lambda store: store.get_session_owner(session_id),
            create_if_missing=False,
        )

    def get_all_session_owners(self) -> dict[str, str]:
        """Return all persisted ``{session_id: owner_token_hash}`` mappings in one query."""
        owners = self._with_session_store(
            lambda store: store.get_all_session_owners(),
            create_if_missing=False,
        )
        return owners if owners is not None else {}
