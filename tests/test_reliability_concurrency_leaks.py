"""Regression tests for Batch B reliability, concurrency, and resource-leak fixes."""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from hachi.cli.commands.backup import _restore_file
from hachi.core.agent import ExecutionLoop, SubAgentMemory, SubAgentRuntime, ToolRegistry
from hachi.core.llm import BaseLLMClient, LLMResponse, Message, TokenUsage, ToolCall
from hachi.core.memory._writer import MemoryNode, MemoryWriter
from hachi.core.storage._files import FileMeta, FileMetaStore
from hachi.gateway.control_plane import GatewayControlPlane
from hachi.gateway.fastapi_app import create_gateway_app
from hachi.gateway.orchestrator import _start_eval_report_scheduler, _start_timeout_sweep
from hachi.gateway.shared_services import ProcessSharedServices
from hachi.tools.delegation_tools import _make_delegate_parallel_tasks


class _ScriptedLLM(BaseLLMClient):
    def __init__(self, responses: list[LLMResponse]) -> None:
        self._responses = list(responses)
        self.calls = 0

    def generate(
        self,
        messages: list[Message],
        system_prompt: str = "",
        tools: list[dict[str, Any]] | None = None,
        system_blocks: list[dict[str, Any]] | None = None,
        dynamic_system: str = "",
    ) -> LLMResponse:
        idx = min(self.calls, len(self._responses) - 1)
        self.calls += 1
        return self._responses[idx]

    @property
    def model_name(self) -> str:
        return "scripted-test"


def _schema(name: str) -> dict[str, Any]:
    return {
        "name": name,
        "description": f"Test tool {name}",
        "input_schema": {"type": "object", "properties": {"x": {"type": "string"}}},
    }


class TestExecutionLoopSafetyGuards:
    def test_doom_loop_blocks_third_consecutive_identical_tool_call(self) -> None:
        executed = 0

        def flaky(x: str = "") -> str:
            nonlocal executed
            executed += 1
            return f"ran:{x}"

        reg = ToolRegistry()
        reg.register(_schema("flaky"), flaky)
        llm = _ScriptedLLM(
            [
                LLMResponse(
                    content="",
                    tool_calls=[ToolCall(id="c1", name="flaky", input={"x": "same"})],
                    usage=TokenUsage(),
                ),
                LLMResponse(
                    content="",
                    tool_calls=[ToolCall(id="c2", name="flaky", input={"x": "same"})],
                    usage=TokenUsage(),
                ),
                LLMResponse(
                    content="",
                    tool_calls=[ToolCall(id="c3", name="flaky", input={"x": "same"})],
                    usage=TokenUsage(),
                ),
                LLMResponse(content="Stopped retrying.", usage=TokenUsage()),
            ]
        )
        loop = ExecutionLoop(llm_client=llm, registry=reg, memory=SubAgentMemory())
        try:
            loop.add_user_message("run")
            reply = loop.run(max_iterations=6)
        finally:
            loop.shutdown(wait=False)

        assert reply == "Stopped retrying."
        assert executed == 2

    def test_per_turn_tool_call_cap_stops_runaway_fanout(self) -> None:
        executed = 0

        def ping(x: str = "") -> str:
            nonlocal executed
            executed += 1
            return f"pong:{x}"

        reg = ToolRegistry()
        reg.register(_schema("ping"), ping)
        batch = [ToolCall(id=f"c{i}", name="ping", input={"x": str(i)}) for i in range(5)]
        llm = _ScriptedLLM(
            [
                LLMResponse(content="", tool_calls=batch, usage=TokenUsage()),
                LLMResponse(content="Done.", usage=TokenUsage()),
            ]
        )
        loop = ExecutionLoop(llm_client=llm, registry=reg, memory=SubAgentMemory())
        loop.max_tool_calls_per_turn = 3
        try:
            loop.add_user_message("fanout")
            reply = loop.run(max_iterations=4)
        finally:
            loop.shutdown(wait=False)

        assert reply == "Done."
        assert executed == 3

    def test_hung_tool_times_out_promptly(self) -> None:
        release = threading.Event()

        def hang(x: str = "") -> str:
            release.wait(timeout=5.0)
            return "too-late"

        reg = ToolRegistry()
        reg.register(_schema("hang"), hang)
        llm = _ScriptedLLM(
            [
                LLMResponse(
                    content="",
                    tool_calls=[ToolCall(id="c1", name="hang", input={"x": "1"})],
                    usage=TokenUsage(),
                ),
                LLMResponse(content="Recovered after timeout.", usage=TokenUsage()),
            ]
        )
        loop = ExecutionLoop(llm_client=llm, registry=reg, memory=SubAgentMemory())
        loop.per_tool_timeout_seconds = 0.2
        start = time.monotonic()
        try:
            loop.add_user_message("run hung tool")
            reply = loop.run(max_iterations=4)
        finally:
            release.set()
            loop.shutdown(wait=False)

        elapsed = time.monotonic() - start
        assert reply == "Recovered after timeout."
        assert elapsed < 2.0


