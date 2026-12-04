"""Pydantic request/response schemas."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------- auth & staff
class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: "UserOut"


class UserBase(BaseModel):
    email: EmailStr
    full_name: str
    role: str = "doctor"
    specialty: str | None = None
    license_number: str | None = None
    phone: str | None = None
    language: str = "en"
    department_id: int | None = None


class UserCreate(UserBase):
    password: str = Field(min_length=8)


class UserUpdate(BaseModel):
    full_name: str | None = None
    role: str | None = None
    specialty: str | None = None
    license_number: str | None = None
    phone: str | None = None
    language: str | None = None
    department_id: int | None = None
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=8)


class UserOut(ORM, UserBase):
    id: int
    is_active: bool
    created_at: datetime


class DepartmentIn(BaseModel):
    name: str
    code: str


class DepartmentOut(ORM, DepartmentIn):
    id: int


class ShiftIn(BaseModel):
    user_id: int
    start: datetime
    end: datetime
    location: str | None = None
    notes: str | None = None


class ShiftOut(ORM, ShiftIn):
    id: int


# ---------------------------------------------------------------- patients
class PatientBase(BaseModel):
    first_name: str
    last_name: str
    date_of_birth: date | None = None
    sex: str | None = None
    national_id: str | None = None
    insurance_provider: str | None = None
    insurance_number: str | None = None
    phone: str | None = None
    email: EmailStr | None = None
    address: str | None = None
    city: str | None = None
    country: str = "Serbia"
    blood_type: str | None = None
    allergies: str | None = None
    chronic_conditions: str | None = None
    current_medications: str | None = None
    emergency_contact: str | None = None
    preferred_language: str = "sr-Latn"
    preferred_channel: str = "sms"
    gdpr_consent: bool = False
    marketing_consent: bool = False


class PatientCreate(PatientBase):
    pass


class PatientUpdate(BaseModel):
    first_name: str | None = None
    last_name: str | None = None
    date_of_birth: date | None = None
    sex: str | None = None
    national_id: str | None = None
    insurance_provider: str | None = None
    insurance_number: str | None = None
    phone: str | None = None
    email: EmailStr | None = None
    address: str | None = None
    city: str | None = None
    country: str | None = None
    blood_type: str | None = None
    allergies: str | None = None
    chronic_conditions: str | None = None
    current_medications: str | None = None
    emergency_contact: str | None = None
    preferred_language: str | None = None
    preferred_channel: str | None = None
    gdpr_consent: bool | None = None
    marketing_consent: bool | None = None


class PatientOut(ORM, PatientBase):
    id: int
    mrn: str
    consent_date: datetime | None = None
    is_anonymized: bool
    created_at: datetime
    age: int | None = None


# ---------------------------------------------------------------- scheduling
class AppointmentCreate(BaseModel):
    patient_id: int
    doctor_id: int
    start_time: datetime
    duration_minutes: int = Field(default=30, ge=5, le=480)
    type: str = "consultation"
    channel: str = "in_person"
    reason: str | None = None
    notes: str | None = None


class AppointmentUpdate(BaseModel):
    start_time: datetime | None = None
    duration_minutes: int | None = Field(default=None, ge=5, le=480)
    status: str | None = None
    type: str | None = None
    channel: str | None = None
    reason: str | None = None
    notes: str | None = None


class AppointmentOut(ORM):
    id: int
    patient_id: int
    doctor_id: int
    start_time: datetime
    end_time: datetime
    type: str
    channel: str
    status: str
    reason: str | None
    notes: str | None
    patient_name: str | None = None
    doctor_name: str | None = None


# ---------------------------------------------------------------- clinical
class DiagnosisIn(BaseModel):
    icd10_code: str
    description: str
    is_primary: bool = False


class DiagnosisOut(ORM, DiagnosisIn):
    id: int


class PrescriptionIn(BaseModel):
    drug_name: str
    medication_id: int | None = None
    dosage: str | None = None
    frequency: str | None = None
    duration_days: int | None = None
    quantity: int = 1
    instructions: str | None = None


class PrescriptionOut(ORM, PrescriptionIn):
    id: int
    patient_id: int
    encounter_id: int | None
    status: str
    created_at: datetime


class EncounterCreate(BaseModel):
    patient_id: int
    appointment_id: int | None = None
    encounter_type: str = "consultation"
    chief_complaint: str | None = None
    subjective: str | None = None
    objective: str | None = None
    assessment: str | None = None
    plan: str | None = None
    vitals: dict[str, Any] | None = None


class EncounterUpdate(BaseModel):
    chief_complaint: str | None = None
    subjective: str | None = None
    objective: str | None = None
    assessment: str | None = None
    plan: str | None = None
    vitals: dict[str, Any] | None = None


class EncounterOut(ORM):
    id: int
    patient_id: int
    doctor_id: int
    appointment_id: int | None
    encounter_type: str
    date: datetime
    chief_complaint: str | None
    subjective: str | None
    objective: str | None
    assessment: str | None
    plan: str | None
    vitals: dict[str, Any] | None
    status: str
    signed_at: datetime | None
    diagnoses: list[DiagnosisOut] = []
    prescriptions: list[PrescriptionOut] = []
    patient_name: str | None = None
    doctor_name: str | None = None


# ---------------------------------------------------------------- laboratory
class LabTestIn(BaseModel):
    code: str
    name: str
    loinc: str | None = None
    unit: str | None = None
    ref_low: float | None = None
    ref_high: float | None = None
    critical_low: float | None = None
    critical_high: float | None = None
    price: float = 0


class LabTestOut(ORM, LabTestIn):
    id: int


class LabOrderCreate(BaseModel):
    patient_id: int
    encounter_id: int | None = None
    test_ids: list[int] = Field(min_length=1)
    priority: str = "routine"
    clinical_notes: str | None = None


class LabResultIn(BaseModel):
    test_id: int
    value: float | None = None
    value_text: str | None = None


class LabResultOut(ORM):
    id: int
    test_id: int
    value: float | None
    value_text: str | None
    flag: str | None
    resulted_at: datetime | None
    test_name: str | None = None
    unit: str | None = None
    ref_low: float | None = None
    ref_high: float | None = None


class LabOrderOut(ORM):
    id: int
    patient_id: int
    encounter_id: int | None
    ordered_by: int
    priority: str
    status: str
    clinical_notes: str | None
    created_at: datetime
    results: list[LabResultOut] = []
    patient_name: str | None = None


# ---------------------------------------------------------------- pharmacy
class MedicationIn(BaseModel):
    name: str
    generic_name: str | None = None
    atc_code: str | None = None
    form: str | None = None
    strength: str | None = None
    unit_price: float = 0
    reorder_level: int = 20
    supplier: str | None = None


class MedicationUpdate(BaseModel):
    name: str | None = None
    generic_name: str | None = None
    atc_code: str | None = None
    form: str | None = None
    strength: str | None = None
    unit_price: float | None = None
    reorder_level: int | None = None
    supplier: str | None = None


class MedicationOut(ORM, MedicationIn):
    id: int
    stock_quantity: int


class BatchIn(BaseModel):
    batch_number: str
    quantity: int = Field(gt=0)
    expiry_date: date


class BatchOut(ORM, BatchIn):
    id: int
    medication_id: int
    received_at: datetime


class StockAdjust(BaseModel):
    quantity: int
    reason: str = "adjust"


# ---------------------------------------------------------------- billing
class ServiceIn(BaseModel):
    code: str
    name: str
    category: str = "consultation"
    price: float = 0


class ServiceOut(ORM, ServiceIn):
    id: int


class InvoiceItemIn(BaseModel):
    description: str
    code: str | None = None
    quantity: float = 1
    unit_price: float = 0


class InvoiceItemOut(ORM, InvoiceItemIn):
    id: int
    total: float


class InvoiceCreate(BaseModel):
    patient_id: int
    encounter_id: int | None = None
    payer: str = "self"
    currency: str | None = None
    notes: str | None = None
    due_date: date | None = None
    items: list[InvoiceItemIn] = []


class PaymentIn(BaseModel):
    amount: float = Field(gt=0)
    method: str = "card"
    reference: str | None = None


class PaymentOut(ORM, PaymentIn):
    id: int
    paid_at: datetime


class InvoiceOut(ORM):
    id: int
    number: str
    patient_id: int
    encounter_id: int | None
    payer: str
    status: str
    currency: str
    subtotal: float
    tax: float
    total: float
    amount_paid: float
    notes: str | None
    issued_at: datetime | None
    due_date: date | None
    created_at: datetime
    items: list[InvoiceItemOut] = []
    payments: list[PaymentOut] = []
    patient_name: str | None = None


# ---------------------------------------------------------------- CRM
class CommunicationIn(BaseModel):
    patient_id: int | None = None
    channel: str = "sms"
    direction: str = "outbound"
    subject: str | None = None
    body: str
    status: str = "draft"


class CommunicationOut(ORM, CommunicationIn):
    id: int
    source: str
    created_by: int | None
    created_at: datetime
    sent_at: datetime | None


class TaskIn(BaseModel):
    title: str
    description: str | None = None
    patient_id: int | None = None
    assigned_to: int | None = None
    due_date: date | None = None
    priority: str = "normal"
    status: str = "open"


class TaskUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    assigned_to: int | None = None
    due_date: date | None = None
    priority: str | None = None
    status: str | None = None


class TaskOut(ORM, TaskIn):
    id: int
    source: str
    created_at: datetime


class CampaignIn(BaseModel):
    name: str
    channel: str = "sms"
    segment: dict[str, Any] | None = None
    message: str


class CampaignOut(ORM, CampaignIn):
    id: int
    status: str
    recipients: int
    created_at: datetime


# ---------------------------------------------------------------- compliance & AI
class AuditOut(ORM):
    id: int
    user_id: int | None
    action: str
    entity: str
    entity_id: str | None
    details: str | None
    ip: str | None
    timestamp: datetime


class DataRequestIn(BaseModel):
    patient_id: int
    request_type: str
    notes: str | None = None


class DataRequestOut(ORM, DataRequestIn):
    id: int
    status: str
    created_at: datetime
    completed_at: datetime | None


class AgentRunIn(BaseModel):
    input: dict[str, Any] = {}


class AgentRunOut(ORM):
    id: int
    agent: str
    user_id: int | None
    input: dict[str, Any] | None
    output: dict[str, Any] | None
    summary: str | None
    provider: str
    status: str
    reviewed_by: int | None
    reviewed_at: datetime | None
    duration_ms: int
    created_at: datetime


class CopilotIn(BaseModel):
    message: str
    language: str = "en"


Token.model_rebuild()
