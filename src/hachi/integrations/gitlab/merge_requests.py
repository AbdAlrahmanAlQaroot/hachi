"""GitLab merge-request tools."""

from __future__ import annotations

from typing import TYPE_CHECKING

from hachi.integrations.gitlab.service import GitLabService

if TYPE_CHECKING:
    from hachi.core.agent import ToolRegistry

_MR_LIMIT = 100


class GitLabMergeRequests(GitLabService):
    """Read merge requests and their descriptions."""

    def list_merge_requests(self, project: str, state: str = "opened", limit: int = 20) -> str:
        """List merge requests for a project."""
        if state not in {"opened", "closed", "merged", "locked", "all"}:
            raise ValueError("state must be opened, closed, merged, locked, or all.")
        limit = max(1, min(int(limit), _MR_LIMIT))
        params = {"state": state, "per_page": limit, "page": 1}
        payload = self._get(
            f"/projects/{self.project_id(project)}/merge_requests",
            params,
        )
        if not isinstance(payload, list):
            raise RuntimeError("GitLab returned an unexpected merge-request list.")
        if not payload:
            return "No merge requests found."
        return "\n\n".join(
            f"!{mr.get('iid')} {mr.get('title', 'Untitled')} [{mr.get('state')}]\n"
            f"Author: {mr.get('author', {}).get('username', 'unknown')}\n"
            f"Source: {mr.get('source_branch', 'unknown')} → "
            f"Target: {mr.get('target_branch', 'unknown')}\n"
            f"{mr.get('web_url', '')}"
            for mr in payload
            if isinstance(mr, dict)
        )

    def get_merge_request(self, project: str, iid: int) -> str:
        """Get one merge request's metadata and description."""
        if iid < 1:
            raise ValueError("iid must be a positive merge-request number.")
        payload = self._get(f"/projects/{self.project_id(project)}/merge_requests/{iid}")
        if not isinstance(payload, dict):
            raise RuntimeError("GitLab returned an unexpected merge-request document.")
        return (
            f"!{payload.get('iid')} {payload.get('title', 'Untitled')}\n"
            f"State: {payload.get('state')}\n"
            f"Author: {payload.get('author', {}).get('username', 'unknown')}\n"
            f"Draft: {payload.get('draft', False)}\n"
            f"Source: {payload.get('source_branch', 'unknown')}\n"
            f"Target: {payload.get('target_branch', 'unknown')}\n"
            f"URL: {payload.get('web_url', '')}\n\n"
            f"{payload.get('description') or 'No description.'}"
        )

    def register_tools(self, registry: ToolRegistry) -> None:
        registry.register(
            {
                "name": "gitlab_list_merge_requests",
                "description": "List merge requests in a GitLab project.",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "project": {"type": "string"},
                        "state": {
                            "type": "string",
                            "enum": ["opened", "closed", "merged", "locked", "all"],
                        },
                        "limit": {"type": "integer", "minimum": 1, "maximum": _MR_LIMIT},
                    },
                    "required": ["project"],
                },
            },
            self.list_merge_requests,
        )
        registry.register(
            {
                "name": "gitlab_get_merge_request",
                "description": "Read a GitLab merge request's metadata and description.",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "project": {"type": "string"},
                        "iid": {"type": "integer", "minimum": 1},
                    },
                    "required": ["project", "iid"],
                },
            },
            self.get_merge_request,
        )
