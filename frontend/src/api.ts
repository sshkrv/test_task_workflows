import type { Asset, AssetDetail, Project, Run, WorkflowType } from "./types";

const BASE = "http://localhost:8000/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!resp.ok) {
    const body = await resp.text();
    throw new Error(`${resp.status}: ${body}`);
  }
  return resp.json();
}

export const api = {
  projects: () => request<Project[]>("/projects"),
  assets: (projectId: string) => request<Asset[]>(`/projects/${projectId}/assets`),
  asset: (assetId: string) => request<AssetDetail>(`/assets/${assetId}`),
  workflows: () => request<WorkflowType[]>("/workflows"),
  runs: (projectId: string) => request<Run[]>(`/projects/${projectId}/runs`),
  run: (runId: string) => request<Run>(`/runs/${runId}`),
  triggerRun: (
    projectId: string,
    workflowType: string,
    inputs: Record<string, unknown>,
    assetId?: string,
  ) =>
    request<Run>(`/projects/${projectId}/runs`, {
      method: "POST",
      body: JSON.stringify({ workflow_type: workflowType, inputs, asset_id: assetId ?? null }),
    }),
  retryRun: (runId: string) => request<Run>(`/runs/${runId}/retry`, { method: "POST" }),
};
