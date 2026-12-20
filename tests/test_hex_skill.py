"""Tests for the bundled hex.og skill."""

from __future__ import annotations

from hachi.core.skills._skill_packs import _default_skills_root
from hachi.og_engine.engine import SkillEngine


def test_hex_skill_loads_and_routes() -> None:
    """hex.og loads cleanly, projects minimal fields, and routes Hex queries."""
    hex_path = _default_skills_root() / "technical" / "hex.og"
    assert hex_path.is_file()

    engine = SkillEngine()
    engine.load_file(hex_path)

    assert engine.failed_files == []
    node = engine.get_node("hex:core_hex")
    assert node is not None
    assert node.name == "core_hex"

    assert "get_hex_package" in node.api_defs
    api = node.api_defs["get_hex_package"]
    assert api["method"] == "GET"
    assert api["endpoint"] == "https://hex.pm/api/packages/{package}"

    fields = [f.strip() for f in api["fields"].split(",") if f.strip()]
    assert "releases" not in fields
    assert fields == [
        "latest_stable_version",
        "latest_version",
        "meta.description",
        "meta.licenses",
        "meta.links",
        "html_url",
        "docs_html_url",
        "downloads",
    ]

    results = engine.search("hex package version elixir mix")
    assert any(r["name"] == "core_hex" for r in results)

    assert node.assertions == ['assert package != "" "A Hex package name is required."']
