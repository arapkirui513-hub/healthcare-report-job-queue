"""HTML building and the generate_report pipeline, with the browser stubbed."""

import os

from report_engine import render

DATA = {
    "total_reports": 2,
    "average_confidence": 0.85,
    "top_equipment": [{"equipment_type": "Ventilator", "report_count": 2}],
    "urgency_breakdown": [{"urgency": "critical", "report_count": 2}],
    "all_reports": [
        {
            "equipment_type": "Ventilator",
            "issue_type": "Alarm fault",
            "urgency": "critical",
            "assigned_team": "Biomed",
            "confidence": 0.9,
            "created_at": "2026-01-03",
        },
    ],
}


def test_build_html_contains_every_section():
    html = render.build_html(DATA)

    assert html.lstrip().startswith("<!DOCTYPE html>")
    assert "<td>Ventilator</td>" in html
    assert "<td>critical</td>" in html
    assert "<td>Alarm fault</td>" in html
    assert "<td>2026-01-03</td>" in html


def test_build_html_formats_confidence_to_three_decimals():
    assert "<td>0.900</td>" in render.build_html(DATA)


def test_generate_report_writes_to_the_report_id_path(make_db, tmp_path, monkeypatch):
    rendered = []

    def fake_render_pdf(html, output_path):
        rendered.append((html, output_path))

    monkeypatch.setattr(render, "render_pdf", fake_render_pdf)
    db = make_db([("Ventilator", "Leak", "high", "Biomed", 0.8, "2026-01-02")])
    reports_dir = tmp_path / "out"

    result = render.generate_report("abc-123", db_path=db, reports_dir=str(reports_dir))

    expected_path = os.path.join(str(reports_dir), "abc-123.pdf")
    assert result == {
        "report_id": "abc-123",
        "file": expected_path,
        "total_reports": 1,
        "average_confidence": 0.8,
    }
    assert reports_dir.is_dir()
    assert len(rendered) == 1
    html, output_path = rendered[0]
    assert output_path == expected_path
    assert "<td>Leak</td>" in html
