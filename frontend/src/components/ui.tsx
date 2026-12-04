import { ReactNode, useEffect, useState } from "react";
import { api, Patient, User } from "../lib/api";
import { useI18n } from "../lib/i18n";

export function Card({ title, actions, children, className = "" }: { title?: ReactNode; actions?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`card ${className}`}>
      {(title || actions) && (
        <header className="card-head">
          <h3>{title}</h3>
          <div className="row gap">{actions}</div>
        </header>
      )}
      {children}
    </section>
  );
}

export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: string; actions?: ReactNode }) {
  return (
    <div className="page-head">
      <div>
        <h1>{title}</h1>
        {subtitle && <p className="muted">{subtitle}</p>}
      </div>
      <div className="row gap">{actions}</div>
    </div>
  );
}

const TONES: Record<string, string> = {
  completed: "green", paid: "green", verified: "green", dispensed: "green", sent: "green", approved: "green", signed: "green", done: "green", N: "green",
  confirmed: "blue", issued: "blue", resulted: "blue", queued: "blue", in_progress: "blue", checked_in: "blue", open: "blue",
  scheduled: "gray", draft: "gray", ordered: "gray", active: "gray", low: "gray", normal: "gray",
  partially_paid: "amber", collected: "amber", pending_review: "amber", H: "amber", L: "amber", caution: "amber", moderate: "amber", high: "amber", urgent: "amber",
  cancelled: "red", no_show: "red", rejected: "red", HH: "red", LL: "red", contraindicated: "red", major: "red", failed: "red", stat: "red",
};

export function Badge({ value, tone }: { value: ReactNode; tone?: string }) {
  const t = tone ?? TONES[String(value)] ?? "gray";
  return <span className={`badge badge-${t}`}>{String(value).replace(/_/g, " ")}</span>;
}

export interface Column<T> {
  key: string;
  label: string;
  render?: (row: T) => ReactNode;
  width?: string;
}

export function Table<T extends { id?: number | string }>({ rows, columns, onRowClick, empty }: {
  rows: T[] | null | undefined;
  columns: Column<T>[];
  onRowClick?: (row: T) => void;
  empty?: string;
}) {
  const { t } = useI18n();
  if (!rows) return <div className="muted pad">{t("Loading…")}</div>;
  if (!rows.length) return <div className="muted pad">{empty ?? t("No data")}</div>;
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>{columns.map((c) => <th key={c.key} style={{ width: c.width }}>{c.label}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={r.id ?? i} onClick={onRowClick ? () => onRowClick(r) : undefined} className={onRowClick ? "clickable" : ""}>
              {columns.map((c) => (
                <td key={c.key}>{c.render ? c.render(r) : String((r as Record<string, unknown>)[c.key] ?? "—")}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Modal({ title, onClose, children, wide }: { title: string; onClose: () => void; children: ReactNode; wide?: boolean }) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  return (
    <div className="modal-backdrop" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className={`modal ${wide ? "modal-wide" : ""}`} role="dialog" aria-modal="true">
        <header className="card-head">
          <h3>{title}</h3>
          <button className="btn ghost" onClick={onClose} aria-label="Close">✕</button>
        </header>
        {children}
      </div>
    </div>
  );
}

export function Field({ label, children, span }: { label: string; children: ReactNode; span?: boolean }) {
  return (
    <label className={`field ${span ? "span" : ""}`}>
      <span>{label}</span>
      {children}
    </label>
  );
}

export function ErrorNote({ error }: { error: string | null | undefined }) {
  return error ? <div className="error">{error}</div> : null;
}

export function Stat({ label, value, hint, tone }: { label: string; value: ReactNode; hint?: string; tone?: string }) {
  return (
    <div className={`stat ${tone ? "stat-" + tone : ""}`}>
      <span className="stat-label">{label}</span>
      <strong className="stat-value">{value}</strong>
      {hint && <span className="muted small">{hint}</span>}
    </div>
  );
}

export function BarChart({ data, format }: { data: { label: string; value: number }[]; format?: (n: number) => string }) {
  const max = Math.max(1, ...data.map((d) => d.value));
  return (
    <div className="bars" role="img" aria-label="bar chart">
      {data.map((d) => (
        <div className="bar-col" key={d.label} title={`${d.label}: ${format ? format(d.value) : d.value}`}>
          <span className="bar-val">{d.value ? (format ? format(d.value) : d.value) : ""}</span>
          <div className="bar" style={{ height: `${(d.value / max) * 100}%` }} />
          <span className="bar-label">{d.label}</span>
        </div>
      ))}
    </div>
  );
}

export function PatientPicker({ value, onChange }: { value?: number | ""; onChange: (id: number | "") => void }) {
  const [q, setQ] = useState("");
  const [options, setOptions] = useState<Patient[]>([]);
  const [selected, setSelected] = useState<Patient | null>(null);
  useEffect(() => {
    if (value && (!selected || selected.id !== value)) {
      api.get<Patient>(`/api/patients/${value}`).then(setSelected).catch(() => {});
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value]);
  useEffect(() => {
    const h = setTimeout(() => {
      api.get<{ items: Patient[] }>("/api/patients", { q, limit: 8 }).then((r) => setOptions(r.items)).catch(() => {});
    }, 200);
    return () => clearTimeout(h);
  }, [q]);
  if (value && selected) {
    return (
      <div className="picked">
        <span>{selected.first_name} {selected.last_name} <span className="muted small">{selected.mrn}</span></span>
        <button type="button" className="btn ghost small" onClick={() => { setSelected(null); onChange(""); }}>✕</button>
      </div>
    );
  }
  return (
    <div className="picker">
      <input placeholder="Search patient…" value={q} onChange={(e) => setQ(e.target.value)} />
      {options.length > 0 && (
        <ul className="picker-list">
          {options.map((p) => (
            <li key={p.id} onMouseDown={() => { setSelected(p); onChange(p.id); }}>
              {p.first_name} {p.last_name} <span className="muted small">{p.mrn} · {p.age ?? "?"}y</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function useDoctors() {
  const [doctors, setDoctors] = useState<User[]>([]);
  useEffect(() => {
    api.get<User[]>("/api/staff/users", { role: "doctor" }).then(setDoctors).catch(() => {});
  }, []);
  return doctors;
}

export function DoctorSelect({ value, onChange }: { value?: number | ""; onChange: (id: number | "") => void }) {
  const doctors = useDoctors();
  return (
    <select value={value ?? ""} onChange={(e) => onChange(e.target.value ? Number(e.target.value) : "")}>
      <option value="">—</option>
      {doctors.map((d) => <option key={d.id} value={d.id}>{d.full_name}{d.specialty ? ` · ${d.specialty}` : ""}</option>)}
    </select>
  );
}

export const fmtDate = (s?: string | null) => (s ? new Date(s).toLocaleDateString("sr-Latn-RS") : "—");
export const fmtDateTime = (s?: string | null) =>
  s ? new Date(s).toLocaleString("sr-Latn-RS", { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" }) : "—";
export const fmtMoney = (n: number, cur = "RSD") => `${n.toLocaleString("sr-Latn-RS", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} ${cur}`;
export const isoLocal = (d: Date) => {
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`;
};
export const isoDate = (d: Date) => isoLocal(d).slice(0, 10);
