"""Bounded streaming hash and spool helpers for file uploads (BB-254).

Keeps upload memory bounded regardless of file size or concurrency:
- Seekable streams starting at offset 0 are hashed in 64 KiB chunks in place
  without copying the payload into memory or duplicating it on disk.
- Non-seekable streams (or seekable streams not at offset 0) spill cleanly into
  a bounded ``tempfile.SpooledTemporaryFile`` that is always closed on exit.
"""

from __future__ import annotations

import contextlib
import hashlib
import tempfile
from typing import IO, TYPE_CHECKING, cast

from hachi.core.errors import HachiError

if TYPE_CHECKING:
    from collections.abc import Iterator

SPOOL_CHUNK_BYTES = 64 * 1024
DEFAULT_SPOOL_MEMORY_LIMIT = 1024 * 1024


class FileTooLargeError(HachiError, ValueError):
    """Raised when an uploaded stream exceeds the configured byte limit."""

    def __init__(self, max_size_bytes: int) -> None:
        """Create an error reporting the enforced maximum byte cap."""
        super().__init__(
            f"File exceeds maximum allowed size ({max_size_bytes} bytes)",
            code="storage.file_too_large",
            http_status=413,
            context={"max_size_bytes": max_size_bytes},
        )


def _is_seekable_at_start(data: IO[bytes]) -> bool:
    """Return True when *data* supports seeking and is currently at offset 0."""
    try:
        return bool(data.seekable()) and data.tell() == 0
    except (OSError, ValueError):
        return False


def _hash_in_place(data: IO[bytes], max_size_bytes: int) -> tuple[str, int]:
    """Hash a seekable stream starting at offset 0 in 64 KiB chunks, then rewind."""
    digest = hashlib.sha256()
    size = 0
    while True:
        chunk = data.read(SPOOL_CHUNK_BYTES)
        if not chunk:
            break
        size += len(chunk)
        if size > max_size_bytes:
            raise FileTooLargeError(max_size_bytes)
        digest.update(chunk)
    data.seek(0)
    return digest.hexdigest(), size


@contextlib.contextmanager
def spool_and_hash(
    data: IO[bytes],
    *,
    max_size_bytes: int,
    memory_limit_bytes: int = DEFAULT_SPOOL_MEMORY_LIMIT,
) -> Iterator[tuple[str, int, IO[bytes]]]:
    """Hash *data* in bounded chunks and yield ``(sha256_hex, size, seekable_stream)``.

    Args:
        data: Input binary stream (seekable or non-seekable).
        max_size_bytes: Hard size ceiling enforced incrementally per chunk.
        memory_limit_bytes: Max bytes retained in RAM before spilling to disk.

    Yields:
        Tuple of ``(file_id, byte_count, stream)`` with *stream* rewound to 0.

    Raises:
        FileTooLargeError: Immediately once cumulative bytes exceed *max_size_bytes*.
    """
    if _is_seekable_at_start(data):
        file_id, size = _hash_in_place(data, max_size_bytes)
        yield file_id, size, data
        return

    with tempfile.SpooledTemporaryFile(max_size=memory_limit_bytes, mode="w+b") as spooled:
        digest = hashlib.sha256()
        size = 0
        while True:
            chunk = data.read(SPOOL_CHUNK_BYTES)
            if not chunk:
                break
            size += len(chunk)
            if size > max_size_bytes:
                raise FileTooLargeError(max_size_bytes)
            digest.update(chunk)
            spooled.write(chunk)
        spooled.seek(0)
        yield digest.hexdigest(), size, cast("IO[bytes]", spooled)
