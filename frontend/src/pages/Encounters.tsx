import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Badge, Card, PageHeader, Table, fmtDateTime } from "../components/ui";
import { Encounter } from "../lib/api";
import { useApi, useAuth } from "../lib/auth";
import { useI18n } from "../lib/i18n";

export default function EncountersPage() {
  const { t } = useI18n();
  const { user } = useAuth();
  const nav = useNavigate();
  const [status, setStatus] = useState("");
  const [mine, setMine] = useState(user?.role === "doctor");
  const { data } = useApi<Encounter[]>("/api/encounters", { status, doctor_id: mine ? user?.id : undefined });
  return (
    <>
      <PageHeader title={t("Encounters")} subtitle="SOAP documentation, diagnoses, e-prescriptions" actions={
        <>
          <label className="check"><input type="checkbox" checked={mine} onChange={(e) => setMine(e.target.checked)} /> mine</label>
          <select value={status} onChange={(e) => setStatus(e.target.value)}><option value="">all</option><option value="open">open</option><option value="signed">signed</option></select>
        </>
      } />
      <Card>
        <Table<Encounter>
          rows={data}
          onRowClick={(e) => nav(`/encounters/${e.id}`)}
          columns={[
            { key: "date", label: t("Date"), render: (e) => fmtDateTime(e.date) },
            { key: "patient", label: t("Patient"), render: (e) => <strong>{e.patient_name}</strong> },
            { key: "cc", label: "Chief complaint", render: (e) => e.chief_complaint ?? "—" },
            { key: "dx", label: t("Diagnoses"), render: (e) => e.diagnoses.map((d) => d.icd10_code).join(", ") || "—" },
            { key: "doctor", label: t("Doctor"), render: (e) => e.doctor_name },
            { key: "status", label: t("Status"), render: (e) => <Badge value={e.status} /> },
          ]}
        />
      </Card>
    </>
  );
}
