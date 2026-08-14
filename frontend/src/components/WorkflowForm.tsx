import { useEffect, useMemo, useState } from "react";
import type { WorkflowType } from "../types";

interface Props {
  workflows: WorkflowType[];
  /** Lock the form to one workflow type (used when re-running on an asset). */
  fixedType?: string;
  initialInputs?: Record<string, unknown>;
  submitLabel: string;
  onSubmit: (workflowType: string, inputs: Record<string, unknown>) => Promise<void>;
}

function defaultsFor(workflow: WorkflowType | undefined): Record<string, string> {
  if (!workflow) return {};
  const values: Record<string, string> = {};
  for (const [name, prop] of Object.entries(workflow.input_schema.properties)) {
    values[name] = prop.default != null ? String(prop.default) : "";
  }
  return values;
}

export function WorkflowForm({ workflows, fixedType, initialInputs, submitLabel, onSubmit }: Props) {
  const [typeName, setTypeName] = useState(fixedType ?? workflows[0]?.type_name ?? "");
  const workflow = useMemo(
    () => workflows.find((w) => w.type_name === typeName),
    [workflows, typeName],
  );
  const [values, setValues] = useState<Record<string, string>>({});
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const base = defaultsFor(workflow);
    if (initialInputs) {
      for (const [k, v] of Object.entries(initialInputs)) {
        if (k in base) base[k] = String(v);
      }
    }
    setValues(base);
  }, [workflow, initialInputs]);

  if (!workflow) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await onSubmit(workflow.type_name, values);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Request failed");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <form className="workflow-form" onSubmit={handleSubmit}>
      {!fixedType && (
        <label>
          <span>Action</span>
          <select value={typeName} onChange={(e) => setTypeName(e.target.value)}>
            {workflows.map((w) => (
              <option key={w.type_name} value={w.type_name}>
                {w.display_name}
              </option>
            ))}
          </select>
        </label>
      )}
      {Object.entries(workflow.input_schema.properties).map(([name, prop]) => (
        <label key={name}>
          <span>{prop.title ?? name}</span>
          {prop.enum ? (
            <select
              value={values[name] ?? ""}
              onChange={(e) => setValues((v) => ({ ...v, [name]: e.target.value }))}
            >
              {prop.enum.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </select>
          ) : (
            <input
              type="text"
              value={values[name] ?? ""}
              placeholder={prop.description}
              required={workflow.input_schema.required?.includes(name)}
              onChange={(e) => setValues((v) => ({ ...v, [name]: e.target.value }))}
            />
          )}
        </label>
      ))}
      {error && <p className="form-error">{error}</p>}
      <button type="submit" disabled={submitting}>
        {submitting ? "Starting…" : submitLabel}
      </button>
    </form>
  );
}
