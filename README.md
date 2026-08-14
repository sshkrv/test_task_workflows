# AI Asset Generation Service

A small slice of a SaaS platform where users generate creative assets (marketing copy, product images) by triggering AI workflows. FastAPI backend, React UI, mocked AI calls.

## Running it

Backend (Python 3.11+):

```bash
cd backend
python3.11 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --reload   # http://localhost:8000, docs at /docs
```

Frontend:

```bash
cd frontend
npm install && npm run dev               # http://localhost:5173
```

Tests:

```bash
cd backend && .venv/bin/python -m pytest tests/ -v
```

The database is SQLite (`backend/assets.db`), created and seeded automatically on startup with one hardcoded org ("Acme Inc") and two projects.

## Data model and why

```
Organization 1--* Project 1--* Asset 1--* AssetVersion
                         \
                          *--* WorkflowRun --(created_by_run_id)--> AssetVersion
```

Four core tables plus the org:

- **Project** — belongs to an org, contains assets.
- **Asset** — the durable, user-facing thing. It has an identity (`id`, `name`, `asset_type`) but *no content of its own*.
- **AssetVersion** — the content lives here. Each version is an immutable snapshot with a `version_number` and a `created_by_run_id` back-reference to the run that produced it.
- **WorkflowRun** — one execution attempt: `workflow_type`, `inputs`, `status`, `error`, `cost_usd`, `latency_ms`, timestamps, an optional `asset_id` target, and `retry_of_run_id` linking retries to the failed run they replace.

**Where does workflow input live? On the run.** This was the key decision. A run is an immutable record of "what was requested" — if inputs lived (only) on the asset, a failed run would have nowhere to keep its inputs (no version was created), and editing inputs for the next attempt would rewrite history for previous versions. With inputs on the run:

- Retrying a failed run is trivial: copy the inputs to a new run. Nothing is lost on failure.
- Every asset version is fully reproducible: version → `created_by_run_id` → run → inputs.
- The asset stays a thin identity object; the UI can still show "the inputs that made v3" by following the run link.

**Asset–version relationship.** Triggering a run *without* an `asset_id` creates a new asset (plus version 1) on success. Triggering *with* an `asset_id` appends the next version to that asset on success. Version numbers are assigned at completion time (`max(version_number) + 1`), not at trigger time, so a failed run never burns a version number. The API rejects re-runs whose workflow type doesn't match the asset's type — an asset's versions should be comparable outputs, not a grab bag.

**Why a `status` enum on the run rather than deriving it?** Status is the thing the UI polls; it must be cheap to read and is genuinely a property of the execution, not derivable from the data.

## The async story

Today: triggering a run commits it as `queued`, then schedules an `asyncio` task on the API process's event loop (`runner.py`). The task moves it to `running`, executes the workflow, and finishes it as `succeeded` (creating the asset/version and recording cost + latency in one transaction) or `failed` (recording the error). Clients poll `GET /runs/{id}` — status is always read from the database, never from in-process state.

That last property is the deliberate part: **the DB is the only source of truth for run state**, so the executor is swappable without touching the API or UI. The evolution path:

1. **Now** — in-process asyncio tasks. Honest limitations: runs die with the process (a crash strands runs in `running`/`queued`), no horizontal scaling, no backpressure.
2. **Next** — a proper task queue (Celery/RQ with Redis, or Postgres-backed like `pgqueuer`): the API enqueues `run_id` only, workers pick it up, mark `running`, execute, write results. The worker re-reads inputs from the DB, so the queue payload stays trivial. Add a reaper that fails runs stuck in `running` past a timeout (the crash-recovery story the current version lacks).
3. **Later** — since workflows "come from a different system", the run becomes a record of a *remote* execution: dispatch to the workflow service, persist its job ID, and update status via webhook callback or reconciliation polling. Idempotency keys on dispatch prevent double-execution on retries.

