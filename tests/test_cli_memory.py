"""Tests for `hachi memory search` and `hachi memory stats`.

Each test runs the command against a real keyword provider over memory files in a
folder of its own.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from hachi.cli.main import app
from hachi.core.config import HachiPaths
from hachi.core.memory import FTS5MemoryProvider, MemoryIndex, MemoryWriter

runner = CliRunner()


@pytest.fixture
def memory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> FTS5MemoryProvider:
    """The provider the commands open, holding one workspace fact and one profile fact."""
    memory_dir = tmp_path / "memory"
    index = MemoryIndex(memory_dir=memory_dir, db_path=tmp_path / "index.db")
    provider = FTS5MemoryProvider()
    provider.attach_graph_index(index)
    provider.attach_memory_writer(MemoryWriter(memory_dir=memory_dir, graph_index=index))
    provider.upsert("Project uses FastAPI.")
    provider.save_profile_fact("user", "Prefers dark mode.", "preference")
    monkeypatch.setattr("hachi.core.memory.open_memory", lambda _settings: provider)
    return provider


def test_memory_search_core_json(memory: FTS5MemoryProvider) -> None:
    result = runner.invoke(app, ["memory", "search", "FastAPI", "--json"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload["scope"] == "core memory"
    assert [r["raw_content"] for r in payload["results"]] == ["Project uses FastAPI."]


def test_memory_search_profile_flag(memory: FTS5MemoryProvider) -> None:
    result = runner.invoke(app, ["memory", "search", "dark mode", "--profile", "--json"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload["scope"] == "user profile"
    assert [r["raw_content"] for r in payload["results"]] == ["Prefers dark mode."]


def test_memory_search_human_readable(memory: FTS5MemoryProvider) -> None:
    result = runner.invoke(app, ["memory", "search", "FastAPI"])
    assert result.exit_code == 0, result.output
    assert "Project uses FastAPI." in result.output
    assert "match(es)" in result.output


def test_memory_search_no_results(memory: FTS5MemoryProvider) -> None:
    result = runner.invoke(app, ["memory", "search", "kubernetes"])
    assert result.exit_code == 0, result.output
    assert "No core memory facts matched" in result.output


def test_memory_stats(memory: FTS5MemoryProvider) -> None:
    result = runner.invoke(app, ["memory", "stats", "--json"])
    assert result.exit_code == 0, result.output
    stats = json.loads(result.stdout)
    assert stats["core_memory"] == 1
    assert stats["user_profile"] == 1
    assert stats["delegation_log"] == 0


def test_memory_download_model_announces_and_downloads(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    paths = HachiPaths(
        config_dir=tmp_path / "config",
        data_dir=tmp_path / "data",
        cache_dir=tmp_path / "cache",
        state_dir=tmp_path / "state",
    )
    calls: list[Path] = []
    monkeypatch.setattr("hachi.core.config._paths.get_hachi_paths", lambda: paths)
    monkeypatch.setattr("hachi.core.memory.download_minilm", calls.append)

    result = runner.invoke(app, ["memory", "download-model"])

    assert result.exit_code == 0, result.output
    assert "90 MB" in result.output
    assert calls == [paths.cache_dir / "models" / "all-MiniLM-L6-v2"]
