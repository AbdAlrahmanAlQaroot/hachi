"""GitLab integration hub."""

from __future__ import annotations

from typing import TYPE_CHECKING

from hachi.integrations.gitlab.merge_requests import GitLabMergeRequests
from hachi.integrations.gitlab.projects import GitLabProjects

if TYPE_CHECKING:
    from hachi.core.agent import ToolRegistry


class GitLabIntegrationHub:
    """Register project, source-code, branch, and merge-request tools."""

    def __init__(self) -> None:
        self._services = [GitLabProjects(), GitLabMergeRequests()]

    def register_tools(self, registry: ToolRegistry) -> None:
        for service in self._services:
            service.register_tools(registry)
