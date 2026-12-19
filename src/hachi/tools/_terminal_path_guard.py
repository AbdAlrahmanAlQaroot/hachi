"""Filesystem path permission checks for allowlisted terminal commands."""

from __future__ import annotations

import os
import shlex
from pathlib import Path
from typing import Protocol

_READ_STEMS: frozenset[str] = frozenset({"cat", "type", "head", "tail"})
_LIST_STEMS: frozenset[str] = frozenset({"ls", "dir", "find", "tree"})
_MKDIR_STEMS: frozenset[str] = frozenset({"mkdir", "md"})
_COPY_STEMS: frozenset[str] = frozenset({"cp", "copy"})
_MOVE_STEMS: frozenset[str] = frozenset({"mv", "move", "ren", "rename"})

# Flags whose immediately following token is a non-path parameter value.
_VALUE_FLAGS: dict[str, frozenset[str]] = {
    "head": frozenset({"-n", "-c", "--lines", "--bytes"}),
    "tail": frozenset({"-n", "-c", "--lines", "--bytes"}),
    "find": frozenset(
        {
            "-name",
            "-iname",
            "-path",
            "-ipath",
            "-regex",
            "-type",
            "-maxdepth",
            "-mindepth",
            "-size",
            "-mtime",
            "-user",
            "-group",
            "-perm",
        }
    ),
    "tree": frozenset({"-L", "-P", "-I"}),
}


class _PathDecision(Protocol):
    @property
    def allowed(self) -> bool: ...

    @property
    def reason(self) -> str: ...


class PathGate(Protocol):
    """Minimal PermissionGate protocol needed to check resolved command paths."""

    def check_path(self, path: str, operation: str) -> _PathDecision:
        """Check whether *path* is permitted for *operation*."""
        ...


def _tokenize(command: str) -> list[str]:
    try:
        return shlex.split(command.strip(), posix=(os.name != "nt"))
    except ValueError:
        return command.strip().split()


def _extract_path_args(stem: str, args: list[str]) -> list[str]:
    """Return path operand tokens for *stem*, skipping option flags and value args."""
    skip_next_for = _VALUE_FLAGS.get(stem, frozenset())
    paths: list[str] = []
    skip_next = False
    for raw in args:
        tok = raw.strip("\"'")
        if not tok:
            continue
        if skip_next:
            skip_next = False
            continue
        if tok.startswith("-"):
            if tok in skip_next_for:
                skip_next = True
            continue
        paths.append(tok)
    return paths


def _resolve_against(token: str, effective_cwd: Path) -> Path:
    path = Path(token).expanduser()
    return path.resolve() if path.is_absolute() else (effective_cwd / path).resolve()


def _check_all(gate: PathGate, targets: list[Path], operation: str) -> str | None:
    for target in targets:
        decision = gate.check_path(str(target), operation)
        if not decision.allowed:
            return f"Permission Denied: {decision.reason}"
    return None


def _check_copy_or_move(
    gate: PathGate, args: list[str], effective_cwd: Path, *, is_move: bool
) -> str | None:
    if len(args) < 2:
        return None
    src = _resolve_against(args[-2], effective_cwd)
    dst = _resolve_against(args[-1], effective_cwd)
    denied = _check_all(gate, [dst], "write")
    if denied is not None:
        return denied
    return _check_all(gate, [src], "delete" if is_move else "read")


def check_terminal_paths(gate: PathGate, command: str, cwd: str) -> str | None:
    """Resolve and permission-check path operands of safe filesystem commands.

    ``PermissionGate.check_command`` resolves tokens against the process working
    directory, not the ``cwd`` passed to ``run_terminal_command``, and only checks
    ``blocked_paths``. This helper resolves operands against ``cwd`` and enforces
    full ``check_path`` tier rules for read, list, mkdir, copy, move, and rename
    commands.

    Returns:
        A ``"Permission Denied: ..."`` message if any target is disallowed, or
        ``None`` when all checked paths are permitted.
    """
    argv = _tokenize(command)
    if not argv:
        return None

    stem = Path(argv[0].strip("\"'")).stem.lower().removesuffix(".exe")
    effective_cwd = Path(cwd).expanduser().resolve()
    args = _extract_path_args(stem, argv[1:])

    result: str | None = None
    if stem in _READ_STEMS:
        result = _check_all(gate, [_resolve_against(tok, effective_cwd) for tok in args], "read")
    elif stem in _LIST_STEMS:
        targets = (
            [_resolve_against(tok, effective_cwd) for tok in args] if args else [effective_cwd]
        )
        result = _check_all(gate, targets, "list")
    elif stem in _MKDIR_STEMS:
        result = _check_all(gate, [_resolve_against(tok, effective_cwd) for tok in args], "write")
    elif stem in _COPY_STEMS or stem in _MOVE_STEMS:
        result = _check_copy_or_move(gate, args, effective_cwd, is_move=stem in _MOVE_STEMS)
    return result
