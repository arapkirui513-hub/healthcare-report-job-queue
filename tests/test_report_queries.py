"""SQL aggregates in report_engine/report_queries.py and render.get_all_reports."""

from report_engine.render import get_all_reports
from report_engine.report_queries import get_report_data

from .conftest import FIXTURE_DB

ROWS = [
    # equipment, issue, urgency, team, confidence, created_at
    ("Ventilator", "Alarm fault", "critical", "Biomed", 0.9, "2026-01-03"),
    ("Ventilator", "Leak", "high", "Biomed", 0.8, "2026-01-02"),
    ("Infusion pump", "Occlusion", "low", "Biomed", 0.7, "2026-01-01"),
    ("Monitor", "Display", "normal", "IT", 0.6, "2026-01-04"),
]


def test_totals_and_average(make_db):
    data = get_report_data(make_db(ROWS))

    assert data["total_reports"] == 4
    assert data["average_confidence"] == 0.75


def test_average_is_rounded_to_three_decimals(make_db):
    rows = [ROWS[0][:4] + (c,) + ROWS[0][5:] for c in (0.1, 0.2, 0.2)]

    assert get_report_data(make_db(rows))["average_confidence"] == 0.167


def test_top_equipment_is_ordered_by_count(make_db):
    data = get_report_data(make_db(ROWS))

    assert data["top_equipment"][0] == {"equipment_type": "Ventilator", "report_count": 2}
    assert len(data["top_equipment"]) == 3


def test_top_equipment_is_limited_to_five(make_db):
    rows = [(f"Device {i}", "x", "low", "Biomed", 0.5, "2026-01-01") for i in range(8)]

    assert len(get_report_data(make_db(rows))["top_equipment"]) == 5


def test_urgency_breakdown_is_in_severity_order(make_db):
    data = get_report_data(make_db(ROWS))

    assert [row["urgency"] for row in data["urgency_breakdown"]] == ["critical", "high", "normal", "low"]


def test_all_reports_are_newest_first(make_db):
    rows = get_all_reports(make_db(ROWS))

    assert [row["created_at"] for row in rows] == ["2026-01-04", "2026-01-03", "2026-01-02", "2026-01-01"]
    assert set(rows[0]) == {"equipment_type", "issue_type", "urgency", "assigned_team", "confidence", "created_at"}


def test_committed_fixture_is_consistent():
    """The checked-in synthetic report.db: 200 rows, urgency counts add up."""
    data = get_report_data(str(FIXTURE_DB))

    assert data["total_reports"] == 200
    assert sum(row["report_count"] for row in data["urgency_breakdown"]) == data["total_reports"]
    assert len(get_all_reports(str(FIXTURE_DB))) == 200
