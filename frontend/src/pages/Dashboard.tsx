import { FormEvent, useState } from "react";
import { useNavigate } from "react-router-dom";
import { AgentResultView } from "../components/agents";
import { Badge, BarChart, Card, PageHeader, Stat, Table, fmtMoney, isoLocal } from "../components/ui";
import { AgentRun, api, Appointment } from "../lib/api";
import { useApi, useAuth } from "../lib/auth";
import { useI18n } from "../lib/i18n";

interface Dash {
  patients_total: number;
  patients_new_30d: number;
  appointments_today: number;
  no_show_rate_30d: number;
  encounters_open: number;
  labs_pending: number;
  labs_critical_unverified: number;
  low_stock_items: number;
  revenue_month: number;
  outstanding_receivables: number;
  open_tasks: number;
  agent_pending_review: number;
  revenue_by_day: { date: string; amount: number }[];
  appointments_next_7d: { date: string; count: number }[];
  top_diagnoses_90d: { code: string; description: string; count: number }[];
}

export default function Dashboard() {
  const { t } = useI18n();
  const { user } = useAuth();
  const nav = useNavigate();
  const { data } = useApi<Dash>("/api/analytics/dashboard");
  const start = new Date();
  start.setHours(0, 0, 0, 0);
  const end = new Date(start.getTime() + 86400000);
  const today = useApi<Appointment[]>("/api/appointments", {
    start: isoLocal(start), end: isoLocal(end),
    doctor_id: user?.role === "doctor" ? user.id : undefined,
  });
  const [q, setQ] = useState("");
  const [run, setRun] = useState<AgentRun | null>(null);
  const [busy, setBusy] = useState(false);

  const ask = async (e: FormEvent) => {
    e.preventDefault();
    if (!q.trim()) return;
    setBusy(true);
    try {
      setRun(await api.post<AgentRun>("/api/agents/copilot", { message: q }));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <PageHeader title={`${t("Dashboard")}`} subtitle={`${new Date().toLocaleDateString("sr-Latn-RS", { weekday: "long", day: "numeric", month: "long", year: "numeric" })}`} />
      <Card className="copilot-card">
        <form onSubmit={ask} className="row gap">
          <span className="ai-mark">✦</span>
          <input className="grow" placeholder={`${t("Ask Klinexa")}: "today's schedule", "check interaction: warfarin, ibuprofen", "triage: chest pain"…`} value={q} onChange={(e) => setQ(e.target.value)} />
          <button className="btn primary" disabled={busy}>{busy ? "…" : t("Run")}</button>
        </form>
        {run && <AgentResultView run={run} onChange={setRun} />}
      </Card>
      {data && (
        <div className="stats">
          <Stat label={t("Patients total")} value={data.patients_total} hint={`+${data.patients_new_30d} / 30d`} />
          <Stat label={t("Appointments today")} value={data.appointments_today} />
          <Stat label={t("No-show rate (30d)")} value={`${(data.no_show_rate_30d * 100).toFixed(1)}%`} tone={data.no_show_rate_30d > 0.1 ? "amber" : undefined} />
          <Stat label={t("Revenue this month")} value={fmtMoney(data.revenue_month)} />
          <Stat label={t("Outstanding")} value={fmtMoney(data.outstanding_receivables)} />
          <Stat label={t("Pending labs")} value={data.labs_pending} />
          <Stat label={t("Critical labs")} value={data.labs_critical_unverified} tone={data.labs_critical_unverified ? "red" : undefined} />
          <Stat label={t("Low stock")} value={data.low_stock_items} tone={data.low_stock_items ? "amber" : undefined} />
          <Stat label={t("Open tasks")} value={data.open_tasks} />
          <Stat label={t("AI pending review")} value={data.agent_pending_review} tone={data.agent_pending_review ? "amber" : undefined} />
        </div>
      )}
      <div className="grid-2">
        <Card title={t("Appointments today")} actions={<button className="btn ghost" onClick={() => nav("/appointments")}>→</button>}>
          <Table<Appointment>
            rows={today.data}
            columns={[
              { key: "time", label: t("Time"), render: (a) => new Date(a.start_time).toLocaleTimeString("sr-Latn-RS", { hour: "2-digit", minute: "2-digit" }) },
              { key: "patient", label: t("Patient"), render: (a) => a.patient_name },
              { key: "doctor", label: t("Doctor"), render: (a) => a.doctor_name },
              { key: "status", label: t("Status"), render: (a) => <Badge value={a.status} /> },
            ]}
            onRowClick={(a) => nav(`/patients/${a.patient_id}`)}
          />
        </Card>
        {data && (
          <Card title={t("Revenue, last 14 days")}>
            <BarChart data={data.revenue_by_day.map((d) => ({ label: d.date.slice(8), value: d.amount }))} format={(n) => `${Math.round(n / 1000)}k`} />
          </Card>
        )}
        {data && (
          <Card title={t("Appointments, next 7 days")}>
            <BarChart data={data.appointments_next_7d.map((d) => ({ label: new Date(d.date).toLocaleDateString("sr-Latn-RS", { weekday: "short" }), value: d.count }))} />
          </Card>
        )}
        {data && (
          <Card title={t("Top diagnoses (90 days)")}>
            <Table
              rows={data.top_diagnoses_90d.map((d, i) => ({ id: i, ...d }))}
              columns={[
                { key: "code", label: "ICD-10" },
                { key: "description", label: "" },
                { key: "count", label: "#" },
              ]}
            />
          </Card>
        )}
      </div>
    </>
  );
}
