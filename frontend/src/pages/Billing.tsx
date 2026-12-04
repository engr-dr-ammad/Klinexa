import { useState } from "react";
import { Badge, Card, ErrorNote, Field, Modal, PageHeader, PatientPicker, Table, fmtDate, fmtMoney } from "../components/ui";
import { api, Invoice } from "../lib/api";
import { useApi } from "../lib/auth";
import { useI18n } from "../lib/i18n";

interface Service { id: number; code: string; name: string; category: string; price: number }

export default function BillingPage() {
  const { t } = useI18n();
  const [status, setStatus] = useState("");
  const { data, reload } = useApi<Invoice[]>("/api/billing/invoices", { status });
  const [open, setOpen] = useState<number | null>(null);
  const [creating, setCreating] = useState(false);
  const total = (data ?? []).filter((i) => ["issued", "partially_paid"].includes(i.status)).reduce((s, i) => s + i.total - i.amount_paid, 0);
  return (
    <>
      <PageHeader title={t("Billing")} subtitle={`${t("Outstanding")}: ${fmtMoney(total)}`} actions={
        <>
          <select value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">all</option>{["draft", "issued", "partially_paid", "paid", "cancelled"].map((s) => <option key={s}>{s}</option>)}
          </select>
          <button className="btn primary" onClick={() => setCreating(true)}>+ {t("New invoice")}</button>
        </>
      } />
      <Card>
        <Table<Invoice>
          rows={data}
          onRowClick={(i) => setOpen(i.id)}
          columns={[
            { key: "number", label: "No.", render: (i) => <code>{i.number}</code> },
            { key: "date", label: t("Date"), render: (i) => fmtDate(i.issued_at ?? i.created_at) },
            { key: "patient", label: t("Patient"), render: (i) => i.patient_name },
            { key: "payer", label: "Payer", render: (i) => <Badge value={i.payer} tone="blue" /> },
            { key: "total", label: t("Total"), render: (i) => fmtMoney(i.total, i.currency) },
            { key: "paid", label: t("Paid"), render: (i) => fmtMoney(i.amount_paid, i.currency) },
            { key: "due", label: "Due", render: (i) => fmtDate(i.due_date) },
            { key: "status", label: t("Status"), render: (i) => <Badge value={i.status} /> },
          ]}
        />
      </Card>
      {open && <InvoiceModal id={open} onClose={() => { setOpen(null); reload(); }} />}
      {creating && <NewInvoice onClose={(id) => { setCreating(false); reload(); if (id) setOpen(id); }} />}
    </>
  );
}

