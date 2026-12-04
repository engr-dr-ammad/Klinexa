import { FormEvent, useState } from "react";
import { BrowserRouter, Navigate, NavLink, Route, Routes } from "react-router-dom";
import { ErrorNote } from "./components/ui";
import { useAuth } from "./lib/auth";
import { Lang, useI18n } from "./lib/i18n";
import AgentsPage from "./pages/Agents";
import AppointmentsPage from "./pages/Appointments";
import BillingPage from "./pages/Billing";
import CompliancePage from "./pages/Compliance";
import CopilotPage from "./pages/Copilot";
import CrmPage from "./pages/Crm";
import Dashboard from "./pages/Dashboard";
import EncounterPage from "./pages/Encounter";
import EncountersPage from "./pages/Encounters";
import LabsPage from "./pages/Labs";
import PatientPage from "./pages/Patient";
import PatientsPage from "./pages/Patients";
import PharmacyPage from "./pages/Pharmacy";
import StaffPage from "./pages/Staff";

const CLINICAL_READ = ["admin", "doctor", "nurse", "pharmacist", "lab_tech", "billing"];

const NAV: { to: string; label: string; icon: string; roles?: string[] }[] = [
  { to: "/", label: "Dashboard", icon: "▦" },
  { to: "/copilot", label: "Copilot", icon: "✦" },
  { to: "/patients", label: "Patients", icon: "☺" },
  { to: "/appointments", label: "Appointments", icon: "◷" },
  { to: "/encounters", label: "Encounters", icon: "✚", roles: CLINICAL_READ },
  { to: "/labs", label: "Laboratory", icon: "⚗", roles: CLINICAL_READ },
  { to: "/pharmacy", label: "Pharmacy", icon: "℞" },
  { to: "/billing", label: "Billing", icon: "€", roles: ["billing", "receptionist", "manager", "admin"] },
  { to: "/crm", label: "CRM", icon: "✉" },
  { to: "/agents", label: "AI Agents", icon: "◈" },
  { to: "/staff", label: "Staff", icon: "☷" },
  { to: "/compliance", label: "Compliance", icon: "⚖", roles: ["admin", "manager"] },
];

function Login() {
  const { login } = useAuth();
  const { t } = useI18n();
  const [email, setEmail] = useState("admin@klinexa.rs");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await login(email, password);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="login-wrap">
      <form className="login card" onSubmit={submit}>
        <div className="brand big"><span className="logo">K</span> Klinexa <span className="muted cyr">Клинекса</span></div>
        <p className="muted">{t("Smart support for doctors")}</p>
        <label className="field"><span>{t("Email")}</span><input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required /></label>
        <label className="field"><span>{t("Password")}</span><input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required /></label>
        <button className="btn primary block" disabled={busy}>{busy ? "…" : t("Sign in")}</button>
        <ErrorNote error={error} />
        <p className="muted small">Demo: any seeded account (e.g. ana.jovanovic@klinexa.rs) with password <code>Klinexa2026!</code></p>
        <LangSwitch />
      </form>
    </div>
  );
}

function LangSwitch() {
  const { lang, setLang } = useI18n();
  return (
    <div className="lang">
      {(["en", "sr-Latn", "sr-Cyrl"] as Lang[]).map((l) => (
        <button key={l} type="button" title={l === "en" ? "English" : l === "sr-Latn" ? "Srpski (latinica)" : "Српски (ћирилица)"} className={`chip ${lang === l ? "on" : ""}`} onClick={() => setLang(l)}>
          {l === "en" ? "EN" : l === "sr-Latn" ? "Lat" : "Ћир"}
        </button>
      ))}
    </div>
  );
}

function Shell() {
  const { user, logout } = useAuth();
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  if (!user) return null;
  return (
    <div className={`shell ${open ? "nav-open" : ""}`}>
      <aside className="sidebar">
        <div className="brand"><span className="logo">K</span> Klinexa</div>
        <nav>
          {NAV.filter((n) => !n.roles || n.roles.includes(user.role)).map((n) => (
            <NavLink key={n.to} to={n.to} end={n.to === "/"} onClick={() => setOpen(false)}>
              <span className="nav-icon">{n.icon}</span>
              {t(n.label)}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-foot">
          <LangSwitch />
        </div>
      </aside>
      <div className="main">
        <header className="topbar">
          <button className="btn ghost menu" onClick={() => setOpen(!open)} aria-label="Menu">☰</button>
          <div className="grow" />
          <div className="user">
            <strong>{user.full_name}</strong>
            <span className="muted small">{user.role.replace("_", " ")}</span>
          </div>
          <button className="btn ghost" onClick={logout}>{t("Sign out")}</button>
        </header>
        <main className="content">
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/copilot" element={<CopilotPage />} />
            <Route path="/patients" element={<PatientsPage />} />
            <Route path="/patients/:id" element={<PatientPage />} />
            <Route path="/appointments" element={<AppointmentsPage />} />
            <Route path="/encounters" element={<EncountersPage />} />
            <Route path="/encounters/:id" element={<EncounterPage />} />
            <Route path="/labs" element={<LabsPage />} />
            <Route path="/pharmacy" element={<PharmacyPage />} />
            <Route path="/billing" element={<BillingPage />} />
            <Route path="/crm" element={<CrmPage />} />
            <Route path="/agents" element={<AgentsPage />} />
            <Route path="/staff" element={<StaffPage />} />
            <Route path="/compliance" element={<CompliancePage />} />
            <Route path="*" element={<Navigate to="/" />} />
          </Routes>
        </main>
      </div>
    </div>
  );
}

export default function App() {
  const { user, loading } = useAuth();
  if (loading) return <div className="pad muted">Loading…</div>;
  return <BrowserRouter>{user ? <Shell /> : <Login />}</BrowserRouter>;
}
