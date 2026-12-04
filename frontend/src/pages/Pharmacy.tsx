import { FormEvent, useState } from "react";
import { QuickAgent } from "../components/agents";
import { Badge, Card, ErrorNote, Field, Modal, PageHeader, Table, fmtDate, fmtMoney } from "../components/ui";
import { api, Medication, Prescription } from "../lib/api";
import { useApi, useAuth } from "../lib/auth";
import { useI18n } from "../lib/i18n";

export default function PharmacyPage() {
  const { t } = useI18n();
  const { user } = useAuth();
  const [q, setQ] = useState("");
  const meds = useApi<Medication[]>("/api/pharmacy/medications", { q });
  const rx = useApi<Prescription[]>("/api/encounters/prescriptions/all", { status: "active" });
  const [receive, setReceive] = useState<Medication | null>(null);
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const canManage = ["pharmacist", "manager", "admin"].includes(user?.role ?? "");

  const dispense = async (p: Prescription) => {
    setError(null);
    try {
      await api.post(`/api/pharmacy/prescriptions/${p.id}/dispense`);
      rx.reload();
      meds.reload();
    } catch (e) {
      setError((e as Error).message);
    }
  };

  return (
    <>
      <PageHeader title={t("Pharmacy")} subtitle="Formulary, batches (first-expiry-first-out), dispensing" actions={
        canManage && <button className="btn primary" onClick={() => setCreating(true)}>+ Medication</button>
      } />
      <ErrorNote error={error} />
      {canManage && (
        <Card title="✦ Inventory optimizer" className="ai-card">
          <QuickAgent name="inventory" input={{ expiry_days: 90 }} label="Analyse stock & propose purchase order" />
        </Card>
      )}
      <div className="grid-main">
        <Card title={t("Medications")}>
          <input className="search" placeholder={t("Search")} value={q} onChange={(e) => setQ(e.target.value)} />
          <Table<Medication>
            rows={meds.data}
            columns={[
              { key: "name", label: t("Name"), render: (m) => <><strong>{m.name}</strong> <span className="muted small">{m.strength} {m.form}</span></> },
              { key: "atc", label: "ATC", render: (m) => m.atc_code ?? "—" },
              { key: "stock", label: t("Stock"), render: (m) => <Badge value={m.stock_quantity} tone={m.stock_quantity === 0 ? "red" : m.stock_quantity <= m.reorder_level ? "amber" : "green"} /> },
              { key: "reorder", label: "Reorder at", render: (m) => m.reorder_level },
              { key: "price", label: "Price", render: (m) => fmtMoney(m.unit_price) },
              { key: "supplier", label: "Supplier", render: (m) => m.supplier ?? "—" },
              { key: "a", label: "", render: (m) => canManage && <button className="btn tiny" onClick={() => setReceive(m)}>+ batch</button> },
            ]}
          />
        </Card>
        <Card title={`${t("Prescriptions")} · active`}>
          <Table<Prescription>
            rows={rx.data}
            columns={[
              { key: "drug", label: "Drug", render: (p) => <><strong>{p.drug_name}</strong><div className="muted small">{p.dosage} {p.frequency}</div></> },
              { key: "qty", label: "Qty", render: (p) => p.quantity },
              { key: "date", label: t("Date"), render: (p) => fmtDate(p.created_at) },
              { key: "a", label: "", render: (p) => user?.role === "pharmacist" || user?.role === "admin" ? <button className="btn tiny primary" onClick={() => dispense(p)}>{t("Dispense")}</button> : null },
            ]}
          />
        </Card>
      </div>
      {receive && <ReceiveBatch med={receive} onClose={() => { setReceive(null); meds.reload(); }} />}
      {creating && <NewMedication onClose={() => { setCreating(false); meds.reload(); }} />}
    </>
  );
}

function ReceiveBatch({ med, onClose }: { med: Medication; onClose: () => void }) {
  const batches = useApi<{ id: number; batch_number: string; quantity: number; expiry_date: string }[]>(`/api/pharmacy/medications/${med.id}/batches`);
  const [b, setB] = useState({ batch_number: "", quantity: 100, expiry_date: "" });
  const [error, setError] = useState<string | null>(null);
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    try {
      await api.post(`/api/pharmacy/medications/${med.id}/batches`, b);
      onClose();
    } catch (err) {
      setError((err as Error).message);
    }
  };
  return (
    <Modal title={`Receive stock · ${med.name}`} onClose={onClose}>
      <Table rows={batches.data} columns={[
        { key: "batch_number", label: "Batch" }, { key: "quantity", label: "Qty" },
        { key: "expiry_date", label: "Expiry", render: (x) => fmtDate(x.expiry_date) },
      ]} />
      <form className="form-grid" onSubmit={submit}>
        <Field label="Batch no."><input required value={b.batch_number} onChange={(e) => setB({ ...b, batch_number: e.target.value })} /></Field>
        <Field label="Quantity"><input type="number" min={1} required value={b.quantity} onChange={(e) => setB({ ...b, quantity: Number(e.target.value) })} /></Field>
        <Field label="Expiry"><input type="date" required value={b.expiry_date} onChange={(e) => setB({ ...b, expiry_date: e.target.value })} /></Field>
        <div className="span row gap"><button className="btn primary">Receive</button><ErrorNote error={error} /></div>
      </form>
    </Modal>
  );
}

function NewMedication({ onClose }: { onClose: () => void }) {
  const [m, setM] = useState({ name: "", generic_name: "", atc_code: "", form: "tablet", strength: "", unit_price: 0, reorder_level: 20, supplier: "" });
  const [error, setError] = useState<string | null>(null);
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    try {
      await api.post("/api/pharmacy/medications", m);
      onClose();
    } catch (err) {
      setError((err as Error).message);
    }
  };
  const f = (k: keyof typeof m, label: string, type = "text") => (
    <Field label={label}><input type={type} value={m[k]} onChange={(e) => setM({ ...m, [k]: type === "number" ? Number(e.target.value) : e.target.value })} /></Field>
  );
  return (
    <Modal title="New medication" onClose={onClose}>
      <form className="form-grid" onSubmit={submit}>
        {f("name", "Name *")}{f("generic_name", "Generic (INN)")}{f("atc_code", "ATC")}{f("form", "Form")}{f("strength", "Strength")}
        {f("unit_price", "Unit price", "number")}{f("reorder_level", "Reorder level", "number")}{f("supplier", "Supplier")}
        <div className="span row gap"><button className="btn primary" disabled={!m.name}>Create</button><ErrorNote error={error} /></div>
      </form>
    </Modal>
  );
}
