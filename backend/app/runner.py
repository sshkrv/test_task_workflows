"""In-process async run executor.

Runs execute as asyncio tasks in the API process, with all state persisted to
the database so clients only ever poll the DB-backed status. This is the
simplest thing that honestly models the lifecycle (queued -> running ->
succeeded/failed); the README covers how to evolve it to a real worker/queue.
"""

import asyncio
import logging
import time

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .db import SessionLocal
from .models import Asset, AssetVersion, RunStatus, WorkflowRun, utcnow
from .workflows import WorkflowError, get_workflow

logger = logging.getLogger(__name__)

# Keep references so tasks aren't garbage-collected mid-flight.
_tasks: set[asyncio.Task] = set()

# The app's event loop, captured at startup. Sync route handlers execute in a
# threadpool, so scheduling must go through run_coroutine_threadsafe.
_loop: asyncio.AbstractEventLoop | None = None


def set_event_loop(loop: asyncio.AbstractEventLoop) -> None:
    global _loop
    _loop = loop


def start_run(run_id: str) -> None:
    """Schedule a run for execution on the app's event loop."""
    if _loop is None:
        raise RuntimeError("Runner not initialized: event loop not set")

    def _schedule() -> None:
        task = _loop.create_task(execute_run(run_id))
        _tasks.add(task)
        task.add_done_callback(_tasks.discard)

    _loop.call_soon_threadsafe(_schedule)


async def execute_run(run_id: str) -> None:
    db = SessionLocal()
    try:
        run = db.get(WorkflowRun, run_id)
        if run is None or run.status != RunStatus.QUEUED:
            return

        run.status = RunStatus.RUNNING
        run.started_at = utcnow()
        db.commit()

        workflow = get_workflow(run.workflow_type)
        inputs = workflow.input_schema(**run.inputs)

        started = time.monotonic()
        try:
            result = await workflow.execute(inputs)
        except WorkflowError as exc:
            _finish_failed(db, run, str(exc), started)
            return
        except Exception:
            logger.exception("Unexpected error in run %s", run_id)
            _finish_failed(db, run, "Internal workflow error", started)
            return

        _finish_succeeded(db, run, result, started)
    finally:
        db.close()


def _latency_ms(started: float) -> int:
    return int((time.monotonic() - started) * 1000)


def _finish_failed(db: Session, run: WorkflowRun, error: str, started: float) -> None:
    run.status = RunStatus.FAILED
    run.error = error
    run.latency_ms = _latency_ms(started)
    run.finished_at = utcnow()
    db.commit()


def _finish_succeeded(db: Session, run: WorkflowRun, result, started: float) -> None:
    if run.asset_id is None:
        # First run for this asset: create it.
        asset = Asset(
            project_id=run.project_id,
            name=_asset_name(run),
            asset_type=run.workflow_type,
        )
        db.add(asset)
        db.flush()
        run.asset_id = asset.id

    next_version = (
        db.execute(
            select(func.coalesce(func.max(AssetVersion.version_number), 0)).where(
                AssetVersion.asset_id == run.asset_id
            )
        ).scalar_one()
        + 1
    )
    db.add(
        AssetVersion(
            asset_id=run.asset_id,
            version_number=next_version,
            content=result.content,
            created_by_run_id=run.id,
        )
    )

    run.status = RunStatus.SUCCEEDED
    run.cost_usd = result.cost_usd
    run.latency_ms = _latency_ms(started)
    run.finished_at = utcnow()
    db.commit()


def _asset_name(run: WorkflowRun) -> str:
    # Derive a readable name from the most descriptive input field.
    for key in ("topic", "subject", "name", "title"):
        if key in run.inputs:
            return str(run.inputs[key])[:80]
    return f"{run.workflow_type} asset"
