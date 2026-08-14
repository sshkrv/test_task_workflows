from datetime import datetime

from pydantic import BaseModel, ConfigDict

from .models import RunStatus


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    org_id: str
    name: str
    created_at: datetime


class AssetVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    asset_id: str
    version_number: int
    content: dict
    created_by_run_id: str
    created_at: datetime


class AssetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    name: str
    asset_type: str
    created_at: datetime
    latest_version: AssetVersionOut | None = None


class AssetDetailOut(AssetOut):
    versions: list[AssetVersionOut] = []


class WorkflowTypeOut(BaseModel):
    type_name: str
    display_name: str
    input_schema: dict  # JSON Schema, used by the UI to render the form


class RunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    workflow_type: str
    inputs: dict
    status: RunStatus
    asset_id: str | None
    retry_of_run_id: str | None
    error: str | None
    cost_usd: float | None
    latency_ms: int | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class TriggerRunIn(BaseModel):
    workflow_type: str
    inputs: dict
    # When set, a successful run adds a new version to this asset
    # instead of creating a new one.
    asset_id: str | None = None