Because the trigger endpoint validates inputs synchronously (against the workflow's schema) before enqueueing, the queue only ever sees well-formed work.

## The workflow abstraction

A workflow type is a class fulfilling a small contract (`backend/app/workflows/base.py`):

```python
@register
class MyWorkflow(Workflow):
    type_name = "my_workflow"          # stable identifier stored on runs/assets
    display_name = "Do my thing"       # what the user sees
    input_schema = MyInputs            # a Pydantic model = the user's form

    async def execute(self, inputs: MyInputs) -> WorkflowResult:
        ...                            # raise WorkflowError for a retryable failure
        return WorkflowResult(content={...}, cost_usd=0.01)
```

**Adding a new workflow type next week:** create one module in `backend/app/workflows/`, import it in the package `__init__.py`, done. No API, runner, DB, or UI changes:

- The API lists it automatically, exposing `input_schema` as JSON Schema.
- The React UI renders the form generically from that schema (enums become selects, strings become inputs) — a new workflow gets a working form for free.
- The runner is generic: it validates inputs against the schema, calls `execute`, and interprets `WorkflowError` as a clean, retryable failure vs. anything else as an internal error.

The contract's important lines: inputs are a Pydantic schema (one definition drives validation, storage normalization, and UI form rendering), `content` is a self-describing dict (`{"kind": "text" | "image", ...}`) so the UI can render any version without knowing workflow types, and the workflow reports its own `cost_usd` since only it knows upstream pricing.

The two included types: `marketing_copy` (reliable) and `product_image` (fails ~30% of the time to exercise the retry path).

## Trade-offs made for the time budget

- **In-process execution** — biggest simplification; see the async section for the path out. The worst consequence today: a server restart strands in-flight runs.
- **SQLite + `create_all`, no migrations** — fine for a demo; Postgres + Alembic in reality. Postgres also matters for the queue-worker evolution (row locking, `SKIP LOCKED`).
- **Polling, no push** — per the brief. The UI polls active runs every 1.5s; I'd move to SSE before WebSockets since status updates are one-directional.
- **Generic form renderer is minimal** — handles strings and enums, which covers the current schemas. Numbers, nested objects, and file inputs would need renderer work (or a library like react-jsonschema-form).
- **No pagination** — lists are capped (runs at 50) but not paginated.
- **Asset names are derived from inputs** — a real product would let users name/rename assets.
- **What I'd revisit first** — run-stuck-in-`running` recovery (a reaper), and cancellation, which is a natural next state on the run enum.

## Multi-tenancy

Every row already hangs off an org (`org → project → asset/run`), so the approach is: put `org_id` denormalized onto every tenant-scoped table (not just reachable via joins), derive the caller's org from auth (JWT claim / API key), and enforce scoping in one place — a repository/query layer that *requires* an org context to construct a query, so an unscoped query is unrepresentable rather than a code-review catch. At the database level, add composite indexes leading with `org_id`, and turn on Postgres row-level security keyed to the org as a backstop against application bugs. Per-org rate limits and cost budgets on run triggering matter early here, since AI spend is the resource tenants will contend over. If a tenant outgrows shared tables, the escape hatch is schema-per-tenant or dedicated instances — but RLS on shared tables is the right default until then.

## Observability for AI workflows

Instrument the run lifecycle, not just HTTP: counts and rates of `queued → running → succeeded/failed` transitions per workflow type, plus queue depth and queue-wait time (the leading indicator that capacity is wrong). Per workflow type, track latency percentiles (p50/p95/p99), error rate split by *retryable upstream failure vs. internal bug*, retry rate, and cost — both per-run cost distributions and aggregate spend per org per day, with alerts on anomalies (a prompt change that doubles token usage shows up here first). Trace each run end-to-end (trigger → queue → workflow → upstream AI call) with the run ID as a correlation key so a slow run decomposes into queue wait vs. model latency. For AI-specific health beyond infra: sample outputs for evaluation (structural validity at minimum, model-graded quality checks over time), and watch upstream provider error/latency per model so provider incidents are distinguishable from our own regressions. Dashboard the funnel per workflow type; alert on failure-rate spikes, p95 latency, queue depth, and cost-per-org outliers.

## Walkthrough

**Most proud of:** the workflow contract — one Pydantic schema per workflow drives API validation, run-input storage, and the UI form with zero per-workflow glue; and the decision to put inputs on the run, which made retry-without-losing-inputs fall out for free rather than being a feature.

**Least proud of:** the in-process runner (fine for the brief, but the stuck-run failure mode is real), and the generic form renderer, which is the minimum that works and would be the first thing to feel cramped as workflows grow richer inputs.
