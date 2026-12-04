import { useState } from "react";
import { AgentForm, AgentResultView } from "../components/agents";
import { Badge, Card, Modal, PageHeader, Table, fmtDateTime } from "../components/ui";
import { AgentMeta, AgentRun } from "../lib/api";
import { useApi } from "../lib/auth";
import { useI18n } from "../lib/i18n";

const CATEGORY: Record<string, string> = {
  assistant: "Assistant", clinical: "Clinical", revenue: "Revenue cycle", operations: "Operations", crm: "Patient engagement",
  population_health: "Population health",
};

export default function AgentsPage() {
  const { t } = useI18n();
  const catalog = useApi<{ provider: string; agents: AgentMeta[] }>("/api/agents");
  const [status, setStatus] = useState("");
  const runs = useApi<AgentRun[]>("/api/agents/runs", { status, limit: 100 });
  const [active, setActive] = useState<AgentMeta | null>(null);
  const [run, setRun] = useState<AgentRun | null>(null);
  const [viewing, setViewing] = useState<AgentRun | null>(null);

  return (
    <>
      <PageHeader title={t("AI Agents")}
        subtitle={`Engine: ${catalog.data?.provider === "offline" ? "built-in clinical rule engine (no data leaves your server)" : catalog.data?.provider ?? ""} · human approval required for every change`} />
      <div className="agent-grid">
        {catalog.data?.agents.map((a) => (
          <button key={a.name} className={`agent-card ${a.allowed ? "" : "disabled"}`} disabled={!a.allowed} onClick={() => { setActive(a); setRun(null); }}>
            <span className="muted small">{CATEGORY[a.category] ?? a.category}</span>
            <strong>✦ {a.title}</strong>
            <span className="small">{a.description}</span>
            {!a.allowed && <Badge value="not permitted for your role" tone="gray" />}
          </button>
        ))}
      </div>
      <Card title={t("Run history")} actions={
        <select value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">all</option>{["pending_review", "approved", "rejected", "completed"].map((s) => <option key={s}>{s}</option>)}
        </select>
      }>
        <Table<AgentRun> rows={runs.data} onRowClick={setViewing} columns={[
          { key: "date", label: t("Date"), render: (r) => fmtDateTime(r.created_at) },
          { key: "agent", label: "Agent", render: (r) => r.agent.replace(/_/g, " ") },
          { key: "summary", label: "Summary", render: (r) => r.summary },
          { key: "provider", label: "Engine" },
          { key: "status", label: t("Status"), render: (r) => <Badge value={r.status} /> },
        ]} />
      </Card>
      {active && (
        <Modal title={active.title} onClose={() => { setActive(null); runs.reload(); }} wide>
          <p className="muted">{active.description}</p>
          <AgentForm agent={active} onResult={setRun} />
          {run && <AgentResultView run={run} onChange={setRun} />}
        </Modal>
      )}
      {viewing && (
        <Modal title={`Run #${viewing.id} · ${viewing.agent}`} onClose={() => { setViewing(null); runs.reload(); }} wide>
          <details><summary>Input</summary><pre className="pre">{JSON.stringify(viewing.input, null, 2)}</pre></details>
          <AgentResultView run={viewing} onChange={setViewing} />
        </Modal>
      )}
    </>
  );
}
