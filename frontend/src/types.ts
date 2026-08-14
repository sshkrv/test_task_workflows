export interface Project {
  id: string;
  org_id: string;
  name: string;
  created_at: string;
}

export interface AssetVersion {
  id: string;
  asset_id: string;
  version_number: number;
  content: Record<string, unknown>;
  created_by_run_id: string;
  created_at: string;
}

export interface Asset {
  id: string;
  project_id: string;
  name: string;
  asset_type: string;
  created_at: string;
  latest_version: AssetVersion | null;
}

export interface AssetDetail extends Asset {
  versions: AssetVersion[];
}

export interface JsonSchemaProperty {
  type?: string;
  enum?: string[];
  default?: unknown;
  description?: string;
  title?: string;
}

export interface WorkflowType {
  type_name: string;
  display_name: string;
  input_schema: {
    properties: Record<string, JsonSchemaProperty>;
    required?: string[];
  };
}

export type RunStatus = "queued" | "running" | "succeeded" | "failed";

export interface Run {
  id: string;
  project_id: string;
  workflow_type: string;
  inputs: Record<string, unknown>;
  status: RunStatus;
  asset_id: string | null;
  retry_of_run_id: string | null;
  error: string | null;
  cost_usd: number | null;
  latency_ms: number | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
}