class TestSubAgentAndDelegationLeaks:
    def test_sub_agent_shuts_down_loop_and_forwards_timeout(self) -> None:
        llm = _ScriptedLLM([LLMResponse(content="All good.", usage=TokenUsage())])
        reg = ToolRegistry()
        runtime = SubAgentRuntime(
            role="researcher",
            task="check status",
            llm_client=llm,
            tool_registry=reg,
            timeout_seconds=17.0,
        )
        seen: dict[str, Any] = {}
        orig_shutdown = ExecutionLoop.shutdown

        def spy_shutdown(self: ExecutionLoop, wait: bool = True) -> None:
            seen["max_wall_seconds"] = self.max_wall_seconds
            seen["shutdown_called"] = True
            orig_shutdown(self, wait=wait)

        with patch.object(ExecutionLoop, "shutdown", spy_shutdown):
            report = runtime.run()

        assert report.summary == "All good."
        assert seen.get("shutdown_called") is True
        assert seen.get("max_wall_seconds") == 17.0

    def test_parallel_delegation_does_not_block_after_timeout(self) -> None:
        release = threading.Event()

        def slow_single(role: str, task: str, context: str = "") -> str:
            release.wait(timeout=5.0)
            return "slow"

        with patch(
            "hachi.tools.delegation_tools._make_delegate_task",
            return_value=slow_single,
        ):
            fn = _make_delegate_parallel_tasks(
                parent_registry=ToolRegistry(),
                sub_agent_llm=_ScriptedLLM([]),
            )
            start = time.monotonic()
            try:
                raw = fn(tasks=[{"role": "researcher", "task": "slow task"}], timeout_sec=0.2)
            finally:
                release.set()
            elapsed = time.monotonic() - start

        payload = json.loads(raw)
        assert payload["results"][0]["status"] == "timeout"
        assert elapsed < 1.5


class TestMemoryWriterConcurrency:
    def test_concurrent_writes_preserve_all_nodes_atomically(self, tmp_path: Path) -> None:
        writer = MemoryWriter(tmp_path)
        barrier = threading.Barrier(8)
        errors: list[Exception] = []

        def worker(i: int) -> None:
            try:
                barrier.wait(timeout=5.0)
                writer.write_nodes(
                    [
                        MemoryNode(
                            name=f"fact-{i}",
                            role="fact",
                            dense=f"Fact number {i}",
                            keywords=["concurrent"],
                        )
                    ]
                )
            except Exception as exc:  # pragma: no cover - captured for assertion
                errors.append(exc)

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=10.0)

        assert errors == []
        content = (tmp_path / "core_memory.og").read_text(encoding="utf-8")
        for i in range(8):
            assert f"::node[fact-{i}]" in content
            assert f"Fact number {i}" in content


