import { FormEvent, useState } from "react";
import { QuickAgent } from "../components/agents";
import { Badge, Card, ErrorNote, Field, Modal, PageHeader, PatientPicker, Table, fmtDate, fmtDateTime } from "../components/ui";
import { api } from "../lib/api";
import { useApi } from "../lib/auth";
import { useI18n } from "../lib/i18n";

interface Task { id: number; title: string; description?: string; patient_id?: number; due_date?: string; priority: string; status: string; source: string }
interface Comm { id: number; patient_id?: number; channel: string; subject?: string; body: string; status: string; source: string; created_at: string }
interface Campaign { id: number; name: string; channel: string; message: string; status: string; recipients: number; segment?: Record<string, string> }

export default function CrmPage() {
  const { t } = useI18n();
  const [tab, setTab] = useState<"tasks" | "comms" | "campaigns">("tasks");
  return (
    <>
      <PageHeader title={t("CRM")} subtitle="Patient relationships, follow-ups and campaigns (consent-aware)" />
      <div className="tabs">
        <button className={tab === "tasks" ? "on" : ""} onClick={() => setTab("tasks")}>{t("Tasks")}</button>
        <button className={tab === "comms" ? "on" : ""} onClick={() => setTab("comms")}>{t("Communications")}</button>
        <button className={tab === "campaigns" ? "on" : ""} onClick={() => setTab("campaigns")}>{t("Campaigns")}</button>
      </div>
      {tab === "tasks" && <Tasks />}
      {tab === "comms" && <Comms />}
      {tab === "campaigns" && <Campaigns />}
    </>
  );
}

function Tasks() {
  const { t } = useI18n();
  const [status, setStatus] = useState("open");
  const { data, reload } = useApi<Task[]>("/api/crm/tasks", { status });
  const [title, setTitle] = useState("");
  const [patient, setPatient] = useState<number | "">("");
  const [due, setDue] = useState("");
  const add = async (e: FormEvent) => {
    e.preventDefault();
    await api.post("/api/crm/tasks", { title, patient_id: patient || null, due_date: due || null });
    setTitle("");
    reload();
  };
  const setTask = async (task: Task, s: string) => {
    await api.patch(`/api/crm/tasks/${task.id}`, { status: s });
    reload();
  };
  return (
    <>
      <Card title="✦ Population health" className="ai-card">
        <QuickAgent name="care_gaps" input={{}} label="Find patients with overdue chronic-care monitoring" />
      </Card>
      <Card title={t("Tasks")} actions={<select value={status} onChange={(e) => setStatus(e.target.value)}><option value="">all</option><option>open</option><option>in_progress</option><option>done</option></select>}>
        <form className="row gap wrap" onSubmit={add}>
          <input className="grow" placeholder="New task…" value={title} onChange={(e) => setTitle(e.target.value)} required />
          <div style={{ minWidth: 240 }}><PatientPicker value={patient} onChange={setPatient} /></div>
          <input type="date" value={due} onChange={(e) => setDue(e.target.value)} />
          <button className="btn primary">+</button>
        </form>
        <Table<Task> rows={data} columns={[
          { key: "title", label: "Task", render: (x) => <><strong>{x.title}</strong>{x.description && <pre className="pre small">{x.description}</pre>}</> },
          { key: "due", label: "Due", render: (x) => fmtDate(x.due_date) },
          { key: "priority", label: "Priority", render: (x) => <Badge value={x.priority} /> },
          { key: "source", label: "Source", render: (x) => x.source === "agent" ? <Badge value="✦ AI" tone="blue" /> : x.source },
          { key: "status", label: t("Status"), render: (x) => <Badge value={x.status} /> },
          { key: "a", label: "", render: (x) => x.status !== "done" && <button className="btn tiny" onClick={() => setTask(x, "done")}>✓</button> },
        ]} />
      </Card>
    </>
  );
}

