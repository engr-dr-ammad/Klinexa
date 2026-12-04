import { FormEvent, useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { AgentResultView, QuickAgent } from "../components/agents";
import { Badge, Card, ErrorNote, Field, PageHeader, fmtDateTime } from "../components/ui";
import { AgentRun, api, Encounter, LabTest, Medication } from "../lib/api";
import { useApi, useAuth } from "../lib/auth";
import { useI18n } from "../lib/i18n";

const SOAP: [keyof Encounter, string][] = [
  ["chief_complaint", "Chief complaint"],
  ["subjective", "S · Subjective"],
  ["objective", "O · Objective"],
  ["assessment", "A · Assessment"],
  ["plan", "P · Plan"],
];
const VITALS: [string, string][] = [
  ["bp_systolic", "BP sys"], ["bp_diastolic", "BP dia"], ["heart_rate", "HR"], ["temperature", "Temp °C"],
  ["spo2", "SpO₂ %"], ["respiratory_rate", "RR"], ["weight_kg", "Weight kg"],
];

export default function EncounterPage() {
  const { id } = useParams();
  const nav = useNavigate();
  const { t } = useI18n();
  const { user } = useAuth();
  const { data: enc, reload, setData } = useApi<Encounter>(`/api/encounters/${id}`);
  const [form, setForm] = useState<Partial<Encounter>>({});
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [transcript, setTranscript] = useState("");
  const [scribeRun, setScribeRun] = useState<AgentRun | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (enc) setForm(enc);
  }, [enc]);
  if (!enc) return <div className="muted">Loading…</div>;
  const locked = enc.status === "signed";

  const save = async () => {
    setError(null);
    try {
      const body = Object.fromEntries(SOAP.map(([k]) => [k, form[k] ?? null]));
      setData(await api.patch<Encounter>(`/api/encounters/${enc.id}`, { ...body, vitals: form.vitals ?? null }));
      setSaved(true);
      setTimeout(() => setSaved(false), 1500);
    } catch (e) {
      setError((e as Error).message);
    }
  };
  const sign = async () => {
    await save();
    try {
      setData(await api.post<Encounter>(`/api/encounters/${enc.id}/sign`));
    } catch (e) {
      setError((e as Error).message);
    }
  };
  const runScribe = async () => {
    setBusy(true);
    try {
      setScribeRun(await api.post<AgentRun>("/api/agents/clinical_scribe/run", { input: { transcript, encounter_id: enc.id } }));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <PageHeader
        title={`${enc.patient_name} · ${enc.chief_complaint ?? "Encounter"}`}
        subtitle={`#${enc.id} · ${fmtDateTime(enc.date)} · ${enc.doctor_name}`}
        actions={
          <>
            <Badge value={enc.status} />
            <button className="btn" onClick={() => nav(`/patients/${enc.patient_id}`)}>{t("Patient")}</button>
            {!locked && <button className="btn" onClick={save}>{saved ? "✓" : t("Save")}</button>}
            {!locked && user?.role !== "nurse" && <button className="btn primary" onClick={sign}>{t("Sign")}</button>}
          </>
        }
      />
      <ErrorNote error={error} />
      <div className="grid-main">
        <div>
          {!locked && (
            <Card title="✦ Ambient AI scribe" className="ai-card">
              <textarea rows={4} placeholder="Paste or dictate the consultation (English or Serbian). The scribe drafts the SOAP note, vitals and ICD-10 codes for your approval."
                value={transcript} onChange={(e) => setTranscript(e.target.value)} />
              <div className="row gap"><button className="btn ai" disabled={!transcript.trim() || busy} onClick={runScribe}>{busy ? "…" : "✦ Draft note"}</button></div>
              {scribeRun && <AgentResultView run={scribeRun} onChange={(r) => { setScribeRun(r); if (r.status === "approved") reload(); }} />}
            </Card>
          )}
          <Card title="SOAP">
            <div className="form-grid">
              {SOAP.map(([k, label]) => (
                <Field key={k} label={label} span>
                  <textarea rows={k === "chief_complaint" ? 1 : 3} disabled={locked} value={(form[k] as string) ?? ""}
                    onChange={(e) => setForm((f) => ({ ...f, [k]: e.target.value }))} />
                </Field>
              ))}
            </div>
          </Card>
          <Card title={t("Vitals")}>
            <div className="vitals">
              {VITALS.map(([k, label]) => (
                <Field key={k} label={label}>
                  <input type="number" step="any" disabled={locked} value={form.vitals?.[k] ?? ""}
                    onChange={(e) => setForm((f) => ({ ...f, vitals: { ...(f.vitals ?? {}), [k]: e.target.value === "" ? undefined! : Number(e.target.value) } }))} />
                </Field>
              ))}
            </div>
          </Card>
        </div>
        <div>
          <Diagnoses enc={enc} locked={locked} onChange={setData} />
          <Prescriptions enc={enc} locked={locked} canPrescribe={["doctor", "admin"].includes(user?.role ?? "")} onChange={reload} />
          <LabOrderBox enc={enc} />
          <Card title="✦ Billing">
            <QuickAgent name="billing" input={{ encounter_id: enc.id }} label="Prepare invoice" />
          </Card>
        </div>
      </div>
    </>
  );
}

