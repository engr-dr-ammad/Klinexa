import { FormEvent, useState } from "react";
import { Badge, Card, ErrorNote, Field, Modal, PageHeader, Table, fmtDateTime } from "../components/ui";
import { api, User } from "../lib/api";
import { useApi, useAuth } from "../lib/auth";
import { useI18n } from "../lib/i18n";

interface Shift { id: number; user_id: number; start: string; end: string; location?: string }

export default function StaffPage() {
  const { t } = useI18n();
  const { user } = useAuth();
  const users = useApi<User[]>("/api/staff/users");
  const shifts = useApi<Shift[]>("/api/staff/shifts", { start: new Date().toISOString().slice(0, 10) });
  const roles = useApi<string[]>("/api/staff/roles");
  const [creating, setCreating] = useState(false);
  const isAdmin = user?.role === "admin";
  const byId = Object.fromEntries((users.data ?? []).map((u) => [u.id, u.full_name]));

  const toggle = async (u: User) => {
    await api.patch(`/api/staff/users/${u.id}`, { is_active: !u.is_active });
    users.reload();
  };

  return (
    <>
      <PageHeader title={t("Staff")} actions={isAdmin && <button className="btn primary" onClick={() => setCreating(true)}>+ User</button>} />
      <div className="grid-main">
        <Card title={t("Users")}>
          <Table<User> rows={users.data} columns={[
            { key: "name", label: t("Name"), render: (u) => <><strong>{u.full_name}</strong><div className="muted small">{u.email}</div></> },
            { key: "role", label: t("Role"), render: (u) => <Badge value={u.role} tone="blue" /> },
            { key: "specialty", label: "Specialty", render: (u) => u.specialty ?? "—" },
            { key: "license", label: "License", render: (u) => u.license_number ?? "—" },
            { key: "active", label: t("Status"), render: (u) => isAdmin && u.id !== user?.id
              ? <button className="btn tiny" onClick={() => toggle(u)}>{u.is_active ? "active" : "inactive"}</button>
              : <Badge value={u.is_active ? "active" : "inactive"} tone={u.is_active ? "green" : "red"} /> },
          ]} />
        </Card>
        <Card title={t("Shifts")}>
          <Table<Shift> rows={shifts.data?.slice(0, 40)} columns={[
            { key: "who", label: t("Name"), render: (s) => byId[s.user_id] ?? s.user_id },
            { key: "start", label: "Start", render: (s) => fmtDateTime(s.start) },
            { key: "end", label: "End", render: (s) => new Date(s.end).toLocaleTimeString("sr-Latn-RS", { hour: "2-digit", minute: "2-digit" }) },
            { key: "location", label: "Location", render: (s) => s.location ?? "—" },
          ]} />
        </Card>
      </div>
      {creating && <NewUser roles={roles.data ?? []} onClose={() => { setCreating(false); users.reload(); }} />}
    </>
  );
}

function NewUser({ roles, onClose }: { roles: string[]; onClose: () => void }) {
  const [u, setU] = useState({ email: "", full_name: "", role: "doctor", specialty: "", license_number: "", password: "" });
  const [error, setError] = useState<string | null>(null);
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    try {
      await api.post("/api/staff/users", { ...u, specialty: u.specialty || null, license_number: u.license_number || null });
      onClose();
    } catch (err) {
      setError((err as Error).message);
    }
  };
  return (
    <Modal title="New user" onClose={onClose}>
      <form className="form-grid" onSubmit={submit}>
        <Field label="Full name *"><input required value={u.full_name} onChange={(e) => setU({ ...u, full_name: e.target.value })} /></Field>
        <Field label="Email *"><input type="email" required value={u.email} onChange={(e) => setU({ ...u, email: e.target.value })} /></Field>
        <Field label="Role"><select value={u.role} onChange={(e) => setU({ ...u, role: e.target.value })}>{roles.map((r) => <option key={r}>{r}</option>)}</select></Field>
        <Field label="Specialty"><input value={u.specialty} onChange={(e) => setU({ ...u, specialty: e.target.value })} /></Field>
        <Field label="License no."><input value={u.license_number} onChange={(e) => setU({ ...u, license_number: e.target.value })} /></Field>
        <Field label="Initial password * (min 8)"><input type="password" minLength={8} required value={u.password} onChange={(e) => setU({ ...u, password: e.target.value })} /></Field>
        <div className="span row gap"><button className="btn primary">Create</button><ErrorNote error={error} /></div>
      </form>
    </Modal>
  );
}
