from __future__ import annotations

from pathlib import Path

import pytest

from hachi.core.llm import AnthropicClient, create_llm_client


def test_create_llm_client_reads_api_key_from_dotenv(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.chdir(tmp_path)

    (tmp_path / ".env").write_text(
        "ANTHROPIC_API_KEY=test-dotenv-key\n",
        encoding="utf-8",
    )

    client = create_llm_client(
        {
            "kind": "anthropic",
            "model": "claude-haiku-4-5",
            "api_key_env": "ANTHROPIC_API_KEY",
        }
    )

    assert isinstance(client, AnthropicClient)
    assert client.api_key == "test-dotenv-key"


class _SavedKeys:
    """A secret store that holds what setup saved in the OS keyring."""

    def __init__(self, **keys: str) -> None:
        self._keys = keys

    def get(self, key: str) -> str | None:
        return self._keys.get(key)


@pytest.mark.parametrize("api_key_env", ["ANTHROPIC_API_KEY", None])
def test_a_key_that_setup_saved_is_found_in_a_new_process(
    monkeypatch, tmp_path: Path, api_key_env: str | None
) -> None:
    """BB-331: setup records only the variable name, and the key is in the keyring."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.chdir(tmp_path)

    client = create_llm_client(
        {"kind": "anthropic", "model": "claude-haiku-4-5", "api_key_env": api_key_env},
        secret_store=_SavedKeys(ANTHROPIC_API_KEY="saved-key"),
    )

    assert isinstance(client, AnthropicClient)
    assert client.api_key == "saved-key"


def test_an_exported_key_wins_over_a_saved_one(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "exported-key")
    monkeypatch.chdir(tmp_path)

    client = create_llm_client(
        {
            "kind": "openai-compatible",
            "model": "m",
            "base_url": "http://127.0.0.1:1/v1",
            "api_key_env": "OPENAI_API_KEY",
        },
        secret_store=_SavedKeys(OPENAI_API_KEY="saved-key"),
    )

    assert client.api_key == "exported-key"


@pytest.mark.parametrize(
    "provider",
    [
        {"kind": "openai-compatible", "base_url": "http://127.0.0.1:1/v1"},
        {"kind": "openai-compatible", "api_key_env": "ANTHROPIC_API_KEY"},
        {"kind": "ollama"},
        {"kind": "groq", "base_url": "http://127.0.0.1:1/v1", "api_key_env": "GROQ_API_KEY"},
    ],
)
def test_a_saved_key_goes_only_to_its_own_provider(
    monkeypatch, tmp_path: Path, provider: dict[str, str]
) -> None:
    """BB-334: older settings can still name the key of the provider used before."""
    for name in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GROQ_API_KEY", "OPENAI_BASE_URL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)
    keys = _SavedKeys(ANTHROPIC_API_KEY="a", OPENAI_API_KEY="o", GROQ_API_KEY="g")

    client = create_llm_client(
        {"model": "m", "api_key_env": "OPENAI_API_KEY", **provider}, secret_store=keys
    )

    assert not client.api_key


def test_a_saved_key_named_for_a_custom_endpoint_is_used(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.chdir(tmp_path)

    client = create_llm_client(
        {
            "kind": "openai-compatible",
            "model": "m",
            "base_url": "http://127.0.0.1:1/v1",
            "api_key_env": "OPENAI_API_KEY",
            "api_key_ref": "OPENAI_API_KEY",
        },
        secret_store=_SavedKeys(OPENAI_API_KEY="endpoint-key"),
    )

    assert client.api_key == "endpoint-key"


def test_the_saved_anthropic_key_wins_over_an_old_reference(monkeypatch, tmp_path: Path) -> None:
    """BB-331: a reference left from another provider must not replace the right key."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.chdir(tmp_path)

    client = create_llm_client(
        {"kind": "anthropic", "model": "m", "api_key_ref": "OPENAI_API_KEY"},
        secret_store=_SavedKeys(ANTHROPIC_API_KEY="right", OPENAI_API_KEY="wrong"),
    )

    assert client.api_key == "right"
