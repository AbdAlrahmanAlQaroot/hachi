"""Regression tests ensuring async gateway routes offload blocking work (BB-336)."""

from __future__ import annotations

import threading
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

from fastapi.testclient import TestClient

from hachi.gateway.control_plane import GatewayControlPlane
from hachi.gateway.fastapi_app import create_gateway_app


def _make_loop_tracking_app(cp: GatewayControlPlane) -> tuple[Any, list[int]]:
    app = create_gateway_app(cp, auth_token="offload-tok")
    loop_threads: list[int] = []

    @app.middleware("http")
    async def _capture_loop_thread(request: Any, call_next: Any) -> Any:
        loop_threads.append(threading.get_ident())
        return await call_next(request)

    return app, loop_threads


_HEADERS = {"Authorization": "Bearer offload-tok"}


class TestSessionRoutesEventLoopOffload:
    """Session stream preflight, SSE polling, state, cleanup, and always-allow stay off loop."""

    def test_stream_preflight_and_poll_run_off_event_loop(self) -> None:
        event_threads: list[int] = []

        def _read_events(session_id: str, after: int, limit: int) -> list[Any]:
            del session_id, after, limit
            event_threads.append(threading.get_ident())
            return []

        cp = GatewayControlPlane(read_events=_read_events)
        sid = cp.create_session(client_id="c1", surface="web")["session_id"]
        app, loop_threads = _make_loop_tracking_app(cp)

        with TestClient(app) as client:
            resp = client.get(
                f"/sessions/{sid}/stream?poll_interval=0&max_idle_cycles=1",
                headers=_HEADERS,
            )
            assert resp.status_code == 200

        # Preflight read_session_events + at least one SSE poll ran off the event loop.
        assert len(event_threads) >= 2
        assert all(tid != loop_threads[-1] for tid in event_threads)

    def test_get_session_always_allow_and_cleanup_run_off_event_loop(self) -> None:
        state_threads: list[int] = []
        allow_threads: list[int] = []
        cleanup_threads: list[int] = []

        def _state(session_id: str) -> dict[str, Any]:
            state_threads.append(threading.get_ident())
            return {"session_id": session_id, "status": "active"}

        def _always_allow(session_id: str, req: str, action: str) -> dict[str, Any]:
            del session_id, req, action
            allow_threads.append(threading.get_ident())
            return {"ok": True}

        def _delete_empty() -> int:
            cleanup_threads.append(threading.get_ident())
            return 2

        cp = GatewayControlPlane(get_session_state=_state, add_always_allow=_always_allow)
        sid = cp.create_session(client_id="c1", surface="web")["session_id"]
        app, loop_threads = _make_loop_tracking_app(cp)

        fake_shared = SimpleNamespace(
            session_store=SimpleNamespace(delete_empty_sessions=_delete_empty)
        )
        with (
            patch(
                "hachi.gateway.shared_services.ProcessSharedServices.instance",
                return_value=fake_shared,
            ),
            TestClient(app) as client,
        ):
            assert client.get(f"/sessions/{sid}", headers=_HEADERS).status_code == 200
            assert state_threads and state_threads[-1] != loop_threads[-1]

            allow_resp = client.post(
                f"/sessions/{sid}/permissions/always-allow",
                json={"request": "read_file", "action": "read"},
                headers=_HEADERS,
            )
            assert allow_resp.status_code == 200
            assert allow_threads and allow_threads[-1] != loop_threads[-1]

            cleanup_resp = client.post("/sessions/cleanup-empty", headers=_HEADERS)
            assert cleanup_resp.status_code == 200
            assert cleanup_resp.json() == {"removed": 2}
            assert cleanup_threads and cleanup_threads[-1] != loop_threads[-1]


class TestRuntimeRoutesEventLoopOffload:
    """Async /runtime, /jobs, /permissions/audit, /subagents, and /schedules routes offload I/O."""

    def test_runtime_report_audit_schedule_and_secret_routes_run_off_event_loop(self) -> None:
        recorded: dict[str, int] = {}

        def _record(name: str, value: Any) -> Any:
            def _handler(*_args: Any, **_kwargs: Any) -> Any:
                recorded[name] = threading.get_ident()
                return value

            return _handler

        cp = GatewayControlPlane(
            get_runtime_events=_record("runtime_events", []),
            get_mcp_inventory=_record("mcp_inventory", {"servers": []}),
            list_secret_names=_record("secrets", {"names": []}),
            store_secret=_record("store_secret", {"ok": True}),
            delete_secret=_record("delete_secret", {"ok": True}),
            get_active_jobs=_record("active_jobs", []),
            get_failed_jobs=_record("failed_jobs", []),
            get_permission_audit=_record("permission_audit", []),
            get_subagent_reports=_record("subagent_reports", []),
            list_schedules=_record("schedules", []),
            cancel_schedule=_record("cancel_schedule", {"ok": True}),
            toggle_schedule=_record("toggle_schedule", {"ok": True}),
            run_schedule_now=_record("run_schedule_now", {"ok": True}),
            set_mcp_enabled=_record("set_mcp_enabled", {"ok": True}),
            delete_mcp_server=_record("delete_mcp_server", {"ok": True}),
        )
        app, loop_threads = _make_loop_tracking_app(cp)

        get_endpoints = [
            ("/runtime/events", "runtime_events"),
            ("/runtime/mcp/inventory", "mcp_inventory"),
            ("/runtime/secrets", "secrets"),
            ("/jobs/active", "active_jobs"),
            ("/jobs/failed", "failed_jobs"),
            ("/permissions/audit", "permission_audit"),
            ("/subagents/reports", "subagent_reports"),
            ("/schedules", "schedules"),
        ]

        with TestClient(app) as client:
            for path, key in get_endpoints:
                resp = client.get(path, headers=_HEADERS)
                assert resp.status_code == 200, f"{path} returned {resp.status_code}"
                assert recorded[key] != loop_threads[-1], (
                    f"{path} ran synchronously on the event-loop thread"
                )

            mutations = [
                ("POST", "/runtime/secrets", {"name": "demo", "value": "val"}, "store_secret"),
                ("DELETE", "/runtime/secrets/demo", None, "delete_secret"),
                ("POST", "/runtime/mcp/demo/enable", None, "set_mcp_enabled"),
                ("DELETE", "/runtime/mcp/demo", None, "delete_mcp_server"),
                ("PUT", "/schedules/sched-1/enabled", {"enabled": False}, "toggle_schedule"),
                ("POST", "/schedules/sched-1/run-now", None, "run_schedule_now"),
                ("DELETE", "/schedules/sched-1", None, "cancel_schedule"),
            ]
            for method, path, body, key in mutations:
                resp = client.request(method, path, json=body, headers=_HEADERS)
                assert resp.status_code == 200, f"{method} {path} returned {resp.status_code}"
                assert recorded[key] != loop_threads[-1], (
                    f"{method} {path} ran synchronously on the event-loop thread"
                )
