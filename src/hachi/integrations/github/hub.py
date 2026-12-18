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
        # Each service reads the current token from the shared secret store when
        # invoked. This avoids retaining tokens in long-lived session objects.
        self._services = [GitHubRepositories(), GitHubPullRequests()]

    def register_tools(self, registry: ToolRegistry) -> None:
        for service in self._services:
            service.register_tools(registry)
