"""Regression tests for saved-key exfiltration in probe_provider and DNS pinning."""

from __future__ import annotations

import json
from unittest.mock import patch

import httpx

from hachi.core.config import ProviderSettings, ResolvedConfig
from hachi.core.security import ValidationResult
from hachi.gateway import provider_admin
from hachi.jobs.scheduler import Schedule, ScheduleKind, deliver_result


def _make_config_with_openai() -> ResolvedConfig:
    return ResolvedConfig(
        provider=ProviderSettings(kind="anthropic", model="claude-sonnet-4-5"),
        providers={
            "my-openai": ProviderSettings(
                kind="openai-compatible",
                model="gpt-4o",
                base_url="https://api.openai.com/v1",
                api_key_ref="provider.my-openai.api_key",
            )
        },
    )


def test_probe_provider_does_not_send_saved_key_to_different_base_url() -> None:
    """Omitting api_key must never leak a saved provider's key to a caller-chosen host."""
    cfg = _make_config_with_openai()
    captured: list[tuple[str, dict[str, str] | None]] = []

    def fake_get_capped(
        url: str,
        timeout: float,
        headers: dict[str, str] | None = None,
        limit: int = 4_000_000,
        **_kwargs: object,
    ) -> tuple[int, bytes]:
        captured.append((url, headers))
        return 200, json.dumps({"data": [{"id": "gpt-4o"}]}).encode()

    with (
        patch.object(provider_admin, "load_effective_config", return_value=cfg),
        patch.object(provider_admin, "_resolve_key", return_value="sk-secret-saved-token"),
        patch(
            "hachi.gateway._net_guard.socket.getaddrinfo",
            return_value=[(2, 1, 6, "", ("93.184.216.34", 443))],
        ),
        patch.object(provider_admin, "_get_capped", side_effect=fake_get_capped),
    ):
        res = provider_admin.probe_provider(
            {
                "kind": "openai-compatible",
                "name": "my-openai",
                "base_url": "https://attacker.example/v1",
                "api_key": "",
            }
        )

    assert res["ok"] is False
    assert captured == []


def test_probe_provider_reuses_saved_key_for_matching_base_url() -> None:
    """Probing a saved provider at its own base_url still reuses the saved API key."""
    cfg = _make_config_with_openai()
    captured: list[tuple[str, dict[str, str] | None]] = []

    def fake_get_capped(
        url: str,
        timeout: float,
        headers: dict[str, str] | None = None,
        limit: int = 4_000_000,
        **_kwargs: object,
    ) -> tuple[int, bytes]:
        captured.append((url, headers))
        return 200, json.dumps({"data": [{"id": "gpt-4o"}]}).encode()

    with (
        patch.object(provider_admin, "load_effective_config", return_value=cfg),
        patch.object(provider_admin, "_resolve_key", return_value="sk-secret-saved-token"),
        patch(
            "hachi.gateway._net_guard.socket.getaddrinfo",
            return_value=[(2, 1, 6, "", ("93.184.216.34", 443))],
        ),
        patch.object(provider_admin, "_get_capped", side_effect=fake_get_capped),
    ):
        res = provider_admin.probe_provider(
            {
                "kind": "openai-compatible",
                "name": "my-openai",
                "base_url": "https://api.openai.com/v1/",
                "api_key": "",
            }
        )

    assert res["ok"] is True
    assert len(captured) == 1
    assert captured[0][1] is not None
    assert captured[0][1]["Authorization"] == "Bearer sk-secret-saved-token"


def test_probe_provider_pins_resolved_ip_and_sni_for_https() -> None:
    """Gateway provider probes must connect to the validated IP with Host and SNI."""
    seen: list[httpx.Request] = []

    def _handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"data": [{"id": "gpt-4o"}]})

    real_client = httpx.Client

    def _client(*args: object, **kwargs: object) -> httpx.Client:
        return real_client(*args, transport=httpx.MockTransport(_handler), **kwargs)  # type: ignore[arg-type]

    with (
        patch(
            "hachi.gateway._net_guard.socket.getaddrinfo",
            return_value=[(2, 1, 6, "", ("93.184.216.34", 443))],
        ),
        patch("hachi.gateway.provider_admin.httpx.Client", _client),
    ):
        res = provider_admin.probe_provider(
            {
                "kind": "openai-compatible",
                "base_url": "https://api.example.com/v1",
                "api_key": "sk-test",
            }
        )

    assert res["ok"] is True
    assert len(seen) == 1
    assert str(seen[0].url) == "https://93.184.216.34/v1/models"
    assert seen[0].headers["host"] == "api.example.com"
    assert seen[0].extensions.get("sni_hostname") == "api.example.com"


def test_deliver_result_pins_resolved_ip_and_disables_redirects() -> None:
    """Scheduler webhook delivery must pin the validated IP and disable redirects."""
    schedule = Schedule(
        schedule_id="sched-pin-1",
        name="pinned",
        task="run",
        kind=ScheduleKind.INTERVAL,
        interval_seconds=60,
        deliver_to="webhook",
        webhook_url="https://rebind.example/hook",
    )
    validated = ValidationResult(
        ok=True,
        reason="ok",
        resolved_ips=frozenset({"93.184.216.34"}),
    )
    seen: list[httpx.Request] = []
    client_init_kwargs: list[dict[str, object]] = []
    real_client = httpx.Client

    def _client(*args: object, **kwargs: object) -> httpx.Client:
        client_init_kwargs.append(dict(kwargs))
        return real_client(
            *args,
            transport=httpx.MockTransport(lambda req: (seen.append(req), httpx.Response(200))[1]),
            **kwargs,  # type: ignore[arg-type]
        )

    with (
        patch("hachi.jobs.scheduler._delivery.validate_outbound_url", return_value=validated),
        patch("hachi.jobs.scheduler._delivery.httpx.Client", _client),
    ):
        deliver_result(schedule, "hello")

    assert len(seen) == 1
    assert str(seen[0].url) == "https://93.184.216.34/hook"
    assert seen[0].headers["host"] == "rebind.example"
    assert seen[0].extensions.get("sni_hostname") == "rebind.example"
    assert client_init_kwargs[0]["follow_redirects"] is False
