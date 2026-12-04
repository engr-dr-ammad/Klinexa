import { FormEvent, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Badge, Card, ErrorNote, Field, Modal, PageHeader, Table } from "../components/ui";
import { api, Patient } from "../lib/api";
import { useApi } from "../lib/auth";
import { useI18n } from "../lib/i18n";

const EMPTY: Partial<Patient> = { preferred_language: "sr-Latn", preferred_channel: "sms", country: "Serbia", gdpr_consent: true, marketing_consent: false };

export function PatientForm({ initial, onSaved, onCancel }: { initial?: Partial<Patient>; onSaved: (p: Patient) => void; onCancel: () => void }) {
  const { t } = useI18n();
  const [p, setP] = useState<Partial<Patient>>(initial ?? EMPTY);
  const [error, setError] = useState<string | null>(null);
  const set = (k: keyof Patient, v: unknown) => setP((s) => ({ ...s, [k]: v }));
  const text = (k: keyof Patient, label: string, type = "text") => (
    <Field label={label}><input type={type} value={(p[k] as string) ?? ""} onChange={(e) => set(k, e.target.value || null)} /></Field>
  );
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const body = Object.fromEntries(Object.entries(p).filter(([k]) => !["id", "mrn", "age", "is_anonymized", "consent_date", "created_at"].includes(k)));
      onSaved(initial?.id ? await api.patch<Patient>(`/api/patients/${initial.id}`, body) : await api.post<Patient>("/api/patients", body));
    } catch (err) {
      setError((err as Error).message);
    }
  };
  return (
    <form className="form-grid" onSubmit={submit}>
      <Field label={t("First name") + " *"}><input required value={p.first_name ?? ""} onChange={(e) => set("first_name", e.target.value)} /></Field>
      <Field label={t("Last name") + " *"}><input required value={p.last_name ?? ""} onChange={(e) => set("last_name", e.target.value)} /></Field>
      {text("date_of_birth", t("Date of birth"), "date")}
      <Field label={t("Sex")}>
        <select value={p.sex ?? ""} onChange={(e) => set("sex", e.target.value || null)}><option value="">—</option><option>M</option><option>F</option></select>
      </Field>
      {text("national_id", "JMBG / national ID")}
      {text("insurance_provider", t("Insurance") + " (RFZO…)")}
      {text("insurance_number", "LBO / policy no.")}
      {text("blood_type", "Blood type")}
      {text("phone", t("Phone"))}
      {text("email", t("Email"), "email")}
      {text("address", "Address")}
      {text("city", t("City"))}
      {text("allergies", t("Allergies"))}
      {text("chronic_conditions", t("Chronic conditions"))}
      {text("current_medications", t("Current medications"))}
      {text("emergency_contact", "Emergency contact")}
      <Field label={t("Language")}>
        <select value={p.preferred_language} onChange={(e) => set("preferred_language", e.target.value)}>
          <option value="sr-Latn">Srpski (latinica)</option><option value="sr-Cyrl">Српски (ћирилица)</option><option value="en">English</option>
        </select>
      </Field>
      <Field label="Channel">
        <select value={p.preferred_channel} onChange={(e) => set("preferred_channel", e.target.value)}>
          <option value="sms">SMS</option><option value="viber">Viber</option><option value="email">E-mail</option><option value="phone">Phone</option>
        </select>
      </Field>
      <label className="check span"><input type="checkbox" checked={!!p.gdpr_consent} onChange={(e) => set("gdpr_consent", e.target.checked)} /> Consent to processing of health data (GDPR Art. 9 / ZZPL)</label>
      <label className="check span"><input type="checkbox" checked={!!p.marketing_consent} onChange={(e) => set("marketing_consent", e.target.checked)} /> Consent to reminders &amp; campaigns</label>
      <div className="span row gap">
        <button className="btn primary">{t("Save")}</button>
        <button type="button" className="btn" onClick={onCancel}>{t("Cancel")}</button>
        <ErrorNote error={error} />
      </div>
    </form>
  );
}

export default function PatientsPage() {
  const { t } = useI18n();
  const nav = useNavigate();
  const [q, setQ] = useState("");
  const [creating, setCreating] = useState(false);
  const { data } = useApi<{ total: number; items: Patient[] }>("/api/patients", { q, limit: 200 });
  return (
    <>
      <PageHeader title={t("Patients")} subtitle={data ? `${data.total}` : ""}
        actions={<button className="btn primary" onClick={() => setCreating(true)}>+ {t("New patient")}</button>} />
      <Card>
        <input className="search" placeholder={`${t("Search")}: name, MRN, phone, LBO…`} value={q} onChange={(e) => setQ(e.target.value)} />
        <Table<Patient>
          rows={data?.items}
          onRowClick={(p) => nav(`/patients/${p.id}`)}
          columns={[
            { key: "mrn", label: "MRN" },
            { key: "name", label: t("Name"), render: (p) => <strong>{p.first_name} {p.last_name}</strong> },
            { key: "age", label: t("Age"), render: (p) => `${p.age ?? "—"} ${p.sex ?? ""}` },
            { key: "phone", label: t("Phone") },
            { key: "city", label: t("City") },
            { key: "conditions", label: t("Chronic conditions"), render: (p) => p.chronic_conditions ?? "—" },
            { key: "allergies", label: t("Allergies"), render: (p) => (p.allergies ? <Badge value={p.allergies} tone="red" /> : "—") },
            { key: "ins", label: t("Insurance"), render: (p) => p.insurance_provider ?? "—" },
          ]}
        />
      </Card>
      {creating && (
        <Modal title={t("New patient")} onClose={() => setCreating(false)} wide>
          <PatientForm onCancel={() => setCreating(false)} onSaved={(p) => nav(`/patients/${p.id}`)} />
        </Modal>
      )}
    </>
  );
}