function Diagnoses({ enc, locked, onChange }: { enc: Encounter; locked: boolean; onChange: (e: Encounter) => void }) {
  const { t } = useI18n();
  const [code, setCode] = useState("");
  const [desc, setDesc] = useState("");
  const [error, setError] = useState<string | null>(null);
  const add = async (e?: FormEvent, c = code, d = desc) => {
    e?.preventDefault();
    try {
      onChange(await api.post<Encounter>(`/api/encounters/${enc.id}/diagnoses`, { icd10_code: c, description: d, is_primary: !enc.diagnoses.length }));
      setCode("");
      setDesc("");
    } catch (err) {
      setError((err as Error).message);
    }
  };
  const remove = async (dxId: number) => onChange(await api.del<Encounter>(`/api/encounters/${enc.id}/diagnoses/${dxId}`));
  return (
    <Card title={`${t("Diagnoses")} (ICD-10)`}>
      <ul className="plain">
        {enc.diagnoses.map((d) => (
          <li key={d.id} className="row gap">
            <code>{d.icd10_code}</code> {d.description} {d.is_primary && <Badge value="primary" tone="blue" />}
            {!locked && <button className="btn tiny ghost" onClick={() => remove(d.id)}>✕</button>}
          </li>
        ))}
      </ul>
      {!locked && (
        <>
          <form className="row gap" onSubmit={add}>
            <input style={{ width: 90 }} placeholder="Code" value={code} onChange={(e) => setCode(e.target.value)} required />
            <input className="grow" placeholder="Description" value={desc} onChange={(e) => setDesc(e.target.value)} required />
            <button className="btn">+</button>
          </form>
          <QuickAgent name="medical_coding" input={{ encounter_id: enc.id }} label="Suggest ICD-10 codes" />
        </>
      )}
      <ErrorNote error={error} />
    </Card>
  );
}

