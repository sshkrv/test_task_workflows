import type { Run } from "../types";

interface Props {
  runs: Run[];
  workflowNames: Record<string, string>;
  onRetry: (runId: string) => void;
  onViewAsset: (assetId: string) => void;
}

function describeInputs(inputs: Record<string, unknown>): string {
  return Object.entries(inputs)
    .map(([k, v]) => `${k}: ${v}`)
    .join(" · ");
}

export function RunsPanel({ runs, workflowNames, onRetry, onViewAsset }: Props) {
  if (runs.length === 0) {
    return <p className="muted">No runs yet. Trigger a workflow to get started.</p>;
  }
  return (
    <ul className="runs-list">
      {runs.map((run) => (
        <li key={run.id} className={`run-item status-${run.status}`}>
          <div className="run-main">
            <span className={`status-badge status-${run.status}`}>{run.status}</span>
            <div className="run-info">
              <strong>{workflowNames[run.workflow_type] ?? run.workflow_type}</strong>
              <span className="muted">{describeInputs(run.inputs)}</span>
              {run.error && <span className="run-error">{run.error}</span>}
            </div>
          </div>
          <div className="run-meta">
            {run.latency_ms != null && <span>{(run.latency_ms / 1000).toFixed(1)}s</span>}
            {run.cost_usd != null && <span>${run.cost_usd.toFixed(4)}</span>}
            {run.status === "failed" && (
              <button className="small" onClick={() => onRetry(run.id)}>
                Retry
              </button>
            )}
            {run.status === "succeeded" && run.asset_id && (
              <button className="small secondary" onClick={() => onViewAsset(run.asset_id!)}>
                View asset
              </button>
            )}
          </div>
        </li>
      ))}
    </ul>
  );
}
