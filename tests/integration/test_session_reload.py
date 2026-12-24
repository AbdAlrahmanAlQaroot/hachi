"""A provider change reboots live agents without losing their conversations."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from hachi.cli.gateway_runtime import _InProcessGatewayRuntime
from hachi.core.agent import ExecutionLoop, ToolRegistry
from hachi.core.llm import CostTracker, LLMResponse, Message
from hachi.core.memory import MemoryManager
from hachi.core.sessions import SessionStore
from hachi.gateway.orchestrator import AgentSession
from hachi.gateway.turns import TurnRequest


class _Model:
    """A model double that records what each call was asked to read."""

    def __init__(self) -> None:
        self.seen: list[list[str]] = []
        self.on_call: Callable[[], None] | None = None

    def generate_stream(self, **kwargs: Any) -> Any:
        self.seen.append([str(message.content) for message in kwargs["messages"]])
        if self.on_call is not None:
            hook, self.on_call = self.on_call, None
            hook()
        if False:
            yield ""
        usage = {"input_tokens": 100, "output_tokens": 10}
        return LLMResponse(content="reply", tool_calls=[], stop_reason="end_turn", usage=usage)


def _boot(db_path: str, model: _Model) -> AgentSession:
    memory = MemoryManager(max_active_messages=100)
    client = MagicMock(max_tokens=0)
    client.generate_stream.side_effect = model.generate_stream
    client.generate.return_value = LLMResponse(
        content="title", tool_calls=[], stop_reason="end_turn", usage={}
    )
    loop = ExecutionLoop(
        llm_client=client,
        registry=ToolRegistry(),
        memory=memory,
        base_system_prompt="system",
        cost_tracker=CostTracker(),
    )
    skill_engine = MagicMock()
    skill_engine.search.return_value = []
    mcp_manager = MagicMock()
    mcp_manager.get_tools.return_value = []
    session = AgentSession(
        loop=loop,
        skill_engine=skill_engine,
        memory=memory,
        integrations=MagicMock(),
        mcp_manager=mcp_manager,
        permission_gate=MagicMock(),
        model_name="test-model",
    )
    session.set_session_store(SessionStore(db_path=db_path), model="test-model")
    return session


@pytest.fixture
def live(tmp_path: Path) -> Iterator[tuple[_InProcessGatewayRuntime, _Model, SessionStore]]:
    db_path = str(tmp_path / "sessions.db")
    model = _Model()
    runtime = _InProcessGatewayRuntime()
    with (
        patch(
            "hachi.cli.gateway_runtime._base.boot_agent",
            side_effect=lambda **_kwargs: _boot(db_path, model),
        ),
        patch("hachi.gateway.provider_admin.remove_provider", return_value={"ok": True}),
    ):
        runtime.register_connection("chat", MagicMock())
        store = SessionStore(db_path=db_path)
        yield runtime, model, store
        runtime.shutdown()
        store.shutdown()


def _transcript(store: SessionStore) -> list[list[str]]:
    return [
        [row["content"] for row in store.get_session_messages(session["id"])]
        for session in store.get_recent_sessions(10)
    ]


def test_a_provider_change_keeps_the_conversation(
    live: tuple[_InProcessGatewayRuntime, _Model, SessionStore],
) -> None:
    runtime, model, store = live
    runtime.chat("chat", "My project is called Lantern.")

    runtime.remove_provider("old")
    runtime.chat("chat", "What is my project called?")

    assert "My project is called Lantern." in model.seen[-1]
    assert _transcript(store) == [
        ["My project is called Lantern.", "reply", "What is my project called?", "reply"]
    ]


def test_a_provider_change_during_a_turn_keeps_that_turn(
    live: tuple[_InProcessGatewayRuntime, _Model, SessionStore],
) -> None:
    runtime, model, store = live
    model.on_call = lambda: runtime.remove_provider("old")

    runtime.chat("chat", "My project is called Lantern.")
    runtime.chat("chat", "What is my project called?")

    assert "My project is called Lantern." in model.seen[-1]
    assert len(_transcript(store)) == 1


def test_a_queued_turn_takes_over_before_it_runs(
    live: tuple[_InProcessGatewayRuntime, _Model, SessionStore],
) -> None:
    runtime, model, store = live
    runtime.chat("chat", "My project is called Lantern.")
    session_lock = runtime._chat_locks["chat"]

    session_lock.acquire()
    runtime.remove_provider("old")
    session_lock.release()
    runtime.chat("chat", "What is my project called?")

    assert "My project is called Lantern." in model.seen[-1]
    assert len(_transcript(store)) == 1


def test_a_turn_from_before_a_provider_change_can_be_rewound(
    live: tuple[_InProcessGatewayRuntime, _Model, SessionStore],
) -> None:
    runtime, model, store = live
    runtime.chat("chat", "My project is called Lantern.", turn=TurnRequest(turn_id="0123abcd"))

    runtime.remove_provider("old")
    runtime.remove_provider("older")
    edited = TurnRequest(turn_id="4567cdef", rewind_to="0123abcd")
    runtime.chat("chat", "My project is called Beacon.", turn=edited)

    assert "My project is called Lantern." not in model.seen[-1]
    assert _transcript(store) == [["My project is called Beacon.", "reply"]]


def test_a_provider_change_keeps_adding_to_the_session_cost(
    live: tuple[_InProcessGatewayRuntime, _Model, SessionStore],
) -> None:
    runtime, _model, store = live
    runtime.chat("chat", "one")

    runtime.remove_provider("old")
    runtime.chat("chat", "two")
    runtime.remove_provider("older")
    runtime.chat("chat", "three")

    assert [session["total_tokens"] for session in store.get_recent_sessions(10)] == [330]


def test_a_shutdown_during_a_turn_after_a_provider_change_leaves_no_empty_session(
    live: tuple[_InProcessGatewayRuntime, _Model, SessionStore],
) -> None:
    runtime, model, store = live

    def change_provider_then_shut_down() -> None:
        runtime.remove_provider("old")
        runtime.shutdown()

    model.on_call = change_provider_then_shut_down
    runtime.chat("chat", "My project is called Lantern.")

    assert store.count_sessions_before("9999") == 1
    assert _transcript(store) == [["My project is called Lantern.", "reply"]]


@pytest.mark.parametrize(
    "new_url,kept", [("https://gemini.test", True), ("https://other.test", False)]
)
def test_only_the_same_provider_gets_its_tool_call_metadata_back(
    live: tuple[_InProcessGatewayRuntime, _Model, SessionStore], new_url: str, kept: bool
) -> None:
    runtime, _model, _store = live
    runtime.chat("chat", "My project is called Lantern.")
    old = runtime._agents["chat"]
    old.loop.llm_client.base_url = "https://gemini.test"
    use = {
        "type": "tool_use",
        "id": "functions.look:0",
        "name": "look",
        "input": {},
        "extra_content": {"google": {"thought_signature": "s"}},
    }
    result = {"type": "tool_result", "tool_use_id": "functions.look:0", "content": "ok"}
    old.memory._history += [
        Message(role="assistant", content=[use]),
        Message(role="user", content=[result]),
    ]
    boot = _boot

    def boot_at_new_url(db_path: str, model: _Model) -> AgentSession:
        session = boot(db_path, model)
        session.loop.llm_client.base_url = new_url
        return session

    with patch(f"{__name__}._boot", side_effect=boot_at_new_url):
        runtime.remove_provider("old")

    assert runtime._agents["chat"] is not old
    carried_use, carried_result = (
        m.content[0] for m in runtime._agents["chat"].memory.history[-2:]
    )
    assert ("extra_content" in carried_use) is kept
    assert (carried_use["id"] == "functions.look:0") is kept
    assert carried_result["tool_use_id"] == carried_use["id"]
