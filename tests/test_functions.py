"""Background job logic in functions.py, driven by Inngest's mocked trigger.

The mocked trigger skips sleeps, so no test waits for the 8-second step.
The build-report step is stubbed so no browser is launched.
"""

import asyncio
from types import SimpleNamespace

import inngest
import pytest
from inngest.experimental import mocked

import functions

mock_client = mocked.Inngest(app_id="test", is_production=False)

BUILT = {
    "report_id": "r1",
    "topic": "Ventilators",
    "summary": "stub",
    "file": "reports/r1.pdf",
    "total_reports": 200,
    "average_confidence": 0.8,
}


def requested(report_id="r1", topic="Ventilators"):
    return inngest.Event(name="report/requested", data={"id": report_id, "topic": topic})


# --- make_report -----------------------------------------------------------


def test_pending_report_is_built_and_marked_done(empty_report_store):
    empty_report_store["r1"] = {"id": "r1", "topic": "Ventilators", "status": "pending"}

    result = mocked.trigger(
        functions.make_report,
        requested(),
        mock_client,
        step_stubs={"build-report": BUILT},
    )

    assert result.status is mocked.Status.COMPLETED
    assert result.output == BUILT
    assert empty_report_store["r1"]["status"] == "done"
    assert empty_report_store["r1"]["result"] == BUILT


def test_done_report_returns_stored_result_without_rebuilding(empty_report_store, monkeypatch):
    stored = dict(BUILT, summary="already built")
    empty_report_store["r1"] = {"id": "r1", "status": "done", "result": stored}

    async def must_not_build(*args):
        raise AssertionError("a finished report must not be rebuilt")

    monkeypatch.setattr(functions, "build_report", must_not_build)

    result = mocked.trigger(functions.make_report, requested(), mock_client)

    assert result.status is mocked.Status.COMPLETED
    assert result.output == stored


def test_failed_report_is_not_retried(empty_report_store, monkeypatch):
    empty_report_store["r1"] = {"id": "r1", "status": "failed", "error": "renderer crashed"}

    async def must_not_build(*args):
        raise AssertionError("a permanently failed report must not run again")

    monkeypatch.setattr(functions, "build_report", must_not_build)

    result = mocked.trigger(functions.make_report, requested(), mock_client)

    assert result.status is mocked.Status.COMPLETED
    assert result.output == {"status": "failed", "report_id": "r1", "error": "renderer crashed"}
    assert empty_report_store["r1"]["status"] == "failed"


def test_failed_report_without_error_message_gets_the_default(empty_report_store):
    empty_report_store["r1"] = {"id": "r1", "status": "failed"}

    result = mocked.trigger(functions.make_report, requested(), mock_client)

    assert result.output["error"] == "Report generation failed after retries"


def test_make_report_is_configured_for_idempotency_retries_and_concurrency():
    opts = functions.make_report._opts

    assert opts.idempotency == "event.data.id"
    assert opts.retries == 2
    assert opts.concurrency[0].limit == 2


# --- build_report ----------------------------------------------------------


def test_build_report_fails_on_purpose_for_the_fail_topic():
    with pytest.raises(RuntimeError, match="Intentional"):
        asyncio.run(functions.build_report("r1", "fail"))


def test_build_report_shapes_the_engine_result(monkeypatch):
    calls = []

    def fake_generate_report(report_id):
        calls.append(report_id)
        return {"file": f"reports/{report_id}.pdf", "total_reports": 200, "average_confidence": 0.812}

    monkeypatch.setattr(functions, "generate_report", fake_generate_report)

    result = asyncio.run(functions.build_report("r1", "Ventilators"))

    assert calls == ["r1"]
    assert result == {
        "report_id": "r1",
        "topic": "Ventilators",
        "summary": "Biomedical equipment maintenance report generated for: Ventilators",
        "file": "reports/r1.pdf",
        "total_reports": 200,
        "average_confidence": 0.812,
    }


# --- mark_report_failed (on_failure handler) --------------------------------


def failure_ctx(report_id):
    # Inngest passes the original event nested under event.data.event.
    data = {"event": {"data": {"id": report_id}}} if report_id else {}
    return SimpleNamespace(event=SimpleNamespace(data=data))


def test_mark_report_failed_records_the_failure(empty_report_store):
    empty_report_store["r1"] = {"id": "r1", "status": "pending"}

    result = asyncio.run(functions.mark_report_failed(failure_ctx("r1")))

    assert result == {"status": "failed", "report_id": "r1"}
    assert empty_report_store["r1"]["status"] == "failed"
    assert empty_report_store["r1"]["error"] == "Report generation failed after retries"


def test_mark_report_failed_ignores_unknown_reports(empty_report_store):
    result = asyncio.run(functions.mark_report_failed(failure_ctx("missing")))

    assert result == {"status": "failed", "report_id": "missing"}
    assert empty_report_store == {}


def test_mark_report_failed_tolerates_a_missing_event_payload(empty_report_store):
    result = asyncio.run(functions.mark_report_failed(failure_ctx(None)))

    assert result == {"status": "failed", "report_id": None}


# --- heartbeat --------------------------------------------------------------


def test_heartbeat_counts_reports_by_status(empty_report_store):
    for i, status in enumerate(["pending", "pending", "done", "failed", "unknown"]):
        empty_report_store[str(i)] = {"id": str(i), "status": status}

    result = mocked.trigger(
        functions.heartbeat,
        inngest.Event(name="inngest/scheduled.timer"),
        mock_client,
    )

    assert result.output == {"pending": 2, "done": 1, "failed": 1}


# --- restart_proof ----------------------------------------------------------


def test_restart_proof_completes_all_steps():
    result = mocked.trigger(
        functions.restart_proof,
        inngest.Event(name="restart/test"),
        mock_client,
    )

    assert result.status is mocked.Status.COMPLETED
    assert result.output == {
        "status": "completed",
        "step_one": "step one complete",
        "step_three": "step three complete",
    }
