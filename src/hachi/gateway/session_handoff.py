"""Move a live conversation to the agent that replaces its own.

A provider change boots a new ``AgentSession`` for each live session. The new one
continues the old one's stored session and in-memory history instead of starting
an empty conversation.
"""

from __future__ import annotations

import logging
import sqlite3
from typing import TYPE_CHECKING

from hachi.core.llm import make_history_portable, same_endpoint

if TYPE_CHECKING:
    from collections.abc import Sequence

    from hachi.core.agent import ExecutionLoop
    from hachi.core.memory import MemoryManager
    from hachi.core.sessions import SessionStore
    from hachi.gateway.turn_rewind import TurnLog

logger = logging.getLogger(__name__)


class SessionHandoffMixin:
    """AgentSession's side of replacing a live agent."""

    loop: ExecutionLoop
    memory: MemoryManager
    _turn_log: TurnLog
    _session_store: SessionStore | None
    _session_id: str | None
    _title_generated: bool
    _resumed_transcript: list[tuple[str, str]]
    _carried_tokens: int = 0
    _carried_cost_usd: float = 0.0

    def take_over(self, previous: SessionHandoffMixin) -> None:
        """Continue *previous*'s conversation in place of this agent's empty one.

        Call it while neither agent is running a turn. The two swap stored session
        ids, so shutting *previous* down leaves the conversation open.

        Args:
            previous: The agent this one replaces.
        """
        self._session_id, previous._session_id = previous._session_id, self._session_id
        self.memory.carry_over(previous.memory)
        if not same_endpoint(previous.loop.llm_client, self.loop.llm_client):
            make_history_portable(self.memory.history)
        self._turn_log = previous._turn_log
        self._title_generated = previous._title_generated
        self._resumed_transcript = previous._resumed_transcript
        self._carried_tokens = previous._carried_tokens
        self._carried_cost_usd = previous._carried_cost_usd
        if previous.loop.cost_tracker is not None:
            spent = previous.loop.cost_tracker.snapshot()
            self._carried_tokens += spent.total_tokens
            self._carried_cost_usd += spent.estimated_cost_usd
        if self._session_store is not None and previous._session_id is not None:
            self._session_store.delete_session(previous._session_id)


def hand_over(pairs: Sequence[tuple[SessionHandoffMixin, SessionHandoffMixin]]) -> None:
    """Move each conversation from an old agent to its replacement, in order.

    Args:
        pairs: ``(old, new)`` agents, none of them running a turn.
    """
    for old, new in pairs:
        try:
            new.take_over(old)
        except (sqlite3.Error, OSError):
            logger.warning("Failed to hand a conversation to its new agent", exc_info=True)


def abandon_handoffs(pairs: Sequence[tuple[SessionHandoffMixin, SessionHandoffMixin]]) -> None:
    """Delete the empty session each replacement started, when its handoff will never run.

    Args:
        pairs: ``(old, new)`` agents still waiting to hand over.
    """
    for _old, new in pairs:
        if new._session_store is None or new._session_id is None:
            continue
        try:
            new._session_store.delete_session(new._session_id)
        except (sqlite3.Error, OSError):
            logger.warning("Failed to delete an unused session", exc_info=True)
