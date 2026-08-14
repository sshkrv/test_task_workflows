from fastapi import APIRouter, Depends, HTTPException
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import runner
from .db import get_db
from .models import Asset, AssetVersion, Project, RunStatus, WorkflowRun
from .schemas import (
    AssetDetailOut,
    AssetOut,
    AssetVersionOut,
    ProjectOut,
    RunOut,
    TriggerRunIn,
    WorkflowTypeOut,
)
from .workflows import get_workflow, list_workflows

router = APIRouter(prefix="/api")


@router.get("/projects", response_model=list[ProjectOut])
def get_projects(db: Session = Depends(get_db)):
    return db.execute(select(Project).order_by(Project.created_at)).scalars().all()


@router.get("/projects/{project_id}/assets", response_model=list[AssetOut])
def get_project_assets(project_id: str, db: Session = Depends(get_db)):
    _require(db.get(Project, project_id), "Project")
    assets = (
        db.execute(
            select(Asset).where(Asset.project_id == project_id).order_by(Asset.created_at.desc())
        )
        .scalars()
        .all()
    )
    out = []
    for asset in assets:
        item = AssetOut.model_validate(asset)
        if asset.versions:
            item.latest_version = AssetVersionOut.model_validate(asset.versions[-1])
        out.append(item)
    return out


@router.get("/assets/{asset_id}", response_model=AssetDetailOut)
def get_asset(asset_id: str, db: Session = Depends(get_db)):
    asset = _require(db.get(Asset, asset_id), "Asset")
    detail = AssetDetailOut.model_validate(asset)
    detail.versions = [AssetVersionOut.model_validate(v) for v in asset.versions]
    if detail.versions:
        detail.latest_version = detail.versions[-1]
    return detail


@router.get("/workflows", response_model=list[WorkflowTypeOut])
def get_workflow_types():
    return [
        WorkflowTypeOut(
            type_name=w.type_name,
            display_name=w.display_name,
            input_schema=w.input_schema.model_json_schema(),
        )
        for w in list_workflows()
    ]


@router.post("/projects/{project_id}/runs", response_model=RunOut, status_code=202)
def trigger_run(project_id: str, body: TriggerRunIn, db: Session = Depends(get_db)):
    _require(db.get(Project, project_id), "Project")

    try:
        workflow = get_workflow(body.workflow_type)
    except KeyError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    # Validate inputs up front so bad requests fail synchronously, and store
    # the normalized form (defaults applied) on the run.
    try:
        inputs = workflow.input_schema(**body.inputs)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors())

    if body.asset_id is not None:
        asset = _require(db.get(Asset, body.asset_id), "Asset")
        if asset.project_id != project_id:
            raise HTTPException(status_code=422, detail="Asset belongs to a different project")
        if asset.asset_type != body.workflow_type:
            raise HTTPException(
                status_code=422,
                detail=f"Asset was created by '{asset.asset_type}', not '{body.workflow_type}'",
            )

    run = WorkflowRun(
        project_id=project_id,
        workflow_type=body.workflow_type,
        inputs=inputs.model_dump(),
        asset_id=body.asset_id,
    )
    db.add(run)
    db.commit()

    runner.start_run(run.id)
    return run


@router.get("/runs/{run_id}", response_model=RunOut)
def get_run(run_id: str, db: Session = Depends(get_db)):
    return _require(db.get(WorkflowRun, run_id), "Run")


@router.get("/projects/{project_id}/runs", response_model=list[RunOut])
def get_project_runs(project_id: str, db: Session = Depends(get_db)):
    _require(db.get(Project, project_id), "Project")
    return (
        db.execute(
            select(WorkflowRun)
            .where(WorkflowRun.project_id == project_id)
            .order_by(WorkflowRun.created_at.desc())
            .limit(50)
        )
        .scalars()
        .all()
    )


@router.post("/runs/{run_id}/retry", response_model=RunOut, status_code=202)
def retry_run(run_id: str, db: Session = Depends(get_db)):
    original = _require(db.get(WorkflowRun, run_id), "Run")
    if original.status != RunStatus.FAILED:
        raise HTTPException(status_code=409, detail="Only failed runs can be retried")

    # The retry reuses the stored inputs verbatim — nothing is lost on failure.
    retry = WorkflowRun(
        project_id=original.project_id,
        workflow_type=original.workflow_type,
        inputs=original.inputs,
        asset_id=original.asset_id,
        retry_of_run_id=original.id,
    )
    db.add(retry)
    db.commit()

    runner.start_run(retry.id)
    return retry


def _require(obj, name: str):
    if obj is None:
        raise HTTPException(status_code=404, detail=f"{name} not found")
    return obj
