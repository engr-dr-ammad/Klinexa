const TOKEN_KEY = "klinexa_token";

export function getToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setToken(token: string | null) {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  } catch {
    /* storage unavailable */
  }
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(method: string, path: string, body?: unknown, params?: Record<string, unknown>): Promise<T> {
  const url = new URL(path, window.location.origin);
  if (params) {
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") url.searchParams.set(k, String(v));
    });
  }
  const headers: Record<string, string> = {};
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  let payload: BodyInit | undefined;
  if (body instanceof URLSearchParams) {
    payload = body;
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }
  const res = await fetch(url.toString().replace(window.location.origin, ""), { method, headers, body: payload });
  if (res.status === 401 && !path.endsWith("/login")) {
    setToken(null);
    window.dispatchEvent(new Event("klinexa:logout"));
  }
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = Array.isArray(data.detail)
      ? data.detail.map((d: { loc?: string[]; msg: string }) => `${(d.loc ?? []).slice(-1)[0] ?? ""}: ${d.msg}`).join("; ")
      : data.detail;
    throw new ApiError(res.status, detail || res.statusText);
  }
  return data as T;
}

export const api = {
  get: <T>(path: string, params?: Record<string, unknown>) => request<T>("GET", path, undefined, params),
  post: <T>(path: string, body?: unknown) => request<T>("POST", path, body ?? {}),
  patch: <T>(path: string, body: unknown) => request<T>("PATCH", path, body),
  del: <T>(path: string) => request<T>("DELETE", path),
  login: (email: string, password: string) =>
    request<{ access_token: string; user: User }>("POST", "/api/auth/login", new URLSearchParams({ username: email, password })),
};

// ---------------------------------------------------------------- types
export interface User {
  id: number;
  email: string;
  full_name: string;
  role: string;
  specialty?: string | null;
  language: string;
  department_id?: number | null;
  phone?: string | null;
  license_number?: string | null;
  is_active: boolean;
}

export interface Patient {
  id: number;
  mrn: string;
  first_name: string;
  last_name: string;
  date_of_birth?: string | null;
  age?: number | null;
  sex?: string | null;
  national_id?: string | null;
  insurance_provider?: string | null;
  insurance_number?: string | null;
  phone?: string | null;
  email?: string | null;
  address?: string | null;
  city?: string | null;
  country?: string;
  blood_type?: string | null;
  allergies?: string | null;
  chronic_conditions?: string | null;
  current_medications?: string | null;
  emergency_contact?: string | null;
  preferred_language: string;
  preferred_channel: string;
  gdpr_consent: boolean;
  marketing_consent: boolean;
  is_anonymized: boolean;
}

export interface Appointment {
  id: number;
  patient_id: number;
  doctor_id: number;
  start_time: string;
  end_time: string;
  type: string;
  channel: string;
  status: string;
  reason?: string | null;
  patient_name?: string;
  doctor_name?: string;
}

export interface Diagnosis {
  id: number;
  icd10_code: string;
  description: string;
  is_primary: boolean;
}

export interface Prescription {
  id: number;
  patient_id: number;
  encounter_id?: number | null;
  drug_name: string;
  medication_id?: number | null;
  dosage?: string | null;
  frequency?: string | null;
  duration_days?: number | null;
  quantity: number;
  instructions?: string | null;
  status: string;
  created_at: string;
}

export interface Encounter {
  id: number;
  patient_id: number;
  doctor_id: number;
  encounter_type: string;
  date: string;
  chief_complaint?: string | null;
  subjective?: string | null;
  objective?: string | null;
  assessment?: string | null;
  plan?: string | null;
  vitals?: Record<string, number> | null;
  status: string;
  diagnoses: Diagnosis[];
  prescriptions: Prescription[];
  patient_name?: string;
  doctor_name?: string;
}

export interface LabTest {
  id: number;
  code: string;
  name: string;
  unit?: string | null;
  ref_low?: number | null;
  ref_high?: number | null;
  price: number;
}

export interface LabResult {
  id: number;
  test_id: number;
  value?: number | null;
  value_text?: string | null;
  flag?: string | null;
  test_name?: string;
  unit?: string | null;
  ref_low?: number | null;
  ref_high?: number | null;
}

export interface LabOrder {
  id: number;
  patient_id: number;
  priority: string;
  status: string;
  created_at: string;
  results: LabResult[];
  patient_name?: string;
  clinical_notes?: string | null;
}

export interface Medication {
  id: number;
  name: string;
  generic_name?: string | null;
  atc_code?: string | null;
  form?: string | null;
  strength?: string | null;
  unit_price: number;
  stock_quantity: number;
  reorder_level: number;
  supplier?: string | null;
}

export interface InvoiceItem {
  id: number;
  code?: string | null;
  description: string;
  quantity: number;
  unit_price: number;
  total: number;
}

export interface Invoice {
  id: number;
  number: string;
  patient_id: number;
  payer: string;
  status: string;
  currency: string;
  subtotal: number;
  tax: number;
  total: number;
  amount_paid: number;
  issued_at?: string | null;
  due_date?: string | null;
  created_at: string;
  items: InvoiceItem[];
  payments: { id: number; amount: number; method: string; paid_at: string }[];
  patient_name?: string;
}

export interface AgentInput {
  name: string;
  label: string;
  type: string;
  options?: string[];
  required?: boolean;
}

export interface AgentMeta {
  name: string;
  title: string;
  description: string;
  category: string;
  inputs: AgentInput[];
  allowed: boolean;
}

export interface ProposedAction {
  type: string;
  label: string;
  data: Record<string, unknown>;
}

export interface AgentRun {
  id: number;
  agent: string;
  input: Record<string, unknown>;
  output: Record<string, unknown> & { proposed_actions?: ProposedAction[]; executed_actions?: unknown[] };
  summary: string;
  provider: string;
  status: string;
  duration_ms: number;
  created_at: string;
}
