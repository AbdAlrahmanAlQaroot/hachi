"""Authenticated GitHub API client shared by native GitHub services."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import httpx

if TYPE_CHECKING:
    from hachi.core.agent import ToolRegistry


class GitHubService:
    """Base class for GitHub API services.

    The OAuth App connector intentionally requests no scopes and therefore only
    accesses public data. Private repository support will require the separate
    GitHub App installation-token flow, which is not implemented in this module.
    """

    BASE_URL = "https://api.github.com"
    API_VERSION = "2022-11-28"

    def __init__(self) -> None:
        self._token: str | None = None

    def _access_token(self) -> str:
        if self._token:
            return self._token
        from hachi.integrations.oauth_flow import OAuthTokenStore

        token_data = OAuthTokenStore().load("github")
        access_token = token_data.get("access_token") if token_data else None
        if not isinstance(access_token, str) or not access_token:
            raise ValueError(
                "GitHub is not connected. Open Integrations and connect your GitHub account."
            )
        self._token = access_token
        return access_token

    @property
    def headers(self) -> dict[str, str]:
        return {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {self._access_token()}",
            "X-GitHub-Api-Version": self.API_VERSION,
        }

    def _get(
        self, endpoint: str, params: dict[str, Any] | None = None
    ) -> dict[str, Any] | list[Any]:
        """Send an authenticated GET request and return the JSON document."""
        url = f"{self.BASE_URL}/{endpoint.lstrip('/')}"
        try:
            response = httpx.get(
                url,
                headers=self.headers,
                params=params,
                timeout=30.0,
                follow_redirects=False,
            )
        except httpx.RequestError as exc:
            raise RuntimeError("Network error contacting the GitHub API.") from exc
        if not response.is_success:
            detail = ""
            try:
                payload = response.json()
                detail = str(payload.get("message", ""))
            except (ValueError, AttributeError, RecursionError):
                detail = response.text[:300]
            message = f"GitHub API error {response.status_code}"
            if detail:
                message = f"{message}: {detail}"
            if response.status_code == 401:
                message += ". Reconnect GitHub from Integrations."
            elif response.status_code == 403:
                message += ". Check GitHub API rate limits and the permissions granted to Hachi."
            elif response.status_code == 404:
                message += (
                    ". The repository may be private or unavailable to this public-data connection."
                )
            raise RuntimeError(message)
        payload = response.json()
        if not isinstance(payload, (dict, list)):
            raise RuntimeError("GitHub API returned an unexpected response.")
        return payload

    @staticmethod
    def _require_object(payload: dict[str, Any] | list[Any]) -> dict[str, Any]:
        if not isinstance(payload, dict):
            raise RuntimeError("GitHub API returned an unexpected list.")
        return payload

    def register_tools(self, registry: ToolRegistry) -> None:
        """Implemented by a concrete service."""
