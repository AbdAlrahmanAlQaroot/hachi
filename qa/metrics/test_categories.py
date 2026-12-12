"""Resolve QA report categories from explicit metadata and test layout."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any


def load_module_categories(root: Path) -> dict[str, str]:
    """Load reviewed module categories when the optional classification file exists."""
    audit_file = root / "qa-module-reviewed.csv"
    if not audit_file.is_file():
        return {}

    categories: dict[str, str] = {}
    with audit_file.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            module = (row.get("module") or "").strip().replace("\\", "/")
            category = (row.get("reviewed_primary_category") or "").strip()
            if module and category:
                categories[module.removeprefix("./")] = category
    return categories


def _test_type(path: Path, root: Path) -> str:
    """Infer the test type from the conventional tests directory layout."""
    try:
        relative = path.resolve().relative_to(root.resolve())
    except (OSError, ValueError):
        relative = path

    parts = {part.casefold() for part in relative.parts[:-1]}
    if "unit" in parts:
        return "Unit"
    if "integration" in parts:
        return "Integration"
    return "General"


def category_for_item(
    item: Any,
    module_categories: dict[str, str],
    root: Path,
) -> str:
    """Resolve explicit markers, reviewed classifications, then test type."""
    for marker in item.iter_markers():
        if marker.name not in {"qa_category", "category"}:
            continue
        value = marker.kwargs.get("name")
        if value is None and marker.args:
            value = marker.args[0]
        if isinstance(value, str) and value.strip():
            return value.strip()

    item_path = getattr(item, "path", None)
    if item_path is None:
        return "General"

    path = Path(str(item_path))
    try:
        module_path = path.resolve().relative_to(root.resolve()).as_posix()
    except (ValueError, OSError):
        module_path = path.as_posix()
    if category := module_categories.get(module_path):
        return category
    return _test_type(path, root)
