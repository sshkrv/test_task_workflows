import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "./api";
import type { Asset, Project, Run, WorkflowType } from "./types";
import { AssetDetail } from "./components/AssetDetail";
import { RunsPanel } from "./components/RunsPanel";
import { WorkflowForm } from "./components/WorkflowForm";
import "./App.css";

const POLL_MS = 1500;

export default function App() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [workflows, setWorkflows] = useState<WorkflowType[]>([]);
  const [projectId, setProjectId] = useState<string | null>(null);
  const [assets, setAssets] = useState<Asset[]>([]);
  const [runs, setRuns] = useState<Run[]>([]);
  const [selectedAssetId, setSelectedAssetId] = useState<string | null>(null);
  const [showTrigger, setShowTrigger] = useState(false);
  const [refreshKey, setRefreshKey] = useState(0);
  const finishedRunIds = useRef(new Set<string>());

  useEffect(() => {
    api.projects().then((p) => {
      setProjects(p);
      if (p.length > 0) setProjectId(p[0].id);
    });
    api.workflows().then(setWorkflows);
  }, []);

  const refreshAssets = useCallback(() => {
    if (projectId) api.assets(projectId).then(setAssets);
  }, [projectId]);

  const refreshRuns = useCallback(async () => {
    if (!projectId) return;
    const latest = await api.runs(projectId);
    setRuns(latest);
    // When a run newly finishes successfully, its asset/version just changed.
    let assetsChanged = false;
    for (const run of latest) {
      if (run.status === "succeeded" && !finishedRunIds.current.has(run.id)) {
        finishedRunIds.current.add(run.id);
        assetsChanged = true;
      }
    }
    if (assetsChanged) {
      refreshAssets();
      setRefreshKey((k) => k + 1);
    }
  }, [projectId, refreshAssets]);

  useEffect(() => {
    setAssets([]);
    setRuns([]);
    setSelectedAssetId(null);
    finishedRunIds.current = new Set();
    refreshAssets();
    refreshRuns();
  }, [projectId, refreshAssets, refreshRuns]);

  const hasActiveRuns = runs.some((r) => r.status === "queued" || r.status === "running");
  useEffect(() => {
    if (!hasActiveRuns) return;
    const timer = setInterval(refreshRuns, POLL_MS);
    return () => clearInterval(timer);
  }, [hasActiveRuns, refreshRuns]);

  const workflowNames = useMemo(
    () => Object.fromEntries(workflows.map((w) => [w.type_name, w.display_name])),
    [workflows],
  );

  const trigger = async (workflowType: string, inputs: Record<string, unknown>, assetId?: string) => {
    if (!projectId) return;
    await api.triggerRun(projectId, workflowType, inputs, assetId);
    setShowTrigger(false);
    refreshRuns();
  };

  const retry = async (runId: string) => {
    await api.retryRun(runId);
    refreshRuns();
  };

  return (
    <div className="layout">
      <aside className="sidebar">
        <h1>Asset Studio</h1>
        <nav>
          {projects.map((p) => (
            <button
              key={p.id}
              className={p.id === projectId ? "project active" : "project"}
              onClick={() => setProjectId(p.id)}
            >
              {p.name}
            </button>
          ))}
        </nav>
        <footer className="muted">Signed in as demo@acme.inc</footer>
      </aside>

      <main>
        {selectedAssetId ? (
          <AssetDetail
            assetId={selectedAssetId}
            workflows={workflows}
            refreshKey={refreshKey}
            onClose={() => setSelectedAssetId(null)}
            onRerun={(type, inputs, assetId) => trigger(type, inputs, assetId)}
          />
        ) : (
          <>
            <section>
              <div className="section-header">
                <h2>Assets</h2>
                <button onClick={() => setShowTrigger((s) => !s)}>
                  {showTrigger ? "Cancel" : "Generate asset"}
                </button>
              </div>
              {showTrigger && (
                <div className="trigger-panel">
                  <WorkflowForm
                    workflows={workflows}
                    submitLabel="Run workflow"
                    onSubmit={(type, inputs) => trigger(type, inputs)}
                  />
                </div>
              )}
              {assets.length === 0 ? (
                <p className="muted">No assets yet.</p>
              ) : (
                <div className="asset-grid">
                  {assets.map((asset) => (
                    <button key={asset.id} className="asset-card" onClick={() => setSelectedAssetId(asset.id)}>
                      {asset.latest_version?.content.kind === "image" ? (
                        <img src={String(asset.latest_version.content.url)} alt={asset.name} />
                      ) : (
                        <p className="asset-preview">
                          {String(asset.latest_version?.content.headline ?? "")}
                        </p>
                      )}
                      <div className="asset-card-footer">
                        <strong>{asset.name}</strong>
                        <span className="muted">
                          {workflowNames[asset.asset_type] ?? asset.asset_type}
                          {asset.latest_version && ` · v${asset.latest_version.version_number}`}
                        </span>
                      </div>
                    </button>
                  ))}
                </div>
              )}
            </section>

            <section>
              <h2>Runs</h2>
              <RunsPanel
                runs={runs}
                workflowNames={workflowNames}
                onRetry={retry}
                onViewAsset={setSelectedAssetId}
              />
            </section>
          </>
        )}
      </main>
    </div>
  );
}
