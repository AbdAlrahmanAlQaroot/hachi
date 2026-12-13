from pathlib import Path

import pytest

from scripts.build_qa_dashboard import build_dashboard


def test_build_dashboard_copies_the_full_report_as_index(tmp_path: Path) -> None:
    report_dir = tmp_path / "reports"
    report_dir.mkdir()
    source = report_dir / "Hachi_Full_QA_Test_Report_12122026_120000.html"
    source.write_text("<html>QA results</html>", encoding="utf-8")

    dashboard = build_dashboard(report_dir, tmp_path / "site")

    assert dashboard == tmp_path / "site" / "index.html"
    assert dashboard.read_text(encoding="utf-8") == "<html>QA results</html>"


@pytest.mark.parametrize("report_count", [0, 2])
def test_build_dashboard_requires_exactly_one_report(
    tmp_path: Path,
    report_count: int,
) -> None:
    report_dir = tmp_path / "reports"
    report_dir.mkdir()
    for index in range(report_count):
        (report_dir / f"Hachi_Full_QA_Test_Report_{index}.html").write_text(
            "<html></html>", encoding="utf-8"
        )

    with pytest.raises(ValueError, match="exactly one full QA report"):
        build_dashboard(report_dir, tmp_path / "site")

    assert not (tmp_path / "site" / "index.html").exists()