function Comms() {
  const { t } = useI18n();
  const { data, reload } = useApi<Comm[]>("/api/crm/communications");
  const send = async (c: Comm) => {
    await api.post(`/api/crm/communications/${c.id}/send`);
    reload();
  };
  return (
    <Card title={t("Communications")}>
      <Table<Comm> rows={data} columns={[
        { key: "date", label: t("Date"), render: (c) => fmtDateTime(c.created_at) },
        { key: "channel", label: "Channel", render: (c) => <Badge value={c.channel} tone="blue" /> },
        { key: "body", label: "Message", render: (c) => <span className="small">{c.body}</span> },
        { key: "source", label: "Source" },
        { key: "status", label: t("Status"), render: (c) => <Badge value={c.status} /> },
        { key: "a", label: "", render: (c) => c.status !== "sent" && <button className="btn tiny primary" onClick={() => send(c)}>{t("Send")}</button> },
      ]} />
    </Card>
  );
}

function Campaigns() {
  const { t } = useI18n();
  const { data, reload } = useApi<Campaign[]>("/api/crm/campaigns");
  const [creating, setCreating] = useState(false);
  const [c, setC] = useState({ name: "", channel: "sms", message: "Poštovani/a {first_name}, ", condition: "", min_age: "", city: "" });
  const [error, setError] = useState<string | null>(null);
  const create = async (e: FormEvent) => {
    e.preventDefault();
    try {
      const segment = Object.fromEntries(Object.entries({ condition: c.condition, min_age: c.min_age, city: c.city }).filter(([, v]) => v));
      await api.post("/api/crm/campaigns", { name: c.name, channel: c.channel, message: c.message, segment });
      setCreating(false);
      reload();
    } catch (err) {
      setError((err as Error).message);
    }
  };
  const send = async (x: Campaign) => {
    await api.post(`/api/crm/campaigns/${x.id}/send`);
    reload();
  };
  return (
    <Card title={t("Campaigns")} actions={<button className="btn primary" onClick={() => setCreating(true)}>+</button>}>
      <Table<Campaign> rows={data} columns={[
        { key: "name", label: t("Name"), render: (x) => <strong>{x.name}</strong> },
        { key: "segment", label: "Segment", render: (x) => JSON.stringify(x.segment ?? {}) },
        { key: "channel", label: "Channel" },
        { key: "recipients", label: "Recipients" },
        { key: "status", label: t("Status"), render: (x) => <Badge value={x.status} /> },
        { key: "a", label: "", render: (x) => x.status === "draft" && <button className="btn tiny primary" onClick={() => send(x)}>{t("Send")}</button> },
      ]} />
      {creating && (
        <Modal title="New campaign" onClose={() => setCreating(false)}>
          <form className="form-grid" onSubmit={create}>
            <Field label="Name *"><input required value={c.name} onChange={(e) => setC({ ...c, name: e.target.value })} /></Field>
            <Field label="Channel"><select value={c.channel} onChange={(e) => setC({ ...c, channel: e.target.value })}><option>sms</option><option>viber</option><option>email</option></select></Field>
            <Field label="Condition contains"><input value={c.condition} onChange={(e) => setC({ ...c, condition: e.target.value })} placeholder="diabetes" /></Field>
            <Field label="Min age"><input type="number" value={c.min_age} onChange={(e) => setC({ ...c, min_age: e.target.value })} /></Field>
            <Field label={t("City")}><input value={c.city} onChange={(e) => setC({ ...c, city: e.target.value })} /></Field>
            <Field label="Message ({first_name}, {last_name})" span><textarea rows={3} required value={c.message} onChange={(e) => setC({ ...c, message: e.target.value })} /></Field>
            <p className="span muted small">Only patients with marketing consent and contact details for the channel are included.</p>
            <div className="span row gap"><button className="btn primary">{t("Create")}</button><ErrorNote error={error} /></div>
          </form>
        </Modal>
      )}
    </Card>
  );
}
