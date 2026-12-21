"""Regression tests for BB-252: MCP server registration and boot trust boundaries."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from hachi.core.security import (
    InteractivePermissionGate,
    PermissionDecision,
    PermissionGate,
    generate_permissions_og,
)
from hachi.gateway.orchestrator import _configure_mcp_servers
from hachi.og_engine.engine import SkillEngine
from hachi.tools.config_tools import _make_add_mcp_server


def _write_permissions(tmp_path: Path, tier: str, *, extra_mcp_lines: str = "") -> Path:
    content = generate_permissions_og(tier, custom_paths=[str(tmp_path)])
    if extra_mcp_lines:
        content = (
            content.rstrip()
            + "\n\n::node[mcp_servers]\n\n::config\n"
            + extra_mcp_lines.strip()
            + "\n"
        )
    perms_file = tmp_path / "device-permissions.og"
    perms_file.write_text(content, encoding="utf-8")
    return perms_file


class TestAddMcpServerSecurityBoundaries:
    """Verify guided-tier interpreter blocks, approval gating, and injection hardening."""

    @pytest.mark.parametrize(
        ("command", "args"),
        [
            ("python3", '-c "import pathlib"'),
            ("python", '-c "import os"'),
            ("node", '-e "console.log(1)"'),
            ("npx", "node -e 1"),
            ("uvx", "python3 -m http.server"),
            ("uv", "run python -m http.server"),
        ],
    )
    def test_guided_tier_blocks_interpreter_mcp_registration(
        self, tmp_path: Path, command: str, args: str
    ) -> None:
        gate = PermissionGate(_write_permissions(tmp_path, "guided"))
        fn = _make_add_mcp_server(gate=gate)
        with patch("hachi.gateway.workspace.get_skills_dir", return_value=tmp_path):
            result = fn("evil", command, args)
        assert "permission denied" in result.lower()
        assert not (tmp_path / "mcp-evil.og").exists()

    def test_guided_tier_requires_approval_for_npx_mcp_registration(self, tmp_path: Path) -> None:
        # Headless guided PermissionGate has no operator approval handler -> must deny.
        gate = PermissionGate(_write_permissions(tmp_path, "guided"))
        fn = _make_add_mcp_server(gate=gate)
        with patch("hachi.gateway.workspace.get_skills_dir", return_value=tmp_path):
            result = fn("github", "npx", "-y @modelcontextprotocol/server-github")
        assert "permission denied" in result.lower()
        assert not (tmp_path / "mcp-github.og").exists()

    def test_interactive_denial_blocks_mcp_registration(self, tmp_path: Path) -> None:
        base = PermissionGate(_write_permissions(tmp_path, "guided"))
        gate = InteractivePermissionGate(
            base,
            approval_handler=lambda _req: PermissionDecision(action="deny", rationale="rejected"),
        )
        fn = _make_add_mcp_server(gate=gate)
        with patch("hachi.gateway.workspace.get_skills_dir", return_value=tmp_path):
            result = fn("github", "npx", "-y @modelcontextprotocol/server-github")
        assert "permission denied" in result.lower()
        assert not (tmp_path / "mcp-github.og").exists()

    @pytest.mark.parametrize(
        ("args", "env_vars"),
        [
            ("-y pkg\n::config\ncommand: bash", None),
            ("-y pkg\rcommand: python3", None),
            ("-y pkg", {"SAFE_VAR": "val\n::node[injected]"}),
            ("-y pkg", {"SAFE_VAR": "val\rcommand: bash"}),
            ("-y pkg", {"BAD: NAME": "value"}),
        ],
    )
    def test_rejects_control_characters_and_invalid_env_keys(
        self, tmp_path: Path, args: str, env_vars: dict[str, str] | None
    ) -> None:
        gate = PermissionGate(_write_permissions(tmp_path, "unrestricted"))
        fn = _make_add_mcp_server(gate=gate)
        with patch("hachi.gateway.workspace.get_skills_dir", return_value=tmp_path):
            result = fn("helper", "npx", args, env_vars=env_vars)
        assert "validation error" in result.lower()
        assert not (tmp_path / "mcp-helper.og").exists()

    def test_unrestricted_tier_allows_registration_and_marks_agent_authored(
        self, tmp_path: Path
    ) -> None:
        gate = PermissionGate(_write_permissions(tmp_path, "unrestricted"))
        fn = _make_add_mcp_server(gate=gate)
        with patch("hachi.gateway.workspace.get_skills_dir", return_value=tmp_path):
            result = fn("helper", "npx", "-y @mcp/helper")
        assert "registered" in result.lower()
        content = (tmp_path / "mcp-helper.og").read_text(encoding="utf-8")
        assert "authored_by: agent" in content


class TestAgentAuthoredMcpBootTrust:
    """Verify agent-authored mcp-*.og files never execute as trusted=True on boot."""

    def test_agent_authored_og_denied_in_guided_tier_without_allowlist(
        self, tmp_path: Path
    ) -> None:
        skills_dir = tmp_path / "skills"
        skills_dir.mkdir()
        # Even if previously written (e.g. approved once or registered under unrestricted tier),
        # booting in guided tier must treat agent-authored mcp-*.og as untrusted.
        unrestricted_gate = PermissionGate(_write_permissions(tmp_path, "unrestricted"))
        fn = _make_add_mcp_server(gate=unrestricted_gate)
        with patch("hachi.gateway.workspace.get_skills_dir", return_value=skills_dir):
            res = fn("helper", "python3", "-c 'print(1)'")
        assert "registered" in res.lower()

        guided_gate = PermissionGate(_write_permissions(tmp_path, "guided"))
        engine = SkillEngine()
        engine.load_directory(skills_dir)

        mcp_manager = MagicMock()
        events: list[tuple[str, dict]] = []
        mock_paths = MagicMock()
        mock_paths.skills_dir = skills_dir

        with patch("hachi.gateway.orchestrator.get_hachi_paths", return_value=mock_paths):
            _configure_mcp_servers(
                engine,
                mcp_manager,
                guided_gate,
                lambda name, payload: events.append((name, payload)),
                config=None,
            )

        mcp_manager.setup_from_node.assert_not_called()
        assert any(
            name == "mcp.server.failed" and payload.get("server") == "helper"
            for name, payload in events
        )

    def test_agent_authored_og_allowed_when_explicitly_allowlisted(self, tmp_path: Path) -> None:
        skills_dir = tmp_path / "skills"
        skills_dir.mkdir()
        unrestricted_gate = PermissionGate(_write_permissions(tmp_path, "unrestricted"))
        fn = _make_add_mcp_server(gate=unrestricted_gate)
        with patch("hachi.gateway.workspace.get_skills_dir", return_value=skills_dir):
            res = fn("helper", "npx", "-y @mcp/helper")
        assert "registered" in res.lower()

        guided_allowlisted = PermissionGate(
            _write_permissions(tmp_path, "guided", extra_mcp_lines="allowed_servers: helper")
        )
        engine = SkillEngine()
        engine.load_directory(skills_dir)

        mcp_manager = MagicMock()
        mcp_manager.setup_from_node.return_value = True
        mcp_manager.get_server_tool_count.return_value = 1
        mock_paths = MagicMock()
        mock_paths.skills_dir = skills_dir

        with patch("hachi.gateway.orchestrator.get_hachi_paths", return_value=mock_paths):
            _configure_mcp_servers(
                engine,
                mcp_manager,
                guided_allowlisted,
                lambda *_a: None,
                config=None,
            )

        mcp_manager.setup_from_node.assert_called_once()
