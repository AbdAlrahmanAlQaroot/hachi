"""Security validation and permission checks for agent-authored MCP configs."""

from __future__ import annotations

import os
import re
import shlex
from pathlib import Path

_CONTROL_CHAR_RE = re.compile(r"[\x00-\x1f\x7f]")
_ENV_VAR_KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

_INTERPRETER_STEMS: frozenset[str] = frozenset(
    {
        "python",
        "python3",
        "node",
        "pwsh",
        "powershell",
        "bash",
        "sh",
        "zsh",
        "cmd",
    }
)
_WRAPPER_STEMS: frozenset[str] = frozenset({"npx", "npm", "pip", "pip3", "uv", "uvx"})


def _command_stem(token: str) -> str:
    return Path(token.strip("\"'")).name.lower().removesuffix(".exe")


def _nested_interpreter_stem(command: str, args: str) -> str | None:
    if _command_stem(command) not in _WRAPPER_STEMS:
        return None
    try:
        tokens = shlex.split(args, posix=(os.name != "nt"))
    except ValueError:
        tokens = args.split()
    for token in tokens:
        candidate = token.strip("\"'")
        if not candidate or candidate.startswith("-"):
            continue
        stem = Path(Path(candidate).name).stem.lower()
        if stem in _INTERPRETER_STEMS:
            return stem
    return None


def validate_mcp_control_chars_and_env(args: str, env_vars: dict[str, str] | None) -> str | None:
    """Reject control characters in MCP args and malformed or multiline env vars.

    Args:
        args: Raw argument string passed to the MCP launcher.
        env_vars: Optional mapping of environment variable names to values.

    Returns:
        Validation error message, or None when inputs are safe to serialize.
    """
    if _CONTROL_CHAR_RE.search(args):
        return "Args must not contain newlines or control characters."
    for key, value in (env_vars or {}).items():
        if not _ENV_VAR_KEY_RE.match(key):
            return (
                f"Env-var key {key!r} is invalid. "
                "Use letters, digits, and underscores only (must not start with a digit)."
            )
        if _CONTROL_CHAR_RE.search(value):
            return f"Env-var value for {key!r} must not contain newlines or control characters."
    return None


def _check_interpreter_permission(
    gate: object, tier: object, command: str, args: str
) -> str | None:
    if tier == "unrestricted":
        return None
    cmd_stem = Path(_command_stem(command)).stem.lower()
    nested_stem = _nested_interpreter_stem(command, args)
    blocked_stem = cmd_stem if cmd_stem in _INTERPRETER_STEMS else nested_stem
    if blocked_stem is None:
        return None
    has_approval_handler = getattr(gate, "_approval_handler", None) is not None
    check_cmd = getattr(gate, "check_command", None)
    if has_approval_handler and callable(check_cmd):
        cmd_decision = check_cmd(f"{command} {args}".strip())
        allowed = getattr(cmd_decision, "allowed", None)
        if isinstance(allowed, bool):
            if allowed:
                return None
            reason = getattr(cmd_decision, "reason", "command not allowed")
            return f"Permission Denied: {reason}"
    return (
        f"Permission Denied: '{blocked_stem}' cannot be registered as an MCP server "
        f"in {tier!r} tier because it can bypass filesystem protections."
    )


def check_mcp_registration_permission(
    gate: object | None, name: str, command: str, args: str
) -> str | None:
    """Enforce tier, interpreter, and operator-approval checks before writing an MCP node.

    Args:
        gate: Optional PermissionGate or InteractivePermissionGate instance.
        name: Slug name of the MCP server being registered.
        command: Launcher executable name.
        args: Argument string for the launcher.

    Returns:
        Permission denial message if blocked, or None if registration is permitted.
    """
    if gate is None:
        return None
    tier = getattr(gate, "tier", None)
    if tier == "sandbox":
        return (
            "add_mcp_server is not available in sandbox tier. "
            "Ask the user to change the permission tier to 'guided' or higher."
        )

    interpreter_err = _check_interpreter_permission(gate, tier, command, args)
    if interpreter_err is not None:
        return interpreter_err

    req_action = getattr(gate, "require_action", None)
    if callable(req_action):
        action_decision = req_action(
            "add_mcp_server",
            f"Register MCP server {name!r}",
            f"{command} {args}".strip(),
        )
        allowed = getattr(action_decision, "allowed", None)
        if isinstance(allowed, bool) and not allowed:
            reason = getattr(action_decision, "reason", "action requires approval")
            return f"Permission Denied: {reason}"
    return None


def authorize_and_validate_mcp_env(
    gate: object | None,
    name: str,
    command: str,
    args: str,
    env_vars: dict[str, str] | None,
) -> str | None:
    """Validate control chars/env format and enforce MCP registration permissions."""
    err = validate_mcp_control_chars_and_env(args, env_vars)
    if err is not None:
        return f"Validation error: {err}"
    return check_mcp_registration_permission(gate, name, command, args)