function Prescriptions({ enc, locked, canPrescribe, onChange }: { enc: Encounter; locked: boolean; canPrescribe: boolean; onChange: () => void }) {
  const { t } = useI18n();
  const meds = useApi<Medication[]>("/api/pharmacy/medications");
  const [rx, setRx] = useState({ drug_name: "", medication_id: "" as number | "", dosage: "", frequency: "", duration_days: "" as number | "", quantity: 1, instructions: "" });
  const [check, setCheck] = useState<AgentRun | null>(null);
  const [error, setError] = useState<string | null>(null);
  const runCheck = async () => {
    const all = [rx.drug_name, ...enc.prescriptions.map((p) => p.drug_name)].filter(Boolean).join(", ");
    setCheck(await api.post<AgentRun>("/api/agents/clinical_decision_support/run", { input: { patient_id: enc.patient_id, medications: all } }));
  };
  const add = async (e: FormEvent) => {
    e.preventDefault();
    try {
      await api.post(`/api/encounters/${enc.id}/prescriptions`, {
        ...rx, medication_id: rx.medication_id || null, duration_days: rx.duration_days || null,
      });
      setRx({ drug_name: "", medication_id: "", dosage: "", frequency: "", duration_days: "", quantity: 1, instructions: "" });
      setCheck(null);
      onChange();
    } catch (err) {
      setError((err as Error).message);
    }
  };
  const alerts = (check?.output.alerts as { severity: string }[] | undefined) ?? [];
  const blocking = alerts.some((a) => a.severity === "contraindicated");
  return (
    <Card title={t("Prescriptions")}>
      <ul className="plain">
        {enc.prescriptions.map((p) => (
          <li key={p.id}><strong>{p.drug_name}</strong> {p.dosage} {p.frequency} {p.duration_days ? `× ${p.duration_days}d` : ""} <Badge value={p.status} /></li>
        ))}
      </ul>
      {!locked && canPrescribe && (
        <form className="form-grid" onSubmit={add}>
          <Field label="Medication" span>
            <select value={rx.medication_id} onChange={(e) => {
              const m = meds.data?.find((x) => x.id === Number(e.target.value));
              setRx({ ...rx, medication_id: m ? m.id : "", drug_name: m ? `${m.name} ${m.strength ?? ""}`.trim() : rx.drug_name });
              setCheck(null);
            }}>
              <option value="">— free text —</option>
              {meds.data?.map((m) => <option key={m.id} value={m.id}>{m.name} {m.strength} ({m.stock_quantity})</option>)}
            </select>
          </Field>
          <Field label="Drug *" span><input required value={rx.drug_name} onChange={(e) => { setRx({ ...rx, drug_name: e.target.value }); setCheck(null); }} /></Field>
          <Field label="Dose"><input value={rx.dosage} onChange={(e) => setRx({ ...rx, dosage: e.target.value })} /></Field>
          <Field label="Frequency"><input value={rx.frequency} onChange={(e) => setRx({ ...rx, frequency: e.target.value })} /></Field>
          <Field label="Days"><input type="number" value={rx.duration_days} onChange={(e) => setRx({ ...rx, duration_days: e.target.value ? Number(e.target.value) : "" })} /></Field>
          <Field label="Qty"><input type="number" min={1} value={rx.quantity} onChange={(e) => setRx({ ...rx, quantity: Number(e.target.value) })} /></Field>
          <div className="span row gap">
            <button type="button" className="btn ai" disabled={!rx.drug_name} onClick={runCheck}>✦ Safety check</button>
            <button className="btn primary" disabled={!check || blocking} title={!check ? "Run the safety check first" : ""}>+ Prescribe</button>
            {blocking && <span className="error small">Contraindicated: resolve before prescribing</span>}
          </div>
        </form>
      )}
      {check && <AgentResultView run={check} />}
      <ErrorNote error={error} />
    </Card>
  );
}

function LabOrderBox({ enc }: { enc: Encounter }) {
  const tests = useApi<LabTest[]>("/api/labs/tests");
  const [chosen, setChosen] = useState<number[]>([]);
  const [priority, setPriority] = useState("routine");
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const order = async () => {
    try {
      const o = await api.post<{ id: number }>("/api/labs/orders", { patient_id: enc.patient_id, encounter_id: enc.id, test_ids: chosen, priority });
      setMsg(`Lab order #${o.id} created`);
      setChosen([]);
    } catch (e) {
      setError((e as Error).message);
    }
  };
  return (
    <Card title="Lab order">
      <div className="chips">
        {tests.data?.map((tst) => (
          <button key={tst.id} type="button" className={`chip ${chosen.includes(tst.id) ? "on" : ""}`}
            onClick={() => setChosen(chosen.includes(tst.id) ? chosen.filter((x) => x !== tst.id) : [...chosen, tst.id])}>{tst.code}</button>
        ))}
      </div>
      <div className="row gap">
        <select value={priority} onChange={(e) => setPriority(e.target.value)}><option>routine</option><option>urgent</option><option>stat</option></select>
        <button className="btn" disabled={!chosen.length} onClick={order}>Order {chosen.length || ""}</button>
        {msg && <span className="muted small">{msg}</span>}
      </div>
      <ErrorNote error={error} />
    </Card>
  );
}
