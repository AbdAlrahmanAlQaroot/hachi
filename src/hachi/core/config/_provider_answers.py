"""How setup answers change the saved provider's address and key names."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping

    from hachi.core.config._settings import ProviderSettings


def apply_connection_answers(
    saved: ProviderSettings, answers: Mapping[str, object], *, kind_changed: bool
) -> None:
    """Set the address and key names that *answers* holds, where None clears one.

    An answer that is left out keeps the saved value, unless the provider changed:
    the old provider's address and key must not carry over to the new one (BB-334).
    """
    if "base_url" in answers or kind_changed:
        saved.base_url = _text_or_none(answers.get("base_url"))
    if "api_key_env" in answers or kind_changed:
        saved.api_key_env = _text_or_none(answers.get("api_key_env"))
    if "api_key_ref" in answers or kind_changed:
        saved.api_key_ref = _text_or_none(answers.get("api_key_ref"))


def _text_or_none(value: object) -> str | None:
    return str(value or "").strip() or None
