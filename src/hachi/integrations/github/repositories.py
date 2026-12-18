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


class GitHubRepositories(GitHubService):
    """List repositories, inspect metadata, and read repository text files."""

    def list_repositories(self, limit: int = 30) -> str:
        """List public repositories for the authenticated account.

        With an OAuth App token that requests no scopes, this endpoint returns
        public repository metadata only. It cannot enumerate private resources.
        """
        limit = max(1, min(int(limit), _REPOSITORY_LIMIT))
        payload = self._get(
            "/user/repos",
            {"visibility": "public", "sort": "updated", "per_page": limit, "page": 1},
        )
        if not isinstance(payload, list):
            raise RuntimeError("GitHub returned an unexpected repository list.")
        if not payload:
            return (
                "No public repositories were returned. Check your GitHub profile's "
                "public repository visibility."
            )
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
        return "\n".join(rows) if rows else "No public repositories were returned."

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
        return "\n".join(
            f"{label}: {payload.get(key) if payload.get(key) is not None else '—'}"
            for label, key in fields
        )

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
        if (
            not path
            or path.startswith("/")
            or "\\" in path
            or any(ord(char) < 32 for char in path)
        ):
            raise ValueError("path must be a relative repository path without control characters.")
        if any(part in {".", ".."} for part in path.split("/")):
            raise ValueError("path cannot contain dot or parent path segments.")
        encoded_path = "/".join(quote(part, safe="") for part in path.split("/"))
        params = {"ref": ref} if ref else None
        payload = self._require_object(
            self._get(f"/repos/{_slug(owner, repo)}/contents/{encoded_path}", params)
        )
        if payload.get("type") != "file":
            raise ValueError("The requested repository path is not a file.")
        if payload.get("submodule_git_url") or payload.get("target"):
            raise ValueError("Submodules and symbolic links cannot be read as text files.")
        if int(payload.get("size", 0)) > _CONTENT_LIMIT:
            raise ValueError(f"File exceeds the {_CONTENT_LIMIT // 1000} KB read limit.")
        if payload.get("encoding") != "base64" or not isinstance(payload.get("content"), str):
            raise ValueError("GitHub did not return an encoded file. Try a smaller text file.")
        content = payload["content"]
        if len(content) > ((_CONTENT_LIMIT + 2) // 3) * 4 + 16:
            raise ValueError(f"File exceeds the {_CONTENT_LIMIT // 1000} KB read limit.")
        try:
            raw = base64.b64decode(content, validate=False)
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
                "description": "List public repositories associated with the connected GitHub account.",
                "input_schema": {
                    "type": "object",
                    "properties": {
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
                "description": (
                    "Read a UTF-8 text file from a GitHub repository, optionally at a branch "
                    "or commit ref. File output is limited to 200 KB."
                ),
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
