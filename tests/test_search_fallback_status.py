"""Search fallback status reflects the live ProviderRegistry (not a stale empty slot).

``search_fallback_active`` and ``GET /integrations`` read
``ProcessSharedServices.provider_registry``. That registry was never published,
so the UI always reported web search as off (Playwright fallback) even when
Tavily was configured and the ``web_search`` tool was registered.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

import hachi.core.config._loader
import hachi.core.config._paths
import hachi.core.memory._backends
import hachi.gateway.orchestrator
import hachi.gateway.workspace
from hachi.core.config import HachiPaths
from hachi.gateway.connector_credentials import search_fallback_active
from hachi.gateway.orchestrator import boot_agent
from hachi.gateway.shared_services import ProcessSharedServices


def _configure(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> HachiPaths:
    paths = HachiPaths(
        config_dir=tmp_path / "config",
        data_dir=tmp_path / "data",
        cache_dir=tmp_path / "cache",
        state_dir=tmp_path / "state",
    )
    for module in (
        hachi.core.config._paths,
        hachi.core.config._loader,
        hachi.core.memory._backends,
        hachi.gateway.orchestrator,
        hachi.gateway.workspace,
    ):
        monkeypatch.setattr(module, "get_hachi_paths", lambda: paths)
    paths.config_dir.mkdir(parents=True)
    paths.global_config_toml.write_text('[memory]\nbackend = "fts5_only"\n', encoding="utf-8")
    return paths


def test_boot_publishes_search_registry_and_clears_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A configured Tavily key must show as active, not Playwright fallback."""
    _configure(tmp_path, monkeypatch)
    monkeypatch.setenv("TAVILY_API_KEY", "tvly-test-key")

    session = boot_agent()
    try:
        shared = ProcessSharedServices.instance()
        assert shared is not None
        assert shared.provider_registry is not None
        assert shared.provider_registry.get_search() is not None
        assert search_fallback_active() is False
    finally:
        session.shutdown()


def test_fallback_status_without_a_booted_session_uses_saved_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Saving a search key before the first chat must clear the fallback notice."""
    paths = _configure(tmp_path, monkeypatch)
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    paths.global_config_toml.write_text(
        '[memory]\nbackend = "fts5_only"\n\n[search]\nprovider = "tavily"\n',
        encoding="utf-8",
    )
    ProcessSharedServices.clear()
    assert ProcessSharedServices.instance() is None

    assert search_fallback_active() is False


def test_live_reload_publishes_registry_to_shared_services(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Storing a search key mid-session must clear the fallback status too."""
    from hachi.gateway.orchestrator import AgentSession

    session = AgentSession.__new__(AgentSession)
    session.loop = MagicMock()
    session.loop.registry = MagicMock()
    session.permission_gate = MagicMock()
    session._secret_store = MagicMock()
    session._provider_registry = None

    fake_provider = SimpleNamespace(name="tavily")
    fake_registry = MagicMock()
    fake_registry.get_search.return_value = fake_provider
    shared = SimpleNamespace(provider_registry=None)

    monkeypatch.setattr(ProcessSharedServices, "instance", classmethod(lambda cls: shared))
    with (
        patch(
            "hachi.core.providers.registry.ProviderRegistry.from_config", return_value=fake_registry
        ),
        patch("hachi.gateway.orchestrator.register_search_tools_for"),
    ):
        assert session.reload_search_provider() is True

    assert shared.provider_registry is fake_registry
