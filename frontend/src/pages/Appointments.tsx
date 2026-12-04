import { FormEvent, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Badge, Card, DoctorSelect, ErrorNote, Field, Modal, PageHeader, PatientPicker, isoDate, isoLocal, useDoctors } from "../components/ui";
import { api, Appointment } from "../lib/api";
import { useApi } from "../lib/auth";
import { useI18n } from "../lib/i18n";

export function AppointmentForm({ patientId, doctorId, start, onSaved }: { patientId?: number; doctorId?: number; start?: string; onSaved: () => void }) {
  const { t } = useI18n();
  const [patient, setPatient] = useState<number | "">(patientId ?? "");
  const [doctor, setDoctor] = useState<number | "">(doctorId ?? "");
  const [when, setWhen] = useState(start ?? isoLocal(new Date(Date.now() + 86400000)).slice(0, 11) + "09:00");
  const [duration, setDuration] = useState(30);
  const [type, setType] = useState("consultation");
  const [channel, setChannel] = useState("in_person");
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await api.post("/api/appointments", { patient_id: patient, doctor_id: doctor, start_time: when, duration_minutes: duration, type, channel, reason });
      onSaved();
    } catch (err) {
      setError((err as Error).message);
    }
  };
  return (
    <form className="form-grid" onSubmit={submit}>
      <Field label={t("Patient") + " *"} span><PatientPicker value={patient} onChange={setPatient} /></Field>
      <Field label={t("Doctor") + " *"}><DoctorSelect value={doctor} onChange={setDoctor} /></Field>
      <Field label={t("Date") + " *"}><input type="datetime-local" required value={when} onChange={(e) => setWhen(e.target.value)} /></Field>
      <Field label="Minutes"><input type="number" min={5} step={5} value={duration} onChange={(e) => setDuration(Number(e.target.value))} /></Field>
      <Field label={t("Type")}>
        <select value={type} onChange={(e) => setType(e.target.value)}>
          {["consultation", "follow_up", "procedure", "vaccination", "check_up"].map((x) => <option key={x}>{x}</option>)}
        </select>
      </Field>
      <Field label="Channel">
        <select value={channel} onChange={(e) => setChannel(e.target.value)}><option value="in_person">In person</option><option value="telemedicine">Telemedicine</option></select>
      </Field>
      <Field label={t("Reason")}><input value={reason} onChange={(e) => setReason(e.target.value)} /></Field>
      <div className="span row gap">
        <button className="btn primary" disabled={!patient || !doctor}>{t("Create")}</button>
        <ErrorNote error={error} />
      </div>
    </form>
  );
}

const NEXT: Record<string, string[]> = {
  scheduled: ["confirmed", "checked_in", "cancelled", "no_show"],
  confirmed: ["checked_in", "cancelled", "no_show"],
  checked_in: ["in_progress", "completed"],
  in_progress: ["completed"],
};

export default function AppointmentsPage() {
  const { t } = useI18n();
  const nav = useNavigate();
  const [day, setDay] = useState(isoDate(new Date()));
  const [creating, setCreating] = useState(false);
  const doctors = useDoctors();
  const startD = new Date(day + "T00:00");
  const { data, reload } = useApi<Appointment[]>("/api/appointments", { start: isoLocal(startD), end: isoLocal(new Date(startD.getTime() + 86400000)) });
  const [error, setError] = useState<string | null>(null);

  const setStatus = async (a: Appointment, status: string) => {
    try {
      await api.patch(`/api/appointments/${a.id}`, { status });
      reload();
    } catch (e) {
      setError((e as Error).message);
    }
  };
  const shift = (days: number) => setDay(isoDate(new Date(startD.getTime() + days * 86400000)));

  return (
    <>
      <PageHeader title={t("Appointments")} actions={
        <>
          <button className="btn" onClick={() => shift(-1)}>‹</button>
          <input type="date" value={day} onChange={(e) => setDay(e.target.value)} />
          <button className="btn" onClick={() => shift(1)}>›</button>
          <button className="btn primary" onClick={() => setCreating(true)}>+ {t("New appointment")}</button>
        </>
      } />
      <ErrorNote error={error} />
      <div className="columns">
        {doctors.map((d) => {
          const list = (data ?? []).filter((a) => a.doctor_id === d.id);
          return (
            <Card key={d.id} title={<>{d.full_name} <span className="muted small">{d.specialty}</span></>}>
              {!list.length && <div className="muted small">—</div>}
              <ul className="appt-list">
                {list.map((a) => (
                  <li key={a.id} className={`appt appt-${a.status}`}>
                    <div className="row gap">
                      <strong>{new Date(a.start_time).toLocaleTimeString("sr-Latn-RS", { hour: "2-digit", minute: "2-digit" })}</strong>
                      <a onClick={() => nav(`/patients/${a.patient_id}`)}>{a.patient_name}</a>
                      {a.channel === "telemedicine" && <Badge value="tele" tone="blue" />}
                      <span className="grow" />
                      <Badge value={a.status} />
                    </div>
                    <div className="muted small">{a.type} · {a.reason ?? ""}</div>
                    {NEXT[a.status] && (
                      <div className="row gap wrap">
                        {NEXT[a.status].map((s) => <button key={s} className="btn tiny" onClick={() => setStatus(a, s)}>{s.replace("_", " ")}</button>)}
                      </div>
                    )}
                  </li>
                ))}
              </ul>
            </Card>
          );
        })}
      </div>
      {creating && (
        <Modal title={t("New appointment")} onClose={() => setCreating(false)}>
          <AppointmentForm start={`${day}T09:00`} onSaved={() => { setCreating(false); reload(); }} />
        </Modal>
      )}
    </>
  );
}
