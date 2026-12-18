"""GitHub integration hub: build one authenticated client and register read tools."""

from __future__ import annotations

from typing import TYPE_CHECKING

from hachi.integrations.github.pull_requests import GitHubPullRequests
from hachi.integrations.github.repositories import GitHubRepositories
from hachi.integrations.oauth_flow import OAuthTokenStore

if TYPE_CHECKING:
    from hachi.core.agent import ToolRegistry


class GitHubIntegrationHub:
    """Collect GitHub services and register their tools."""

    def __init__(self) -> None:
        # Instantiate services only after checking connection state in the capability
        # registry. A missing OAuth token must not block the rest of Hachi from booting.
        repositories = GitHubRepositories()
        pull_requests = GitHubPullRequests()
        token = OAuthTokenStore().load("github")
        access_token = token.get("access_token") if token else None
        if isinstance(access_token, str) and access_token:
            repositories._token = access_token
            pull_requests._token = access_token
        self._services = [repositories, pull_requests]

    def register_tools(self, registry: ToolRegistry) -> None:
        for service in self._services:
            service.register_tools(registry)
