"""Native GitLab integration services."""

from hachi.integrations.gitlab.hub import GitLabIntegrationHub
from hachi.integrations.gitlab.merge_requests import GitLabMergeRequests
from hachi.integrations.gitlab.projects import GitLabProjects

__all__ = ["GitLabIntegrationHub", "GitLabMergeRequests", "GitLabProjects"]
