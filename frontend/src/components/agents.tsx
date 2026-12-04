import { ReactNode, useState } from "react";
import { AgentMeta, AgentRun, api } from "../lib/api";
import { useI18n } from "../lib/i18n";
import { Badge, DoctorSelect, ErrorNote, Field, PatientPicker } from "./ui";

const SEVERITY_KEYS = ["severity", "flag", "band", "status"];

function humanize(key: string) {
  return key.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

function renderValue(value: unknown, depth = 0): ReactNode {
  if (value === null || value === undefined || value === "") return <span className="muted">—</span>;
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (typeof value === "number" || typeof value === "string") {
    const s = String(value);
    return s.includes("\n") ? <pre className="pre">{s}</pre> : s;
  }
  if (Array.isArray(value)) {
    if (!value.length) return <span className="muted">none</span>;
    if (value.every((v) => typeof v !== "object" || v === null)) {
      return <ul className="plain">{value.map((v, i) => <li key={i}>{String(v)}</li>)}</ul>;
    }
    const cols = Array.from(new Set(value.flatMap((v) => Object.keys(v as object)))).filter((c) => c !== "data");
    return (
      <div className="table-wrap">
        <table className="compact">
          <thead><tr>{cols.map((c) => <th key={c}>{humanize(c)}</th>)}</tr></thead>
          <tbody>
            {value.map((row, i) => (
              <tr key={i}>
                {cols.map((c) => {
                  const cell = (row as Record<string, unknown>)[c];
                  return <td key={c}>{SEVERITY_KEYS.includes(c) && typeof cell === "string" ? <Badge value={cell} /> : renderValue(cell, depth + 1)}</td>;
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  }
  if (typeof value === "object") {
    if (depth > 2) return <code className="small">{JSON.stringify(value)}</code>;
    return (
      <dl className="kv">
        {Object.entries(value as Record<string, unknown>).map(([k, v]) => (
          <div key={k}>
            <dt>{humanize(k)}</dt>
            <dd>{renderValue(v, depth + 1)}</dd>
          </div>
        ))}
      </dl>
    );
  }
  return String(value);
}

export function AgentResultView({ run, onChange }: { run: AgentRun; onChange?: (r: AgentRun) => void }) {
  const { t } = useI18n();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const { proposed_actions = [], executed_actions, ...rest } = run.output ?? {};
  const [selected, setSelected] = useState<number[]>(proposed_actions.map((_, i) => i));

  const review = async (approve: boolean) => {
    setBusy(true);
    setError(null);
    try {
      const r = await api.post<AgentRun>(`/api/agents/runs/${run.id}/${approve ? "approve" : "reject"}`, approve ? { selected } : undefined);
      onChange?.(r);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const level = typeof rest.level === "number" ? rest.level : null;
  return (
    <div className="agent-result">
      <div className="row gap wrap">
        <Badge value={run.status} />
        <span className="muted small">{run.provider === "offline" ? "Rule engine (offline)" : run.provider} · {run.duration_ms} ms · run #{run.id}</span>
      </div>
      <p className="summary">{run.summary}</p>
      {level !== null && <div className={`triage triage-${level}`}>Level {level} · {String(rest.label)} · {String(rest.target_time)}</div>}
      {typeof rest.answer === "string" && <div className="answer">{rest.answer}</div>}
      <details open={typeof rest.answer !== "string"}>
        <summary>Details</summary>
        {renderValue(Object.fromEntries(Object.entries(rest).filter(([k]) => k !== "answer")))}
      </details>
      {proposed_actions.length > 0 && (
        <div className="actions-box">
          <h4>{t("Proposed actions")}</h4>
          <ul className="plain">
            {proposed_actions.map((a, i) => (
              <li key={i}>
                <label className="row gap">
                  <input type="checkbox" disabled={run.status !== "pending_review"} checked={selected.includes(i)}
                    onChange={(e) => setSelected(e.target.checked ? [...selected, i] : selected.filter((x) => x !== i))} />
                  {a.label}
                </label>
              </li>
            ))}
          </ul>
          {run.status === "pending_review" ? (
            <div className="row gap">
              <button className="btn primary" disabled={busy || !selected.length} onClick={() => review(true)}>{t("Approve")} ({selected.length})</button>
              <button className="btn" disabled={busy} onClick={() => review(false)}>{t("Reject")}</button>
              <span className="muted small">Nothing is written to records until a human approves.</span>
            </div>
          ) : executed_actions ? (
            <p className="muted small">Executed: {JSON.stringify(executed_actions)}</p>
          ) : null}
          <ErrorNote error={error} />
        </div>
      )}
    </div>
  );
}

export function AgentForm({ agent, initial, onResult }: { agent: AgentMeta; initial?: Record<string, unknown>; onResult: (r: AgentRun) => void }) {
  const { t } = useI18n();
  const [values, setValues] = useState<Record<string, unknown>>(initial ?? {});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const set = (k: string, v: unknown) => setValues((s) => ({ ...s, [k]: v }));

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const input = Object.fromEntries(Object.entries(values).filter(([, v]) => v !== "" && v !== undefined));
      onResult(await api.post<AgentRun>(`/api/agents/${agent.name}/run`, { input }));
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <form onSubmit={submit} className="form-grid">
      {agent.inputs.map((inp) => {
        const v = values[inp.name] as string | number | undefined;
        let control: ReactNode;
        switch (inp.type) {
          case "textarea":
            control = <textarea rows={5} required={inp.required} value={(v as string) ?? ""} onChange={(e) => set(inp.name, e.target.value)} />;
            break;
          case "number":
          case "encounter":
            control = <input type="number" step="any" required={inp.required} value={v ?? ""} onChange={(e) => set(inp.name, e.target.value === "" ? "" : Number(e.target.value))} />;
            break;
          case "date":
            control = <input type="date" required={inp.required} value={(v as string) ?? ""} onChange={(e) => set(inp.name, e.target.value)} />;
            break;
          case "select":
            control = (
              <select required={inp.required} value={(v as string) ?? ""} onChange={(e) => set(inp.name, e.target.value)}>
                <option value="">—</option>
                {(inp.options ?? []).filter(Boolean).map((o) => <option key={o} value={o}>{o.replace(/_/g, " ")}</option>)}
              </select>
            );
            break;
          case "patient":
            control = <PatientPicker value={(v as number) ?? ""} onChange={(id) => set(inp.name, id)} />;
            break;
          case "doctor":
            control = <DoctorSelect value={(v as number) ?? ""} onChange={(id) => set(inp.name, id)} />;
            break;
          default:
            control = <input required={inp.required} value={(v as string) ?? ""} onChange={(e) => set(inp.name, e.target.value)} />;
        }
        return <Field key={inp.name} label={inp.label + (inp.required ? " *" : "")} span={inp.type === "textarea"}>{control}</Field>;
      })}
      <div className="span row gap">
        <button className="btn primary" disabled={busy}>{busy ? "…" : `✦ ${t("Run")}`}</button>
        <ErrorNote error={error} />
      </div>
    </form>
  );
}

export function QuickAgent({ name, input, label }: { name: string; input: Record<string, unknown>; label: string }) {
  const [run, setRun] = useState<AgentRun | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const go = async () => {
    setBusy(true);
    setError(null);
    try {
      setRun(await api.post<AgentRun>(`/api/agents/${name}/run`, { input }));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="quick-agent">
      <button className="btn ai" onClick={go} disabled={busy}>{busy ? "…" : `✦ ${label}`}</button>
      <ErrorNote error={error} />
      {run && <AgentResultView run={run} onChange={setRun} />}
    </div>
  );
}
