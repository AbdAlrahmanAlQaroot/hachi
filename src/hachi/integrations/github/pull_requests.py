"""GitHub pull-request and issue context tools."""

from __future__ import annotations

from typing import Any

from hachi.integrations.github.service import GitHubService

_LIST_LIMIT = 100


def _repository(owner: str, repo: str) -> str:
    for name, value in (("owner", owner), ("repository", repo)):
        if (
            not value
            or value in {".", ".."}
            or "/" in value
            or "\\" in value
            or any(ord(char) < 33 for char in value)
            or any(char in value for char in {"?", "#", "%"})
        ):
            raise ValueError(f"Invalid GitHub {name} name.")
    return f"{owner}/{repo}"


class GitHubPullRequests(GitHubService):
    """Read pull requests and issues from a repository."""

    def list_pull_requests(
        self, owner: str, repo: str, state: str = "open", limit: int = 20
    ) -> str:
        """List pull requests."""
        if state not in {"open", "closed", "all"}:
            raise ValueError("state must be open, closed, or all.")
        limit = max(1, min(int(limit), _LIST_LIMIT))
        payload = self._get(
            f"/repos/{_repository(owner, repo)}/pulls",
            {"state": state, "per_page": limit, "page": 1, "sort": "updated", "direction": "desc"},
        )
        if not isinstance(payload, list):
            raise RuntimeError("GitHub returned an unexpected pull-request list.")
        if not payload:
            return "No pull requests found."
        return "\n\n".join(
            f"#{pr.get('number')} {pr.get('title', 'Untitled')} [{pr.get('state')}]\n"
            f"Author: {pr.get('user', {}).get('login', 'unknown')}\n"
            f"Head: {pr.get('head', {}).get('ref', 'unknown')} → "
            f"Base: {pr.get('base', {}).get('ref', 'unknown')}\n"
            f"{pr.get('html_url', '')}"
            for pr in payload
            if isinstance(pr, dict)
        )

    def get_pull_request(self, owner: str, repo: str, number: int) -> str:
        """Read one pull request including its body and mergeability metadata."""
        if number < 1:
            raise ValueError("number must be a positive pull-request number.")
        payload = self._get(f"/repos/{_repository(owner, repo)}/pulls/{number}")
        if not isinstance(payload, dict):
            raise RuntimeError("GitHub returned an unexpected pull-request document.")
        return (
            f"#{payload.get('number')} {payload.get('title', 'Untitled')}\n"
            f"State: {payload.get('state')}\n"
            f"Author: {payload.get('user', {}).get('login', 'unknown')}\n"
            f"Draft: {payload.get('draft', False)}\n"
            f"Base: {payload.get('base', {}).get('ref', 'unknown')}\n"
            f"Head: {payload.get('head', {}).get('ref', 'unknown')}\n"
            f"URL: {payload.get('html_url', '')}\n\n"
            f"{payload.get('body') or 'No description.'}"
        )

    def register_tools(self, registry: Any) -> None:
        registry.register(
            {
                "name": "github_list_pull_requests",
                "description": "List pull requests in a GitHub repository.",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "owner": {"type": "string"},
                        "repo": {"type": "string"},
                        "state": {"type": "string", "enum": ["open", "closed", "all"]},
                        "limit": {"type": "integer", "minimum": 1, "maximum": _LIST_LIMIT},
                    },
                    "required": ["owner", "repo"],
                },
            },
            self.list_pull_requests,
        )
        registry.register(
            {
                "name": "github_get_pull_request",
                "description": (
                    "Read one pull request's metadata and description from a GitHub repository."
                ),
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "owner": {"type": "string"},
                        "repo": {"type": "string"},
                        "number": {"type": "integer", "minimum": 1},
                    },
                    "required": ["owner", "repo", "number"],
                },
            },
            self.get_pull_request,
        )
