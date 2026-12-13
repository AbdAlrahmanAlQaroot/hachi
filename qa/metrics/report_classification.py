"""Render test groups separately from reviewed module classifications."""

from __future__ import annotations

import html
import json
from collections import defaultdict
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from qa.metrics.test_categories import test_group_for_path

_TEST_GROUPS = ("General", "Unit", "Integration")
_STATUSES = ("passed", "failed", "error", "skipped")


def test_group_for_result(result: Mapping[str, Any]) -> str:
    """Read a persisted test group or infer it from the test file path."""
    metadata_value = result.get("metadata_json")
    try:
        metadata = json.loads(metadata_value) if isinstance(metadata_value, str) else {}
    except (TypeError, ValueError):
        metadata = {}
    group = metadata.get("test_group") if isinstance(metadata, dict) else None
    if group in _TEST_GROUPS:
        return str(group)
    return test_group_for_path(Path(str(result.get("file_path") or "unknown")), Path.cwd())


def render_classification_sections(
    results: Sequence[Mapping[str, Any]],
    category_distribution_html: str,
    category_summary_html: str,
) -> str:
    """Render test group totals separately from reviewed module categories."""
    counts: dict[str, dict[str, int]] = defaultdict(
        lambda: {"total": 0, "other": 0, **dict.fromkeys(_STATUSES, 0)}
    )
    for result in results:
        group = test_group_for_result(result)
        status = str(result.get("status") or "other").lower()
        counts[group]["total"] += 1
        if status in _STATUSES:
            counts[group][status] += 1
        else:
            counts[group]["other"] += 1

    rows = []
    for group in _TEST_GROUPS:
        if group not in counts:
            continue
        values = counts[group]
        cells = "".join(
            f"<td>{values[column]:,}</td>"
            for column in ("total", "passed", "failed", "error", "skipped", "other")
        )
        rows.append(f"<tr><td>{html.escape(group)}</td>{cells}</tr>")
    table_body = "".join(rows) or '<tr><td colspan="7">No test results.</td></tr>'

    return f"""
<section class="section" id="test-group-summary">
<h2>TEST GROUP SUMMARY</h2>
<p class="subnote">General, Unit, and Integration groups come from each test file's directory.</p>
<div class="table-scroll"><table><thead><tr><th>Test group</th><th>Total</th>
<th>Passed</th><th>Failed</th><th>Errors</th><th>Skipped</th><th>Other</th></tr></thead>
<tbody>{table_body}</tbody></table></div>
</section>
<section class="section" id="module-classification-summary">
<h2>MODULE CLASSIFICATION SUMMARY</h2>
<p class="subnote">Reviewed M4 classifications are resolved per test module.
Modules without a reviewed classification appear as Uncategorized.</p>
<div class="grid2">
<div><h3>Module classification distribution</h3>{category_distribution_html}</div>
<div><h3>Module classification totals</h3>{category_summary_html}</div>
</div>
</section>"""
