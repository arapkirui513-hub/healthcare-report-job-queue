# Healthcare Report Job Queue

[![CI](https://github.com/arapkirui513-hub/healthcare-report-job-queue/actions/workflows/ci.yml/badge.svg)](https://github.com/arapkirui513-hub/healthcare-report-job-queue/actions/workflows/ci.yml)

A FastAPI + Inngest background job system for asynchronous biomedical equipment maintenance reports.

> **Status:** Locally verified with the Inngest Dev Server · synthetic maintenance data (200-record SQLite fixture) · no public deployment
>
> **Builds on:** [biomedical-report-generator](https://github.com/arapkirui513-hub/biomedical-report-generator), the synchronous Query → Render → Store → Serve pipeline this project runs as durable background jobs. **Write-up:** [case study](https://kevinkirui.engineer/work/maintenance-reporting-pipeline).

The project demonstrates the durable background-job pattern:

**Accept fast -> work in the background -> report status**

The current Phase B implementation connects the background job to a real biomedical maintenance report-generation pipeline.

## What it does

The API accepts a report request and returns a `202 Accepted` response with a report ID before the background report completes.

Inngest then processes the report asynchronously.

The system currently demonstrates:

- FastAPI HTTP API
- Inngest background functions
- Durable step execution
- Real biomedical maintenance report generation
- SQLite-backed synthetic maintenance data
- HTML -> PDF rendering with Playwright and Google Chrome
- Report status tracking
- Retry handling
- Failure handling
- Scheduled cron heartbeat
- Inngest-native idempotency
- In-memory report state for local development

## Architecture

```text
Client
  |
  | POST /reports
  v
FastAPI
  |
  | 202 Accepted
  | {id, topic, status: pending}
  v
Inngest event: report/requested
  |
  v
make-report
  |
  +-- build-report
  |       |
  |       +-- SQLite maintenance data
  |       |
  |       +-- aggregate report data
  |       |
  |       +-- build HTML
  |       |
  |       +-- Playwright + Google Chrome
  |       |
  |       +-- A4 PDF
  |       |
  |       +-- success -> done
  |       |
  |       +-- failure -> retry
  |
  +-- on_failure
          |
          +-- failed

GET /reports/{id}
  |
  +-- pending
  +-- done
  +-- failed
```

## Requirements

- Python 3.13+
- FastAPI
- Uvicorn
- Inngest Python SDK
- Playwright
- Google Chrome
- Node.js / npm for the Inngest Dev Server

## Local setup

Create and activate the virtual environment:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
python -m pip install -r requirements.txt
```

Start FastAPI:

```powershell
python -m uvicorn main:app --reload --port 8000
```

Start the Inngest Dev Server in another terminal:

```powershell
npx inngest-cli@latest dev -u http://localhost:8000/api/inngest
```

Open the Inngest dashboard:

```text
http://localhost:8288
```

## Unit tests

The unit tests run without the FastAPI server, the Inngest Dev Server or a browser. Events are captured instead of sent, Inngest steps run through the SDK's mocked trigger (sleeps are skipped), and PDF rendering is stubbed.

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest
```

They cover:

- **API:** topic validation (400), `202 Accepted` with a pending report, one `report/requested` event per request, status lookup and `404`
- **Background job:** a pending report is built and marked done; a done report returns its stored result without rebuilding; a failed report is not retried; the failure handler marks reports failed; heartbeat counts by status; the idempotency, retry and concurrency settings
- **Report queries:** totals, rounded average confidence, top-5 equipment, urgency in severity order, newest-first detail rows, and the committed 200-row fixture's urgency counts adding up to the total
- **Rendering:** HTML sections and confidence formatting, and `generate_report` writing to `reports/<report_id>.pdf`

CI runs them on every push to `main` and every pull request. `test_idempotency.py` and `test_concurrency.py` in the repository root are manual integration scripts: they need the server and the Inngest Dev Server running, so they are not part of the unit test run.

## API endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Health check |
| POST | `/reports` | Create a background report job |
| GET | `/reports/{id}` | Check report status |
| GET / POST / PUT | `/api/inngest` | Inngest function serving endpoint |

### Create a report

```powershell
Invoke-RestMethod `
    -Uri "http://localhost:8000/reports" `
    -Method POST `
    -ContentType "application/json" `
    -Body '{"topic":"Biomedical Equipment Maintenance Operations Report"}'
```

Successful requests return `202 Accepted`:

```json
{
  "id": "report-id",
  "topic": "Biomedical Equipment Maintenance Operations Report",
  "status": "pending"
}
```

### Verified Phase B execution

The background job now executes the real biomedical maintenance report-generation pipeline.

Final end-to-end local verification:

```text
=== POST /reports ===
Status: 202
Elapsed: ~2039 ms

Report ID:
2b61171b-926e-4fea-b8f7-19dfaa1f2e09

Initial status:
pending

Final status:
done
```

The completed job returned:

```json
{
  "id": "2b61171b-926e-4fea-b8f7-19dfaa1f2e09",
  "topic": "Biomedical Equipment Maintenance Operations Report - Final Phase B Verification",
  "status": "done",
  "result": {
    "report_id": "2b61171b-926e-4fea-b8f7-19dfaa1f2e09",
    "topic": "Biomedical Equipment Maintenance Operations Report - Final Phase B Verification",
    "summary": "Biomedical equipment maintenance report generated for: Biomedical Equipment Maintenance Operations Report - Final Phase B Verification",
    "file": "reports\\2b61171b-926e-4fea-b8f7-19dfaa1f2e09.pdf",
    "total_reports": 200,
    "average_confidence": 0.884
  }
}
```

The generated PDF was verified at 67,592 bytes.

The HTTP request returned 202 Accepted with status: pending before the background report completed. The measured request latency was approximately 2.04 seconds. This confirms that the report-generation work completes outside the initial request lifecycle.

The report engine uses synchronous Playwright inside asyncio.to_thread() so the browser subprocess can run correctly in the Windows/Inngest execution environment.

### Slow background-job runtime verification

The report polling test checks the status every 2 seconds. A real report-generation run produced:

```text
Poll 1: status=pending
Poll 2: status=pending
Poll 3: status=pending
Poll 4: status=done
```
This confirms that the API initially returns a pending report and that the background workflow remains pending across multiple polling intervals before completing the report-generation pipeline.

### Check report status

```powershell
Invoke-RestMethod "http://localhost:8000/reports/{id}"
```

Completed reports contain:

```json
{
  "id": "report-id",
  "topic": "Biomedical Equipment Maintenance Operations Report",
  "status": "done",
  "result": {
    "report_id": "report-id",
    "topic": "Biomedical Equipment Maintenance Operations Report",
    "summary": "Biomedical equipment maintenance report generated for: Biomedical Equipment Maintenance Operations Report",
    "file": "reports\\report-id.pdf",
    "total_reports": 200,
    "average_confidence": 0.884
  }
}
```

## Failure and retry behavior

The system distinguishes invalid input from background processing failure.

### Invalid input

A request without a valid `topic` is rejected immediately:

```text
POST /reports
{}
    |
    v
400 Bad Request
```

No background event is sent.

Invalid input is rejected immediately with `400` and no event is sent, while valid jobs that fail during processing are retried automatically because the failure may be temporary.

### Background failure

The topic `fail` intentionally raises an exception inside report generation:

```text
POST /reports
{"topic":"fail"}
    |
    v
202 Accepted
    |
    v
make-report
    |
    v
failure
    |
    v
retry
    |
    v
retry
    |
    v
final failure
    |
    v
make-report (failure)
    |
    v
status = failed
```

The `make-report` function is configured with:

```python
retries=2
```

This configures two retries after the initial attempt.

The final failure is handled by the `on_failure` function, which updates the report state to `failed`.

## Cron heartbeat

The project includes an Inngest cron function named `heartbeat`.

Current development schedule:

```text
* * * * *
```

This runs every minute and counts:

- pending reports
- completed reports
- failed reports

Example heartbeat output:

```json
{
  "done": 1,
  "failed": 1,
  "pending": 0
}
```

### Cron examples

Daily at 08:00:

```text
0 8 * * *
```

Sunday at 22:00:

```text
0 22 * * 0
```

## Inngest functions

| Function | Trigger | Purpose |
|---|---|---|
| `say-hello` | `test/hello` | Stage 1 background-job demonstration |
| `make-report` | `report/requested` | Processes report jobs with retries and concurrency limit of 2 |
| `restart-proof` | `restart/test` | Three-step durable restart demonstration |
| `heartbeat` | `* * * * *` | Reports pending/done/failed counts |

The `make-report` failure handler is triggered by `inngest/function.failed` and records the final failed state.

## Execution evidence

### Stage 3 - failure handling

The Inngest dashboard shows the parent `make-report` execution with `build-report` running three total attempts: the initial attempt plus two retries, followed by terminal failure.

![Stage 3 retry trace](docs/screenshots/stage-3-retry-trace.png)

![Failure retry regression](docs/screenshots/21-failure-retry-regression.png)

The separate failure-handler run is retained as supporting evidence:

![Stage 3 failure handler](docs/screenshots/stage-3-failure-handler.png)

### Stage 4 - cron heartbeat

The Inngest dashboard shows the heartbeat firing on the `* * * * *` schedule and returning report counts.

![Stage 4 heartbeat](docs/screenshots/stage-4-cron-heartbeat.png)

Example observed output:

```json
{
  "done": 1,
  "failed": 1,
  "pending": 0
}
```

### Durable restart verification

The `restart-proof` function demonstrates durable step execution across an application restart.

The function contains three steps:

1. `step-one` - checkpointed `step.run` step.
2. `step-two` - durable 8-second sleep.
3. `step-three` - checkpointed `step.run` step.

The restart experiment was performed by starting a `restart/test` event, allowing `step-one` to complete and `step-two` to begin, then stopping the FastAPI process while the Inngest Development Server remained running. FastAPI was restarted during the same execution.

After the application restarted, the existing execution resumed and completed `step-two` and `step-three`. The Inngest trace retained the completed `step-one` checkpoint rather than creating a second `step-one` execution.

The completed run showed:

```text
restart-proof
├── step-one       91ms
├── step-two       8.000s
├── step-three     1m 31s
└── Finalization   121ms
```

The extended total duration reflects the application restart during the workflow.

![Durable restart verification](docs/screenshots/19-durable-restart.png)

This verifies that completed Inngest steps are preserved across an application restart and that the workflow can resume from its checkpoint.

### Concurrency verification

The `make-report` function is configured with a function-level concurrency limit of 2:

```python
concurrency=[{"limit": 2}]
```

Five `report/requested` events were submitted concurrently. All five requests returned `202 Accepted` with an initial `pending` status.

The Inngest Development Server showed the five corresponding `make-report` executions. The function configuration confirms a maximum concurrency of 2 for the function.

![Concurrency execution evidence](docs/screenshots/18-concurrency-queue.png)

![Concurrency configuration](docs/screenshots/20-concurrency-config.png)

A queue should be allowed to slow down when work is expensive or downstream capacity is limited, so jobs wait safely instead of overwhelming the service or causing failures.

## Implementation stages

### Stage 0

FastAPI server and health endpoint.

### Stage 1

First Inngest background function with a durable sleep step.

### Stage 2

Asynchronous report creation, status polling, and background report generation.

### Stage 3

Intentional failure path, two retries, and final failure handling.

### Stage 4

One-minute cron heartbeat with report-state counts.

### Phase B

Replaced the simulated report-building operation with the real biomedical maintenance report-generation pipeline.

The background job now executes:

1. Query synthetic maintenance data from SQLite.
2. Calculate report aggregations.
3. Build the HTML report.
4. Render the report to A4 PDF using Playwright and system Google Chrome.
5. Store the generated PDF under `reports/{id}.pdf`.
6. Return the generated artifact metadata through the report status endpoint.

## Current storage limitation

Report state is currently stored in an in-memory Python dictionary.

This is intentional for the local assignment implementation.

Restarting the FastAPI process clears the report records. Inngest provides durable execution for the background function, but the application's report state is not yet persisted in a database.

A production implementation would use durable application storage such as PostgreSQL.

### Synthetic database fixture

The repository includes `report.db` as a checked-in synthetic fixture containing 200 maintenance-report records. It is intentionally committed so the report-generation pipeline is immediately reproducible after cloning without requiring a separate database-seeding step.

## Git checkpoints

```text
Stage 0: hello server
Stage 1: add Inngest background function
Stage 2: add background report jobs
Stage 3: add retries and failure handling
Stage 4: add cron heartbeat
Phase B: integrate real biomedical report generation
```

## Project status

The core background-job workflow, failure handling, scheduled heartbeat, idempotency, concurrency control, durable restart behavior, and Phase B biomedical report-generation pipeline have been implemented and verified locally with the Inngest Development Server.

### HTTP validation evidence

Invalid requests are rejected before any background event is sent.

```text
=== Missing topic ===
Status: 400
Response: {"detail":"topic is required"}

=== Unknown report ===
Status: 404
Response: {"detail":"report not found"}
```

### Idempotency

`make-report` uses two layers of duplicate protection.

**Primary: Inngest-native idempotency**

```python
idempotency="event.data.id"
```

The report ID is the idempotency key. This prevents duplicate `report/requested` events with the same report ID from triggering another `make-report` execution within the configured 24-hour idempotency window.

**Secondary: application-level status guard**

Before starting the slow work, `make-report` checks the existing report state:

- `done` reports return their existing result without rebuilding the report.
- `failed` reports return the recorded failure without starting another build.
- `pending` reports remain eligible to execute so Inngest retries are not blocked.

This provides application-level protection in addition to the Inngest-native idempotency mechanism.

#### Runtime verification

The Phase B idempotency test uses the real biomedical maintenance report-generation workflow:

1. Created a report through `POST /reports`.
2. Waited for the real PDF-generation job to reach done.
3. Sent a second `report/requested` event using the same report ID.
4. Checked the Inngest Development Server run history.

Test report ID:

```text
dd29e1f5-d179-4092-ba1b-7744798d84fd
```

The run history showed one `make-report` execution for the test while the surrounding runs were scheduled heartbeat executions. No second `make-report` execution appeared after the duplicate event.

This verifies the configured Inngest-native idempotency behavior against the real Phase B report-generation workflow in the local Inngest Development Server.
