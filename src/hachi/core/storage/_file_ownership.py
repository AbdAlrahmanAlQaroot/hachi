"""Per-caller ownership table helpers for ``FileMetaStore`` (BB-252).

Ownership is stored in a dedicated ``file_owners(file_id, owner_token_hash)``
table rather than a single column on ``files``. Content-addressed ``file_id``
values deduplicate identical uploads across callers, so a join table grants
each uploader access without evicting prior owners or exposing token hashes on
``FileMeta`` JSON responses.
"""

from __future__ import annotations

import contextlib
import secrets
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Sequence

_FILE_OWNERS_SCHEMA = """
CREATE TABLE IF NOT EXISTS file_owners (
    file_id          TEXT NOT NULL,
    owner_token_hash TEXT NOT NULL,
    PRIMARY KEY (file_id, owner_token_hash)
)
"""


def ensure_owner_table(conn: sqlite3.Connection) -> None:
    """Create the ``file_owners`` table if it does not already exist."""
    conn.execute(_FILE_OWNERS_SCHEMA)


def record_file_owner(
    conn: sqlite3.Connection,
    file_id: str,
    owner_token_hash: str | None,
) -> None:
    """Associate *owner_token_hash* with *file_id* when an owner hash is provided."""
    if owner_token_hash is None:
        return
    conn.execute(
        "INSERT OR IGNORE INTO file_owners (file_id, owner_token_hash) VALUES (?, ?)",
        (file_id, owner_token_hash),
    )


def is_file_accessible(
    conn: sqlite3.Connection,
    file_id: str,
    caller_hash: str | None,
) -> bool:
    """Return True when *caller_hash* may access *file_id*, closing *conn*."""
    with contextlib.closing(conn):
        if caller_hash is None:
            return True
        rows = conn.execute(
            "SELECT owner_token_hash FROM file_owners WHERE file_id = ?",
            (file_id,),
        ).fetchall()
        if not rows:
            return True
        return any(secrets.compare_digest(str(row[0]), caller_hash) for row in rows)


def filter_accessible_rows(
    conn: sqlite3.Connection,
    rows: Sequence[sqlite3.Row],
    caller_hash: str | None,
) -> list[sqlite3.Row]:
    """Return the subset of ``files`` *rows* visible to *caller_hash*."""
    if caller_hash is None or not rows:
        return list(rows)
    owner_rows = conn.execute("SELECT file_id, owner_token_hash FROM file_owners").fetchall()
    owners_by_file: dict[str, list[str]] = {}
    for owner_row in owner_rows:
        owners_by_file.setdefault(str(owner_row[0]), []).append(str(owner_row[1]))
    accessible: list[sqlite3.Row] = []
    for row in rows:
        owners = owners_by_file.get(str(row["file_id"]))
        if not owners or any(secrets.compare_digest(owner, caller_hash) for owner in owners):
            accessible.append(row)
    return accessible
