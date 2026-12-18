"""Tests for GitLab project and merge-request tools."""

from __future__ import annotations

import base64
from unittest.mock import MagicMock, patch

import pytest

from hachi.integrations.gitlab.merge_requests import GitLabMergeRequests
from hachi.integrations.gitlab.projects import GitLabProjects
from hachi.integrations.gitlab.service import GitLabService


class TestGitLabProjectId:
    def test_numeric_project_id_is_preserved(self) -> None:
        assert GitLabService.project_id("42") == "42"

    def test_namespace_path_is_encoded(self) -> None:
        assert GitLabService.project_id("group/sub-group/project") == (
            "group%2Fsub-group%2Fproject"
        )

    def test_rejects_empty_project(self) -> None:
        with pytest.raises(ValueError):
            GitLabService.project_id("")

    def test_rejects_query_and_fragment_characters(self) -> None:
        with pytest.raises(ValueError):
            GitLabService.project_id("group/project?private_token=abc")
        with pytest.raises(ValueError):
            GitLabService.project_id("group/project#fragment")


class TestGitLabToken:
    def test_requires_connection(self) -> None:
        service = GitLabProjects()
        from hachi.integrations.oauth_flow import OAuthTokenStore

        with patch.object(OAuthTokenStore, "load", return_value=None):
            with pytest.raises(ValueError, match="not connected"):
                service._access_token()

    def test_refreshes_expiring_token(self) -> None:
        service = GitLabProjects()
        from hachi.integrations.oauth_flow import OAuthTokenStore

        expired = {
            "access_token": "old-access",
            "refresh_token": "refresh-token",
            "expires_at": 1,
        }
        refreshed = {
            "access_token": "new-access",
            "refresh_token": "new-refresh",
            "expires_at": 4_000_000_000,
        }
        with (
            patch.object(OAuthTokenStore, "load", return_value=expired),
            patch.object(OAuthTokenStore, "save") as save,
            patch(
                "hachi.integrations.oauth_flow._provider._refresh_token",
                return_value=refreshed,
            ),
        ):
            assert service._access_token() == "new-access"
            save.assert_called_once_with("gitlab", refreshed)


class TestGitLabProjects:
    def test_list_projects_with_bounded_limit(self) -> None:
        service = GitLabProjects()
        service._get = MagicMock(
            return_value=[
                {
                    "path_with_namespace": "group/service",
                    "visibility": "private",
                    "default_branch": "main",
                    "web_url": "https://gitlab.com/group/service",
                    "description": "Service repository",
                }
            ]
        )
        output = service.list_projects(limit=999)
        assert "group/service" in output
        assert "Service repository" in output
        service._get.assert_called_once_with(
            "/projects",
            {
                "membership": "true",
                "order_by": "last_activity_at",
                "per_page": 100,
                "page": 1,
            },
        )

    def test_reads_repository_file(self) -> None:
        source = "print('hachi')\n"
        encoded = base64.b64encode(source.encode()).decode()
        service = GitLabProjects()
        service._get = MagicMock(
            return_value={
                "size": len(source),
                "encoding": "base64",
                "content": encoded,
            }
        )
        output = service.read_file("group/service", "src/main.py", "main")
        assert source in output
        service._get.assert_called_once_with(
            "/projects/group%2Fservice/repository/files/src%2Fmain.py",
            {"ref": "main"},
        )

    def test_rejects_unsafe_file_paths(self) -> None:
        service = GitLabProjects()
        with pytest.raises(ValueError, match="safe relative"):
            service.read_file("group/service", "../secrets.env")


class TestGitLabMergeRequests:
    def test_lists_merge_requests(self) -> None:
        service = GitLabMergeRequests()
        service._get = MagicMock(
            return_value=[
                {
                    "iid": 7,
                    "title": "Improve health endpoint",
                    "state": "opened",
                    "author": {"username": "contributor"},
                    "source_branch": "feature/health",
                    "target_branch": "main",
                    "web_url": "https://gitlab.com/group/service/-/merge_requests/7",
                }
            ]
        )
        output = service.list_merge_requests("group/service")
        assert "!7 Improve health endpoint" in output
        assert "feature/health" in output

    def test_rejects_unknown_state(self) -> None:
        service = GitLabMergeRequests()
        with pytest.raises(ValueError, match="state"):
            service.list_merge_requests("group/service", state="pending")

    def test_rejects_invalid_merge_request_iid(self) -> None:
        service = GitLabMergeRequests()
        with pytest.raises(ValueError, match="positive"):
            service.get_merge_request("group/service", 0)
