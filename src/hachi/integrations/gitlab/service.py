"""GitLab API client shared by native GitLab services."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING, Any
from urllib.parse import quote

import httpx

if TYPE_CHECKING:
    from hachi.core.agent import ToolRegistry


class GitLabService:
    """Authenticated read-only GitLab API base service."""

    BASE_URL = "https://gitlab.com/api/v4"

    def __init__(self) -> None:
        self._token: str | None = None

    def _access_token(self) -> str:
        if self._token:
            return self._token

        from hachi.integrations.connector_registry import get_connector
        from hachi.integrations.oauth_flow import OAuthTokenStore
        from hachi.integrations.oauth_flow._provider import _refresh_token

        store = OAuthTokenStore()
        token_data = store.load("gitlab")
        access_token = token_data.get("access_token") if token_data else None
        if not isinstance(access_token, str) or not access_token:
            raise ValueError(
                "GitLab is not connected. Open Integrations and connect your GitLab account."
            )

        expires_at = token_data.get("expires_at") if token_data else None
        if isinstance(expires_at, (int, float)) and expires_at <= time.time() + 60:
            connector = get_connector("gitlab")
            if connector is None:
                raise RuntimeError("GitLab OAuth connector is not registered.")
            try:
                token_data = _refresh_token(connector, token_data)
            except RuntimeError as exc:
                raise RuntimeError(
                    "GitLab access token expired and refresh failed. "
                    "Reconnect GitLab in Integrations."
                ) from exc
            store.save("gitlab", token_data)
            access_token = token_data.get("access_token")
            if not isinstance(access_token, str) or not access_token:
                raise RuntimeError("GitLab refresh returned no access token.")

        # Do not cache expiring GitLab tokens. They must be refreshed on each
        # tool invocation once they are within the 60-second expiry window.
        return access_token

    @property
    def headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._access_token()}",
            "Accept": "application/json",
        }

    @staticmethod
    def project_id(project: str | int) -> str:
        """Return a safe GitLab project identifier; paths are encoded as one URL segment."""
        value = str(project).strip()
        if (
            not value
            or value in {".", ".."}
            or any(ord(char) < 33 for char in value)
            or any(char in value for char in {"?", "#", "%", "\\\\"})
        ):
            raise ValueError("project must be a numeric ID or full project path.")
        if value.isdigit():
            return value
        return quote(value, safe="")

    def _get(
        self, endpoint: str, params: dict[str, Any] | None = None
    ) -> dict[str, Any] | list[Any]:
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
            raise RuntimeError("Network error contacting the GitLab API.") from exc

        if not response.is_success:
            message = f"GitLab API error {response.status_code}"
            try:
                detail = response.json().get("message")
            except (ValueError, AttributeError, RecursionError):
                detail = ""
            if detail:
                message += f": {detail}"
            if response.status_code == 401:
                message += ". Reconnect GitLab from Integrations."
            elif response.status_code == 403:
                message += ". Check the read_api scope and project access."
            elif response.status_code == 404:
                message += ". The project may be private or unavailable to this account."
            raise RuntimeError(message)

        try:
            payload = response.json()
        except ValueError as exc:
            raise RuntimeError("GitLab API returned a non-JSON response.") from exc
        if not isinstance(payload, (dict, list)):
            raise RuntimeError("GitLab API returned an unexpected response.")
        return payload

    def register_tools(self, registry: ToolRegistry) -> None:
        raise NotImplementedError
