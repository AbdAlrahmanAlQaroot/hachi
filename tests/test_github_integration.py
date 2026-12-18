"""Tests for GitHub repository and pull-request tools."""

from __future__ import annotations

import base64
from unittest.mock import MagicMock, patch

import pytest

from hachi.integrations.github.pull_requests import GitHubPullRequests
from hachi.integrations.github.repositories import GitHubRepositories, _slug
from hachi.integrations.github.hub import GitHubIntegrationHub
from hachi.integrations.gitlab.hub import GitLabIntegrationHub


class TestGitHubRepositoryValidation:
    def test_rejects_path_traversal_in_owner(self) -> None:
        with pytest.raises(ValueError):
            _slug("..", "repo")

    def test_rejects_slashes_in_repository(self) -> None:
        with pytest.raises(ValueError):
            _slug("owner", "repo/other")

    def test_rejects_empty_owner_or_repo(self) -> None:
        with pytest.raises(ValueError):
            _slug("", "repo")
        with pytest.raises(ValueError):
            _slug("owner", "")


class TestGitHubClient:
    def test_requires_connection(self) -> None:
        service = GitHubRepositories()
        from hachi.integrations.oauth_flow import OAuthTokenStore

        with patch.object(OAuthTokenStore, "load", return_value=None):
            with pytest.raises(ValueError, match="not connected"):
                service._access_token()

    def test_loads_token_from_secret_store(self) -> None:
        service = GitHubRepositories()
        from hachi.integrations.oauth_flow import OAuthTokenStore

        with patch.object(
            OAuthTokenStore,
            "load",
            return_value={"access_token": "example-token"},
        ):
            assert service._access_token() == "example-token"
            assert service._access_token() == "example-token"


class TestGitHubRepositoryTools:
    def test_lists_repositories_with_bounded_limit(self) -> None:
        service = GitHubRepositories()
        service._get = MagicMock(
            return_value=[
                {
                    "full_name": "acme/api",
                    "visibility": "public",
                    "default_branch": "main",
                    "html_url": "https://github.com/acme/api",
                    "description": "API service",
                }
            ]
        )
        output = service.list_repositories(limit=999)
        assert "acme/api" in output
        assert "API service" in output
        service._get.assert_called_once_with(
            "/user/repos",
            {"visibility": "public", "sort": "updated", "per_page": 100, "page": 1},
        )

    def test_lists_no_repositories(self) -> None:
        service = GitHubRepositories()
        service._get = MagicMock(return_value=[])
        assert service.list_repositories() == (
            "No public repositories were returned. Check your GitHub profile's public repository visibility."
        )
        service._get.assert_called_once_with(
            "/user/repos",
            {"visibility": "public", "sort": "updated", "per_page": 30, "page": 1},
        )

    def test_reads_base64_file_contents(self) -> None:
        source = "print('hachi')\n"
        encoded = base64.b64encode(source.encode()).decode()
        service = GitHubRepositories()
        service._get = MagicMock(
            return_value={
                "type": "file",
                "size": len(source),
                "encoding": "base64",
                "content": encoded,
                "path": "src/main.py",
            }
        )
        output = service.read_file("acme", "api", "src/main.py", "main")
        assert source in output
        service._get.assert_called_once_with(
            "/repos/acme/api/contents/src/main.py", {"ref": "main"}
        )

    def test_rejects_path_traversal(self) -> None:
        service = GitHubRepositories()
        with pytest.raises(ValueError, match="dot or parent"):
            service.read_file("acme", "api", "../secrets.env")

    def test_rejects_control_characters_in_path(self) -> None:
        service = GitHubRepositories()
        with pytest.raises(ValueError, match="control characters"):
            service.read_file("acme", "api", "src/\nsecrets.py")

    def test_rejects_absolute_paths_and_backslashes(self) -> None:
        service = GitHubRepositories()
        with pytest.raises(ValueError, match="relative"):
            service.read_file("acme", "api", "/etc/passwd")
        with pytest.raises(ValueError, match="relative"):
            service.read_file("acme", "api", "src\\\\secrets.py")

    def test_rejects_oversized_file_before_decoding(self) -> None:
        service = GitHubRepositories()
        service._get = MagicMock(
            return_value={"type": "file", "size": 200_001}
        )
        with pytest.raises(ValueError, match="200 KB"):
            service.read_file("acme", "api", "large.txt")
        service._get.assert_called_once()


class TestGitHubPullRequestTools:
    def test_list_pull_requests(self) -> None:
        service = GitHubPullRequests()
        service._get = MagicMock(
            return_value=[
                {
                    "number": 12,
                    "title": "Add health endpoint",
                    "state": "open",
                    "user": {"login": "contributor"},
                    "head": {"ref": "feature/health"},
                    "base": {"ref": "main"},
                    "html_url": "https://github.com/acme/api/pull/12",
                }
            ]
        )
        output = service.list_pull_requests("acme", "api")
        assert "#12 Add health endpoint" in output
        assert "feature/health" in output

    def test_rejects_invalid_pull_request_state(self) -> None:
        service = GitHubPullRequests()
        with pytest.raises(ValueError, match="state"):
            service.list_pull_requests("acme", "api", state="merged")

    def test_get_pull_request_rejects_zero(self) -> None:
        service = GitHubPullRequests()
        with pytest.raises(ValueError, match="positive"):
            service.get_pull_request("acme", "api", 0)


class TestProviderServiceRegistration:
    def test_github_hub_registers_repository_and_pull_request_tools(self) -> None:
        class Registry:
            def __init__(self) -> None:
                self.tools: set[str] = set()

            def register(self, schema: dict, handler: object) -> None:
                self.tools.add(schema["name"])

        registry = Registry()
        GitHubIntegrationHub().register_tools(registry)
        assert registry.tools == {
            "github_list_repositories",
            "github_get_repository",
            "github_list_branches",
            "github_read_file",
            "github_list_pull_requests",
            "github_get_pull_request",
        }

    def test_gitlab_hub_registers_project_and_merge_request_tools(self) -> None:
        class Registry:
            def __init__(self) -> None:
                self.tools: set[str] = set()

            def register(self, schema: dict, handler: object) -> None:
                self.tools.add(schema["name"])

        registry = Registry()
        GitLabIntegrationHub().register_tools(registry)
        assert registry.tools == {
            "gitlab_list_projects",
            "gitlab_get_project",
            "gitlab_list_branches",
            "gitlab_read_file",
            "gitlab_list_merge_requests",
            "gitlab_get_merge_request",
        }
