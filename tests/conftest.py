"""Shared setup for the unit tests.

These tests run without the FastAPI server, the Inngest dev server or a
browser: events are captured instead of sent, Inngest steps are driven by
the SDK's mocked trigger, and PDF rendering is stubbed out.
"""

import os
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# Dev mode: the Inngest SDK must not require a signing key when main.py
# registers functions at import time.
os.environ.setdefault("INNGEST_DEV", "1")

from report_store import reports  # noqa: E402

FIXTURE_DB = ROOT / "report.db"


@pytest.fixture(autouse=True)
def empty_report_store():
    """Each test starts and ends with an empty in-memory report store."""
    reports.clear()
    yield reports
    reports.clear()


SCHEMA = """
CREATE TABLE maintenance_reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    equipment_type TEXT NOT NULL,
    issue_type TEXT NOT NULL,
    urgency TEXT NOT NULL,
    assigned_team TEXT NOT NULL,
    confidence REAL NOT NULL,
    created_at DATE NOT NULL
)
"""


@pytest.fixture
def make_db(tmp_path):
    """Build a small maintenance_reports database with known rows."""

    def _make(rows):
        path = tmp_path / "reports.db"
        conn = sqlite3.connect(path)
        conn.execute(SCHEMA)
        conn.executemany(
            "INSERT INTO maintenance_reports "
            "(equipment_type, issue_type, urgency, assigned_team, confidence, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            rows,
        )
        conn.commit()
        conn.close()
        return str(path)

    return _make
