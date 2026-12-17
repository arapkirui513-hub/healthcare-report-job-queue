"""HTTP contract of main.py: validation, 202 Accepted, status lookup."""

import pytest
from fastapi.testclient import TestClient

import main


@pytest.fixture
def sent_events(monkeypatch):
    """Capture events instead of sending them to Inngest."""
    events = []

    async def fake_send(event, *args, **kwargs):
        events.append(event)
        return ["test-event-id"]

    monkeypatch.setattr(main.client, "send", fake_send)
    return events


@pytest.fixture
def api():
    return TestClient(main.app)


def test_health(api):
    response = api.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.parametrize(
    "payload",
    [{}, {"topic": ""}, {"topic": "   "}, {"topic": 123}, {"topic": None}],
    ids=["missing", "empty", "whitespace", "not-a-string", "null"],
)
def test_create_report_rejects_invalid_topic(api, sent_events, empty_report_store, payload):
    response = api.post("/reports", json=payload)

    assert response.status_code == 400
    assert response.json() == {"detail": "topic is required"}
    assert sent_events == []
    assert empty_report_store == {}


def test_create_report_returns_202_and_stores_a_pending_report(api, sent_events, empty_report_store):
    response = api.post("/reports", json={"topic": "  Ventilator maintenance  "})

    assert response.status_code == 202
    body = response.json()
    assert body["status"] == "pending"
    assert body["topic"] == "Ventilator maintenance"
    assert empty_report_store[body["id"]] == body


def test_create_report_sends_one_report_requested_event(api, sent_events):
    body = api.post("/reports", json={"topic": "Infusion pumps"}).json()

    assert len(sent_events) == 1
    event = sent_events[0]
    assert event.name == "report/requested"
    assert event.data == {"id": body["id"], "topic": "Infusion pumps"}


def test_each_request_gets_its_own_report_id(api, sent_events):
    first = api.post("/reports", json={"topic": "A"}).json()
    second = api.post("/reports", json={"topic": "A"}).json()

    assert first["id"] != second["id"]


def test_get_report_returns_the_stored_report(api, sent_events):
    created = api.post("/reports", json={"topic": "Defibrillators"}).json()

    response = api.get(f"/reports/{created['id']}")

    assert response.status_code == 200
    assert response.json() == created


def test_get_unknown_report_returns_404(api):
    response = api.get("/reports/does-not-exist")

    assert response.status_code == 404
    assert response.json() == {"detail": "report not found"}
