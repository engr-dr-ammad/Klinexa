import { useState } from "react";
import { QuickAgent } from "../components/agents";
import { Badge, Card, ErrorNote, Field, Modal, PageHeader, PatientPicker, Table, fmtDateTime } from "../components/ui";
import { api, LabOrder, LabTest } from "../lib/api";
import { useApi, useAuth } from "../lib/auth";
import { useI18n } from "../lib/i18n";

export default function LabsPage() {
  const { t } = useI18n();
  const [status, setStatus] = useState("");
  const { data, reload } = useApi<LabOrder[]>("/api/labs/orders", { status });
  const [open, setOpen] = useState<LabOrder | null>(null);
  const [creating, setCreating] = useState(false);
  return (
    <>
      <PageHeader title={t("Laboratory")} subtitle="Orders, results with automatic flagging, verification" actions={
        <>
          <select value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">all</option>{["ordered", "collected", "resulted", "verified"].map((s) => <option key={s}>{s}</option>)}
          </select>
          <button className="btn primary" onClick={() => setCreating(true)}>+ {t("New order")}</button>
        </>
      } />
      <Card>
        <Table<LabOrder>
          rows={data}
          onRowClick={setOpen}
          columns={[
            { key: "id", label: "#" },
            { key: "date", label: t("Date"), render: (o) => fmtDateTime(o.created_at) },
            { key: "patient", label: t("Patient"), render: (o) => <strong>{o.patient_name}</strong> },
            { key: "tests", label: "Tests", render: (o) => o.results.map((r) => r.test_name).join(", ") },
            { key: "flags", label: "Flags", render: (o) => o.results.filter((r) => r.flag && r.flag !== "N").map((r) => <Badge key={r.id} value={r.flag} />) },
            { key: "priority", label: "Priority", render: (o) => <Badge value={o.priority} /> },
            { key: "status", label: t("Status"), render: (o) => <Badge value={o.status} /> },
          ]}
        />
      </Card>
      {open && <OrderModal orderId={open.id} onClose={() => { setOpen(null); reload(); }} />}
      {creating && <NewOrder onClose={() => { setCreating(false); reload(); }} />}
    </>
  );
}

function OrderModal({ orderId, onClose }: { orderId: number; onClose: () => void }) {
  const { t } = useI18n();
  const { user } = useAuth();
  const { data: o, setData } = useApi<LabOrder>(`/api/labs/orders/${orderId}`);
  const [values, setValues] = useState<Record<number, string>>({});
  const [error, setError] = useState<string | null>(null);
  if (!o) return null;
  const isLab = ["lab_tech", "admin"].includes(user?.role ?? "");
  const act = async (fn: () => Promise<LabOrder>) => {
    setError(null);
    try {
      setData(await fn());
    } catch (e) {
      setError((e as Error).message);
    }
  };
  const save = () => act(() => api.post<LabOrder>(`/api/labs/orders/${o.id}/results`,
    Object.entries(values).filter(([, v]) => v !== "").map(([k, v]) => ({ test_id: Number(k), value: Number(v) }))));
  return (
    <Modal title={`Lab order #${o.id} · ${o.patient_name}`} onClose={onClose} wide>
      <div className="row gap"><Badge value={o.status} /><Badge value={o.priority} />{o.clinical_notes && <span className="muted">{o.clinical_notes}</span>}</div>
      <table className="compact">
        <thead><tr><th>Test</th><th>Value</th><th>Unit</th><th>Reference</th><th>Flag</th></tr></thead>
        <tbody>
          {o.results.map((r) => (
            <tr key={r.id} className={r.flag === "HH" || r.flag === "LL" ? "row-critical" : ""}>
              <td>{r.test_name}</td>
              <td>
                {isLab && o.status !== "verified"
                  ? <input type="number" step="any" style={{ width: 100 }} defaultValue={r.value ?? ""} onChange={(e) => setValues({ ...values, [r.test_id]: e.target.value })} />
                  : r.value ?? "—"}
              </td>
              <td>{r.unit}</td>
              <td>{r.ref_low ?? ""}–{r.ref_high ?? ""}</td>
              <td>{r.flag ? <Badge value={r.flag} /> : "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <div className="row gap">
        {isLab && o.status === "ordered" && <button className="btn" onClick={() => act(() => api.post(`/api/labs/orders/${o.id}/collect`))}>Mark collected</button>}
        {isLab && o.status !== "verified" && <button className="btn primary" onClick={save}>{t("Save")} {t("Results").toLowerCase()}</button>}
        {o.status === "resulted" && <button className="btn" onClick={() => act(() => api.post(`/api/labs/orders/${o.id}/verify`))}>{t("Verify")}</button>}
      </div>
      <ErrorNote error={error} />
      {o.results.some((r) => r.value !== null && r.value !== undefined) && (
        <QuickAgent name="lab_interpreter" input={{ order_id: o.id }} label="Interpret results" />
      )}
    </Modal>
  );
}

function NewOrder({ onClose }: { onClose: () => void }) {
  const { t } = useI18n();
  const tests = useApi<LabTest[]>("/api/labs/tests");
  const [patient, setPatient] = useState<number | "">("");
  const [chosen, setChosen] = useState<number[]>([]);
  const [priority, setPriority] = useState("routine");
  const [notes, setNotes] = useState("");
  const [error, setError] = useState<string | null>(null);
  const submit = async () => {
    try {
      await api.post("/api/labs/orders", { patient_id: patient, test_ids: chosen, priority, clinical_notes: notes || null });
      onClose();
    } catch (e) {
      setError((e as Error).message);
    }
  };
  return (
    <Modal title={t("New order")} onClose={onClose}>
      <div className="form-grid">
        <Field label={t("Patient")} span><PatientPicker value={patient} onChange={setPatient} /></Field>
        <div className="span chips">
          {tests.data?.map((tst) => (
            <button key={tst.id} type="button" className={`chip ${chosen.includes(tst.id) ? "on" : ""}`} title={tst.name}
              onClick={() => setChosen(chosen.includes(tst.id) ? chosen.filter((x) => x !== tst.id) : [...chosen, tst.id])}>{tst.code}</button>
          ))}
        </div>
        <Field label="Priority"><select value={priority} onChange={(e) => setPriority(e.target.value)}><option>routine</option><option>urgent</option><option>stat</option></select></Field>
        <Field label="Clinical notes"><input value={notes} onChange={(e) => setNotes(e.target.value)} /></Field>
        <div className="span row gap"><button className="btn primary" disabled={!patient || !chosen.length} onClick={submit}>{t("Create")}</button><ErrorNote error={error} /></div>
      </div>
    </Modal>
  );
}