function InvoiceModal({ id, onClose }: { id: number; onClose: () => void }) {
  const { t } = useI18n();
  const { data: inv, setData } = useApi<Invoice>(`/api/billing/invoices/${id}`);
  const services = useApi<Service[]>("/api/billing/services");
  const [amount, setAmount] = useState("");
  const [method, setMethod] = useState("card");
  const [error, setError] = useState<string | null>(null);
  if (!inv) return null;
  const act = async (fn: () => Promise<Invoice>) => {
    setError(null);
    try {
      setData(await fn());
    } catch (e) {
      setError((e as Error).message);
    }
  };
  const balance = inv.total - inv.amount_paid;
  return (
    <Modal title={`${inv.number} · ${inv.patient_name}`} onClose={onClose} wide>
      <div className="row gap"><Badge value={inv.status} /><Badge value={inv.payer} tone="blue" /><span className="muted small">Due {fmtDate(inv.due_date)}</span></div>
      <table className="compact">
        <thead><tr><th>Code</th><th>Description</th><th>Qty</th><th>Price</th><th>{t("Total")}</th></tr></thead>
        <tbody>
          {inv.items.map((it) => <tr key={it.id}><td>{it.code}</td><td>{it.description}</td><td>{it.quantity}</td><td>{fmtMoney(it.unit_price, inv.currency)}</td><td>{fmtMoney(it.total, inv.currency)}</td></tr>)}
        </tbody>
        <tfoot>
          <tr><td colSpan={4}>Subtotal</td><td>{fmtMoney(inv.subtotal, inv.currency)}</td></tr>
          {inv.tax > 0 && <tr><td colSpan={4}>VAT</td><td>{fmtMoney(inv.tax, inv.currency)}</td></tr>}
          <tr><td colSpan={4}><strong>{t("Total")}</strong></td><td><strong>{fmtMoney(inv.total, inv.currency)}</strong></td></tr>
          <tr><td colSpan={4}>{t("Paid")}</td><td>{fmtMoney(inv.amount_paid, inv.currency)}</td></tr>
        </tfoot>
      </table>
      {inv.status === "draft" && (
        <div className="row gap wrap">
          <select onChange={(e) => {
            const s = services.data?.find((x) => x.id === Number(e.target.value));
            if (s) act(() => api.post<Invoice>(`/api/billing/invoices/${inv.id}/items`, { code: s.code, description: s.name, quantity: 1, unit_price: s.price }));
            e.target.value = "";
          }}>
            <option value="">+ add service…</option>
            {services.data?.map((s) => <option key={s.id} value={s.id}>{s.code} · {s.name} · {fmtMoney(s.price)}</option>)}
          </select>
          <button className="btn primary" onClick={() => act(() => api.post<Invoice>(`/api/billing/invoices/${inv.id}/issue`))}>{t("Issue")}</button>
        </div>
      )}
      {["issued", "partially_paid"].includes(inv.status) && (
        <div className="row gap">
          <input type="number" step="0.01" placeholder={balance.toFixed(2)} value={amount} onChange={(e) => setAmount(e.target.value)} style={{ width: 140 }} />
          <select value={method} onChange={(e) => setMethod(e.target.value)}>{["card", "cash", "bank_transfer", "insurance"].map((m) => <option key={m}>{m}</option>)}</select>
          <button className="btn primary" onClick={() => act(() => api.post<Invoice>(`/api/billing/invoices/${inv.id}/payments`, { amount: Number(amount || balance.toFixed(2)), method }))}>{t("Record payment")}</button>
        </div>
      )}
      {inv.payments.length > 0 && (
        <ul className="plain small">{inv.payments.map((p) => <li key={p.id}>{fmtDate(p.paid_at)} · {p.method} · {fmtMoney(p.amount, inv.currency)}</li>)}</ul>
      )}
      {["draft", "issued"].includes(inv.status) && !inv.payments.length && (
        <button className="btn ghost" onClick={() => act(() => api.post<Invoice>(`/api/billing/invoices/${inv.id}/cancel`))}>{t("Cancel")} invoice</button>
      )}
      <ErrorNote error={error} />
    </Modal>
  );
}

function NewInvoice({ onClose }: { onClose: (id?: number) => void }) {
  const { t } = useI18n();
  const [patient, setPatient] = useState<number | "">("");
  const [payer, setPayer] = useState("self");
  const [error, setError] = useState<string | null>(null);
  const create = async () => {
    try {
      const inv = await api.post<Invoice>("/api/billing/invoices", { patient_id: patient, payer, items: [] });
      onClose(inv.id);
    } catch (e) {
      setError((e as Error).message);
    }
  };
  return (
    <Modal title={t("New invoice")} onClose={() => onClose()}>
      <div className="form-grid">
        <Field label={t("Patient")} span><PatientPicker value={patient} onChange={setPatient} /></Field>
        <Field label="Payer"><select value={payer} onChange={(e) => setPayer(e.target.value)}><option value="self">Self-pay</option><option value="rfzo">RFZO</option><option value="private_insurance">Private insurance</option></select></Field>
        <div className="span row gap"><button className="btn primary" disabled={!patient} onClick={create}>{t("Create")}</button><ErrorNote error={error} /></div>
        <p className="span muted small">Tip: open an encounter and use ✦ Prepare invoice to let the billing agent build it automatically.</p>
      </div>
    </Modal>
  );
}
