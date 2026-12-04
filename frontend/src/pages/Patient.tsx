import { useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { AgentForm, AgentResultView } from "../components/agents";
import { Badge, Card, ErrorNote, Modal, PageHeader, fmtDateTime } from "../components/ui";
import { AgentMeta, AgentRun, api, Encounter, Patient } from "../lib/api";
import { useApi, useAuth } from "../lib/auth";
import { useI18n } from "../lib/i18n";
import { AppointmentForm } from "./Appointments";
import { PatientForm } from "./Patients";

interface TimelineEvent {
  kind: string;
  id: number;
  date: string;
  title: string;
  detail?: string | null;
  by?: string | null;
}

const ICONS: Record<string, string> = { appointment: "◷", encounter: "✚", lab: "⚗", prescription: "℞", invoice: "€", communication: "✉" };

export default function PatientPage() {
  const { id } = useParams();
  const nav = useNavigate();
  const { t } = useI18n();
  const { user } = useAuth();
  const { data: p, reload, error } = useApi<Patient>(`/api/patients/${id}`);
  const timeline = useApi<TimelineEvent[]>(`/api/patients/${id}/timeline`);
  const agents = useApi<{ agents: AgentMeta[] }>("/api/agents");
  const [modal, setModal] = useState<null | "edit" | "appt" | string>(null);
  const [run, setRun] = useState<AgentRun | null>(null);
  const [err, setErr] = useState<string | null>(null);

  if (error) return <ErrorNote error={error} />;
  if (!p) return <div className="muted">Loading…</div>;
  const clinical = ["doctor", "nurse", "admin"].includes(user?.role ?? "");

  const newEncounter = async () => {
    try {
      const enc = await api.post<Encounter>("/api/encounters", { patient_id: p.id });
      nav(`/encounters/${enc.id}`);
    } catch (e) {
      setErr((e as Error).message);
    }
  };
  const agent = (name: string) => agents.data?.agents.find((a) => a.name === name);
  const openAgent = (name: string) => {
    setRun(null);
    setModal(name);
  };

  return (
    <>
      <PageHeader
        title={`${p.first_name} ${p.last_name}`}
        subtitle={`${p.mrn} · ${p.age ?? "?"} y · ${p.sex ?? ""} · ${p.blood_type ?? ""}`}
        actions={
          <>
            {clinical && <button className="btn primary" onClick={newEncounter}>+ {t("New encounter")}</button>}
            <button className="btn" onClick={() => setModal("appt")}>+ {t("New appointment")}</button>
            <button className="btn" onClick={() => setModal("edit")}>✎</button>
          </>
        }
      />
      <ErrorNote error={err} />
      {p.is_anonymized && <div className="error">This record has been anonymised (GDPR erasure).</div>}
      <div className="grid-2">
        <Card title="Profile">
          <dl className="kv">
            <div><dt>{t("Allergies")}</dt><dd>{p.allergies ? <Badge value={p.allergies} tone="red" /> : "NKDA"}</dd></div>
            <div><dt>{t("Chronic conditions")}</dt><dd>{p.chronic_conditions ?? "—"}</dd></div>
            <div><dt>{t("Current medications")}</dt><dd>{p.current_medications ?? "—"}</dd></div>
            <div><dt>{t("Insurance")}</dt><dd>{p.insurance_provider ?? "self-pay"} {p.insurance_number ? `· ${p.insurance_number}` : ""}</dd></div>
            <div><dt>{t("Phone")}</dt><dd>{p.phone ?? "—"}</dd></div>
            <div><dt>{t("Email")}</dt><dd>{p.email ?? "—"}</dd></div>
            <div><dt>Address</dt><dd>{[p.address, p.city, p.country].filter(Boolean).join(", ")}</dd></div>
            <div><dt>{t("Language")}</dt><dd>{p.preferred_language} · {p.preferred_channel}</dd></div>
            <div><dt>Consent</dt><dd>{p.gdpr_consent ? <Badge value="GDPR ✓" tone="green" /> : <Badge value="no consent" tone="red" />} {p.marketing_consent && <Badge value="reminders ✓" tone="blue" />}</dd></div>
          </dl>
        </Card>
        <Card title="✦ AI">
          <div className="ai-grid">
            {clinical && <button className="btn ai" onClick={() => openAgent("clinical_decision_support")}>Medication safety & differential</button>}
            <button className="btn ai" onClick={() => openAgent("triage")}>Triage</button>
            <button className="btn ai" onClick={() => openAgent("patient_engagement")}>Message patient</button>
            <button className="btn ai" onClick={() => openAgent("scheduling")}>Find a slot & book</button>
          </div>
        </Card>
      </div>
      <Card title={t("Timeline")}>
        {!timeline.data?.length && <div className="muted">No history yet.</div>}
        <ol className="timeline">
          {timeline.data?.map((e) => (
            <li key={`${e.kind}-${e.id}`} className={`tl-${e.kind}`} onClick={() => e.kind === "encounter" && nav(`/encounters/${e.id}`)}>
              <span className="tl-icon">{ICONS[e.kind]}</span>
              <div>
                <div className="row gap"><strong>{e.title.replace(/_/g, " ")}</strong><span className="muted small">{fmtDateTime(e.date)}</span>{e.by && <span className="muted small">· {e.by}</span>}</div>
                {e.detail && <div className="small">{e.detail}</div>}
              </div>
            </li>
          ))}
        </ol>
      </Card>
      {modal === "edit" && (
        <Modal title="Edit patient" onClose={() => setModal(null)} wide>
          <PatientForm initial={p} onCancel={() => setModal(null)} onSaved={() => { setModal(null); reload(); }} />
        </Modal>
      )}
      {modal === "appt" && (
        <Modal title={t("New appointment")} onClose={() => setModal(null)}>
          <AppointmentForm patientId={p.id} onSaved={() => { setModal(null); timeline.reload(); }} />
        </Modal>
      )}
      {modal && agent(modal) && (
        <Modal title={agent(modal)!.title} onClose={() => { setModal(null); timeline.reload(); }} wide>
          <p className="muted">{agent(modal)!.description}</p>
          <AgentForm agent={agent(modal)!} initial={{ patient_id: p.id, age: p.age ?? undefined }} onResult={setRun} />
          {run && <AgentResultView run={run} onChange={setRun} />}
        </Modal>
      )}
    </>
  );
}
