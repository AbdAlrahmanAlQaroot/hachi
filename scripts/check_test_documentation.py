"""Require a test guide when a pull request changes code."""

from __future__ import annotations

import argparse
import subprocess
import sys

_CODE_PREFIXES = ("src/", "frontend/src/", "tests/", "scripts/")
_GUIDE_PREFIX = "docs/testing/"


def _changed_paths(base: str, head: str) -> list[str]:
    """Return paths changed between two Git revisions."""
    result = subprocess.run(
        ["git", "diff", "--name-only", f"{base}...{head}"],
        check=True,
        capture_output=True,
        text=True,
    )
    return [path for path in result.stdout.splitlines() if path]


def _requires_guide(path: str) -> bool:
    """Return whether a changed path contains code covered by the guide rule."""
    return path.startswith(_CODE_PREFIXES)


def _is_guide(path: str) -> bool:
    """Return whether a changed path is a Markdown guide under docs/testing."""
    return path.startswith(_GUIDE_PREFIX) and path.endswith(".md")


def main() -> int:
    """Check that code changes include a changed test guide."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", help="base revision for the pull request")
    parser.add_argument("head", help="head revision for the pull request")
    args = parser.parse_args()

    paths = _changed_paths(args.base, args.head)
    code_paths = [path for path in paths if _requires_guide(path)]
    guide_paths = [path for path in paths if _is_guide(path)]
    if code_paths and not guide_paths:
        print("Code changes need a human-written guide under docs/testing/.")
        print("Changed code:")
        for path in code_paths:
            print(f"  {path}")
        return 1

    if code_paths:
        print(f"Found {len(guide_paths)} test guide(s) for {len(code_paths)} code change(s).")
    else:
        print("No code changes require a test guide.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
