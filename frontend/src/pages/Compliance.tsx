import { useState } from "react";
import { Badge, Card, ErrorNote, Field, PageHeader, PatientPicker, Table, fmtDateTime } from "../components/ui";
import { api } from "../lib/api";
import { useApi } from "../lib/auth";
import { useI18n } from "../lib/i18n";

interface Audit { id: number; user_id?: number; action: string; entity: string; entity_id?: string; details?: string; ip?: string; timestamp: string }
interface DataRequest { id: number; patient_id: number; request_type: string; status: string; notes?: string; created_at: string }

export default function CompliancePage() {
  const { t } = useI18n();
  const [entity, setEntity] = useState("");
  const audit = useApi<Audit[]>("/api/compliance/audit", { entity, limit: 300 });
  const requests = useApi<DataRequest[]>("/api/compliance/requests");
  const [patient, setPatient] = useState<number | "">("");
  const [type, setType] = useState("access");
  const [error, setError] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const run = async (fn: () => Promise<unknown>, ok: string) => {
    setError(null);
    setMsg(null);
    try {
      await fn();
      setMsg(ok);
      requests.reload();
      audit.reload();
    } catch (e) {
      setError((e as Error).message);
    }
  };
  const exportData = () => run(async () => {
    const data = await api.get(`/api/compliance/patients/${patient}/export`);
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `patient-${patient}-export.json`;
    a.click();
    URL.revokeObjectURL(a.href);
  }, "Export downloaded");

  return (
    <>
      <PageHeader title={t("Compliance")} subtitle="GDPR (EU) · Zakon o zaštiti podataka o ličnosti (RS) · EU AI Act human oversight" />
      <div className="grid-2">
        <Card title={t("Data requests")}>
          <div className="form-grid">
            <Field label={t("Patient")} span><PatientPicker value={patient} onChange={setPatient} /></Field>
            <Field label={t("Type")}>
              <select value={type} onChange={(e) => setType(e.target.value)}>{["access", "portability", "rectification", "erasure"].map((x) => <option key={x}>{x}</option>)}</select>
            </Field>
            <div className="row gap wrap span">
              <button className="btn" disabled={!patient} onClick={() => run(() => api.post("/api/compliance/requests", { patient_id: patient, request_type: type }), "Request logged")}>Log request</button>
              <button className="btn" disabled={!patient} onClick={exportData}>{t("Export")} (Art. 15/20)</button>
              <button className="btn danger" disabled={!patient} onClick={() => run(() => api.post(`/api/compliance/patients/${patient}/anonymize`), "Patient anonymised")}>{t("Anonymize")} (Art. 17)</button>
            </div>
            <p className="span muted small">Erasure anonymises identity fields. Clinical and financial records stay pseudonymised for the legally required retention period.</p>
          </div>
          {msg && <div className="ok">{msg}</div>}
          <ErrorNote error={error} />
          <Table<DataRequest> rows={requests.data} columns={[
            { key: "date", label: t("Date"), render: (r) => fmtDateTime(r.created_at) },
            { key: "patient", label: t("Patient"), render: (r) => `#${r.patient_id}` },
            { key: "type", label: t("Type"), render: (r) => r.request_type },
            { key: "status", label: t("Status"), render: (r) => <Badge value={r.status} /> },
          ]} />
        </Card>
        <Card title={t("Audit log")} actions={
          <select value={entity} onChange={(e) => setEntity(e.target.value)}>
            <option value="">all</option>{["patient", "encounter", "prescription", "invoice", "agent", "user", "lab_order"].map((x) => <option key={x}>{x}</option>)}
          </select>
        }>
          <Table<Audit> rows={audit.data} columns={[
            { key: "ts", label: t("Date"), render: (a) => fmtDateTime(a.timestamp) },
            { key: "user", label: "User", render: (a) => a.user_id ?? "—" },
            { key: "action", label: "Action", render: (a) => <Badge value={a.action} tone={a.action.startsWith("login_failed") ? "red" : "gray"} /> },
            { key: "entity", label: "Entity", render: (a) => `${a.entity}${a.entity_id ? " #" + a.entity_id : ""}` },
            { key: "details", label: "Details", render: (a) => <span className="small">{a.details ?? ""}</span> },
          ]} />
        </Card>
      </div>
    </>
  );
}
