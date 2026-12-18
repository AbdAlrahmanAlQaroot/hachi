"""GitHub integration hub: build one authenticated client and register read tools."""

from __future__ import annotations

from typing import TYPE_CHECKING

from hachi.integrations.github.pull_requests import GitHubPullRequests
from hachi.integrations.github.repositories import GitHubRepositories

if TYPE_CHECKING:
    from hachi.core.agent import ToolRegistry


class GitHubIntegrationHub:
    """Collect GitHub services and register their tools."""

    def __init__(self) -> None:
        repositories = GitHubRepositories()
        pull_requests = GitHubPullRequests()
        # Share the token cache and connection state for all GitHub service groups.
        pull_requests._token = repositories._token
        self._services = [repositories, pull_requests]

    def register_tools(self, registry: ToolRegistry) -> None:
        for service in self._services:
            service.register_tools(registry)
