import { useEffect, useState } from "react";
import { api } from "../api";
import type { AssetDetail as AssetDetailType, WorkflowType } from "../types";
import { VersionContent } from "./VersionContent";
import { WorkflowForm } from "./WorkflowForm";

interface Props {
  assetId: string;
  workflows: WorkflowType[];
  /** Bumped by the parent whenever a run finishes, to refresh versions. */
  refreshKey: number;
  onClose: () => void;
  onRerun: (workflowType: string, inputs: Record<string, unknown>, assetId: string) => Promise<void>;
}

export function AssetDetail({ assetId, workflows, refreshKey, onClose, onRerun }: Props) {
  const [asset, setAsset] = useState<AssetDetailType | null>(null);
  const [lastInputs, setLastInputs] = useState<Record<string, unknown> | undefined>();
  const [showRerun, setShowRerun] = useState(false);

  useEffect(() => {
    api.asset(assetId).then(async (detail) => {
      setAsset(detail);
      if (detail.latest_version) {
        // Prefill the re-run form with the inputs that produced the latest version.
        const run = await api.run(detail.latest_version.created_by_run_id);
        setLastInputs(run.inputs);
      }
    });
  }, [assetId, refreshKey]);

  if (!asset) return null;

  return (
    <div className="asset-detail">
      <div className="asset-detail-header">
        <div>
          <h2>{asset.name}</h2>
          <span className="muted">
            {asset.asset_type} · {asset.versions.length} version{asset.versions.length === 1 ? "" : "s"}
          </span>
        </div>
        <button className="secondary" onClick={onClose}>
          Back
        </button>
      </div>

      <div className="rerun-section">
        {showRerun ? (
          <WorkflowForm
            workflows={workflows}
            fixedType={asset.asset_type}
            initialInputs={lastInputs}
            submitLabel="Generate new version"
            onSubmit={async (type, inputs) => {
              await onRerun(type, inputs, asset.id);
              setShowRerun(false);
            }}
          />
        ) : (
          <button onClick={() => setShowRerun(true)}>Re-run with tweaked inputs</button>
        )}
      </div>

      {[...asset.versions].reverse().map((version) => (
        <section key={version.id} className="version-card">
          <header>
            <strong>v{version.version_number}</strong>
            <span className="muted">{new Date(version.created_at).toLocaleString()}</span>
          </header>
          <VersionContent content={version.content} />
        </section>
      ))}
    </div>
  );
}