class TestSqliteLeaksAndBackupRestore:
    def test_file_meta_store_enables_wal_and_closes_connections(self, tmp_path: Path) -> None:
        db_path = tmp_path / "files.db"
        store = FileMetaStore(db_path)

        with sqlite3.connect(str(db_path)) as check_conn:
            mode = check_conn.execute("PRAGMA journal_mode").fetchone()[0]
        assert str(mode).lower() == "wal"

        closed = 0
        orig_connect = store._connect

        class _TrackingConn:
            def __init__(self, inner: sqlite3.Connection) -> None:
                self._inner = inner

            def __getattr__(self, name: str) -> Any:
                return getattr(self._inner, name)

            def __enter__(self) -> sqlite3.Connection:
                return self._inner.__enter__()

            def __exit__(self, *args: Any) -> Any:
                return self._inner.__exit__(*args)

            def close(self) -> None:
                nonlocal closed
                closed += 1
                self._inner.close()

        with patch.object(store, "_connect", side_effect=lambda: _TrackingConn(orig_connect())):
            store.save(FileMeta(file_id="f1", name="a.txt", media_type="text/plain", size=3))
            assert store.get("f1") is not None
            assert len(store.list_all()) == 1
            store.update_status("f1", "stored")

        assert closed == 4

    def test_runs_routes_close_store_on_each_request(self) -> None:
        closed = 0

        class _FakeRunStore:
            def list_all(self, limit: int = 100) -> list[Any]:
                return []

            def get(self, run_id: str) -> None:
                return None

            def close(self) -> None:
                nonlocal closed
                closed += 1

        cp = GatewayControlPlane()
        app = create_gateway_app(cp, auth_token="tok")
        with (
            patch("hachi.core.runtime.store.RunStateStore", return_value=_FakeRunStore()),
            TestClient(app) as client,
        ):
            assert client.get("/runs", headers={"Authorization": "Bearer tok"}).status_code == 200
            assert (
                client.get("/runs/missing", headers={"Authorization": "Bearer tok"}).status_code
                == 404
            )
            assert (
                client.delete("/runs/missing", headers={"Authorization": "Bearer tok"}).status_code
                == 404
            )

        assert closed == 3

    def test_restore_file_removes_stale_wal_and_shm_sidecars(self, tmp_path: Path) -> None:
        backup_db = tmp_path / "backup.db"
        live_db = tmp_path / "sessions.db"
        backup_db.write_bytes(b"clean-db-bytes")
        live_db.write_bytes(b"old-db-bytes")
        wal = Path(f"{live_db}-wal")
        shm = Path(f"{live_db}-shm")
        wal.write_bytes(b"stale-wal-frames")
        shm.write_bytes(b"stale-shm-index")

        _restore_file(backup_db, live_db)

        assert live_db.read_bytes() == b"clean-db-bytes"
        assert not wal.exists()
        assert not shm.exists()


class TestBackgroundDaemonSingletonGuard:
    def test_timeout_sweep_and_eval_scheduler_start_once_per_shared_services(self) -> None:
        shared = ProcessSharedServices(
            skill_engine=MagicMock(),
            mcp_manager=MagicMock(),
            graph_index=None,
            memory_writer=None,
            brain_dir="/tmp/brain",
        )
        started_threads: list[str] = []

        class _FakeThread:
            def __init__(self, target: Any, name: str, daemon: bool) -> None:
                self._name = name

            def start(self) -> None:
                started_threads.append(self._name)

        settings = MagicMock(interval_seconds=60, limit=50)
        paths = MagicMock(state_dir=Path("/tmp"))

        with patch("threading.Thread", _FakeThread):
            _start_timeout_sweep(MagicMock(), None, MagicMock(), shared=shared)
            _start_timeout_sweep(MagicMock(), None, MagicMock(), shared=shared)
            _start_eval_report_scheduler(MagicMock(), paths, settings, MagicMock(), shared=shared)
            _start_eval_report_scheduler(MagicMock(), paths, settings, MagicMock(), shared=shared)

        assert started_threads == ["hachi-timeout-sweep", "hachi-eval-report"]
