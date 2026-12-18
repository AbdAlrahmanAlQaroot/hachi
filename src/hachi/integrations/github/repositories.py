"""GitHub repository discovery and read-only source browsing tools."""

from __future__ import annotations

import base64
import binascii
from typing import Any
from urllib.parse import quote

from hachi.integrations.github.service import GitHubService

_REPOSITORY_LIMIT = 100
_CONTENT_LIMIT = 200_000


def _slug(owner: str, repo: str) -> str:
    """Validate repository path components before inserting them into an API URL."""
    for name, value in (("owner", owner), ("repository", repo)):
        if not value or value in {".", ".."} or "/" in value or "\\" in value:
            raise ValueError(f"Invalid GitHub {name} name.")
    return f"{owner}/{repo}"


class GitHubRepositories(GitHubService):
    """List repositories, inspect metadata, and read repository text files."""

    def list_repositories(self, visibility: str = "all", limit: int = 30) -> str:
        """List repositories visible to the connected GitHub account."""
        if visibility not in {"all", "public", "private"}:
            raise ValueError("visibility must be all, public, or private.")
        limit = max(1, min(int(limit), _REPOSITORY_LIMIT))
        # The no-scope OAuth flow can read public repository data without requesting
        # privileged repository scopes. Keep "all" and "private" unavailable here;
        # private access will be added through a GitHub App installation flow.
        if visibility == "private":
            raise PermissionError(
                "Private repository access is not supported by the current GitHub OAuth connection."
            )
        params = {"sort": "updated", "per_page": limit, "page": 1}
        if visibility == "public":
            params["visibility"] = "public"
        payload = self._get("/user/repos", params)
        if not isinstance(payload, list):
            raise RuntimeError("GitHub returned an unexpected repository list.")
        if not payload:
            return "No repositories were returned. Check the GitHub App installation and repository permissions."
        rows = []
        for item in payload:
            if not isinstance(item, dict):
                continue
            rows.append(
                f"- {item.get('full_name', 'unknown')} "
                f"({item.get('visibility', 'unknown')}; default branch: "
                f"{item.get('default_branch', 'unknown')})\n  "
                f"{item.get('html_url', '')}\n  {item.get('description') or 'No description'}"
            )
        return "\n".join(rows) if rows else "No repositories were returned."

    def get_repository(self, owner: str, repo: str) -> str:
        """Get metadata for one repository."""
        payload = self._require_object(self._get(f"/repos/{_slug(owner, repo)}"))
        fields = (
            ("Name", "full_name"),
            ("Description", "description"),
            ("Visibility", "visibility"),
            ("Default branch", "default_branch"),
            ("Language", "language"),
            ("Stars", "stargazers_count"),
            ("Open issues", "open_issues_count"),
            ("Updated", "updated_at"),
            ("URL", "html_url"),
        )
        return "\n".join(f"{label}: {payload.get(key) or '—'}" for label, key in fields)

    def list_branches(self, owner: str, repo: str, limit: int = 30) -> str:
        """List branches in one repository."""
        limit = max(1, min(int(limit), _REPOSITORY_LIMIT))
        payload = self._get(
            f"/repos/{_slug(owner, repo)}/branches",
            {"per_page": limit, "page": 1},
        )
        if not isinstance(payload, list):
            raise RuntimeError("GitHub returned an unexpected branch list.")
        if not payload:
            return "No branches found."
        return "\n".join(
            f"- {item.get('name', 'unknown')} "
            f"(commit {item.get('commit', {}).get('sha', 'unknown')})"
            for item in payload
            if isinstance(item, dict)
        )

    def read_file(self, owner: str, repo: str, path: str, ref: str = "") -> str:
        """Read a UTF-8 text file from a repository, capped at 200 KB."""
        if not path or path.startswith("/") or "\\" in path:
            raise ValueError("path must be a relative repository path.")
        if any(part in {".", ".."} for part in path.split("/")):
            raise ValueError("path cannot contain dot or parent path segments.")
        encoded_path = "/".join(quote(part, safe="") for part in path.split("/"))
        params = {"ref": ref} if ref else None
        payload = self._require_object(
            self._get(f"/repos/{_slug(owner, repo)}/contents/{encoded_path}", params)
        )
        if payload.get("type") != "file":
            raise ValueError("The requested repository path is not a file.")
        if int(payload.get("size", 0)) > _CONTENT_LIMIT:
            raise ValueError(f"File exceeds the {_CONTENT_LIMIT // 1000} KB read limit.")
        if payload.get("encoding") != "base64" or not isinstance(payload.get("content"), str):
            raise ValueError("GitHub did not return an encoded file. Try a smaller text file.")
        try:
            raw = base64.b64decode(payload["content"], validate=False)
            text = raw.decode("utf-8")
        except (ValueError, UnicodeDecodeError, binascii.Error) as exc:
            raise ValueError("The requested file is not valid UTF-8 text.") from exc
        if len(text.encode("utf-8")) > _CONTENT_LIMIT:
            raise ValueError(f"File exceeds the {_CONTENT_LIMIT // 1000} KB read limit.")
        return f"File: {payload.get('path', path)}\nRef: {ref or 'default branch'}\n\n{text}"

    def register_tools(self, registry: Any) -> None:
        registry.register(
            {
                "name": "github_list_repositories",
                "description": "List public repositories associated with the connected GitHub account. "
                "This OAuth connector does not request private repository permissions.",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "visibility": {"type": "string", "enum": ["all", "public"]},
                        "limit": {"type": "integer", "minimum": 1, "maximum": _REPOSITORY_LIMIT},
                    },
                    "required": [],
                },
            },
            self.list_repositories,
        )
        registry.register(
            {
                "name": "github_get_repository",
                "description": "Read metadata for a GitHub repository.",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "owner": {"type": "string"},
                        "repo": {"type": "string"},
                    },
                    "required": ["owner", "repo"],
                },
            },
            self.get_repository,
        )
        registry.register(
            {
                "name": "github_list_branches",
                "description": "List branches in a GitHub repository.",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "owner": {"type": "string"},
                        "repo": {"type": "string"},
                        "limit": {"type": "integer", "minimum": 1, "maximum": _REPOSITORY_LIMIT},
                    },
                    "required": ["owner", "repo"],
                },
            },
            self.list_branches,
        )
        registry.register(
            {
                "name": "github_read_file",
                "description": "Read a UTF-8 text file from a GitHub repository, optionally at a branch or commit ref. File output is limited to 200 KB.",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "owner": {"type": "string"},
                        "repo": {"type": "string"},
                        "path": {"type": "string"},
                        "ref": {"type": "string"},
                    },
                    "required": ["owner", "repo", "path"],
                },
            },
            self.read_file,
        )
