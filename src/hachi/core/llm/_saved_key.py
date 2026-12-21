"""Lookup of a saved provider key by the name of its environment variable."""

from __future__ import annotations

from typing import TYPE_CHECKING

from hachi.core.config import default_api_key_env_for

if TYPE_CHECKING:
    from hachi.core.security import SecretStore


def read_saved_key(
    kind: str,
    api_key_env: str | None,
    store: SecretStore | None,
    *,
    base_url: str | None = None,
    default_base_url: str = "",
) -> str | None:
    """Read a provider's key from the secret store, for that provider's own server only.

    Settings can name the key of a provider used before (BB-334), so a name alone
    doesn't show that a key belongs to this server. A key for any other address
    needs an explicit ``api_key_ref``.

    Args:
        kind: The provider kind the client is for.
        api_key_env: The variable name from the settings.
        store: Where setup saved the key, if there is a store.
        base_url: The server address from the settings, if they set one.
        default_base_url: The provider's own address.

    Returns:
        The key, or None when it isn't saved or belongs to another provider.
    """
    owner = "openai-compatible" if kind == "openai" else kind
    if store is None or not api_key_env or api_key_env != default_api_key_env_for(owner):
        return None
    if base_url and base_url.rstrip("/") != default_base_url.rstrip("/"):
        return None
    return store.get(api_key_env)
