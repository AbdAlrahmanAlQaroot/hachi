"""Tests for the bundled go.og skill."""

from __future__ import annotations

from hachi.core.skills._skill_packs import _default_skills_root
from hachi.og_engine.engine import SkillEngine


def test_go_skill_loads_and_routes() -> None:
    """go.og loads cleanly, documents case escaping, and routes Go queries."""
    go_path = _default_skills_root() / "technical" / "go.og"
    assert go_path.is_file()

    engine = SkillEngine()
    engine.load_file(go_path)

    assert engine.failed_files == []
    node = engine.get_node("go:core_go")
    assert node is not None
    assert node.name == "core_go"

    assert "get_go_module_latest" in node.api_defs
    api = node.api_defs["get_go_module_latest"]
    assert api["method"] == "GET"
    assert api["endpoint"] == "https://proxy.golang.org/{module}/@latest"
    assert "github.com/!azure/azure-sdk-for-go" in api["description"]

    steps_text = "\n".join(node.steps)
    assert "!lowercase" in steps_text
    assert "github.com/!azure/azure-sdk-for-go" in steps_text

    results = engine.search("go module version proxy.golang.org")
    assert any(r["name"] == "core_go" for r in results)

    assert node.assertions == ['assert module != "" "A Go module path is required."']
