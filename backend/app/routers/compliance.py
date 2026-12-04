"""GDPR / Serbian ZZPL compliance: audit trail, data-subject requests, export, anonymisation."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import (
    Appointment,
    AuditLog,
    Communication,
    DataRequest,
    Encounter,
    Invoice,
    LabOrder,
    Patient,
    Prescription,
    User,
    local_now,
)
from ..schemas import AuditOut, DataRequestIn, DataRequestOut
from ..security import audit, require_roles
from ..utils import get_or_404, patient_out

router = APIRouter(prefix="/api/compliance", tags=["compliance"])
DPO = ("manager",)  # admins + managers act as data-protection officers


@router.get("/audit", response_model=list[AuditOut])
def audit_log(entity: str | None = None, entity_id: str | None = None, user_id: int | None = None,
              limit: int = 200, db: Session = Depends(get_db), _: User = Depends(require_roles(*DPO))):
    stmt = select(AuditLog).order_by(AuditLog.timestamp.desc())
    if entity:
        stmt = stmt.where(AuditLog.entity == entity)
    if entity_id:
        stmt = stmt.where(AuditLog.entity_id == entity_id)
    if user_id:
        stmt = stmt.where(AuditLog.user_id == user_id)
    return db.scalars(stmt.limit(min(limit, 1000))).all()


@router.get("/requests", response_model=list[DataRequestOut])
def list_requests(db: Session = Depends(get_db), _: User = Depends(require_roles(*DPO))):
    return db.scalars(select(DataRequest).order_by(DataRequest.created_at.desc())).all()


@router.post("/requests", response_model=DataRequestOut, status_code=201)
def create_request(data: DataRequestIn, db: Session = Depends(get_db), user: User = Depends(require_roles(*DPO, "receptionist"))):
    if data.request_type not in ("access", "erasure", "portability", "rectification"):
        raise HTTPException(422, "Invalid request type")
    get_or_404(db, Patient, data.patient_id)
    req = DataRequest(**data.model_dump())
    db.add(req)
    db.flush()
    audit(db, user, "create", "data_request", req.id)
    db.commit()
    return req


def build_export(db: Session, patient: Patient) -> dict:
    pid = patient.id

    def rows(model, *cols):
        return [{c: getattr(r, c) for c in cols} for r in db.scalars(select(model).where(model.patient_id == pid))]

    return {
        "patient": patient_out(patient),
        "appointments": rows(Appointment, "id", "start_time", "type", "status", "reason"),
        "encounters": [
            {"id": e.id, "date": e.date, "chief_complaint": e.chief_complaint, "assessment": e.assessment,
             "plan": e.plan, "vitals": e.vitals,
             "diagnoses": [{"code": d.icd10_code, "description": d.description} for d in e.diagnoses]}
            for e in db.scalars(select(Encounter).where(Encounter.patient_id == pid))
        ],
        "prescriptions": rows(Prescription, "id", "drug_name", "dosage", "frequency", "status", "created_at"),
        "lab_orders": [
            {"id": o.id, "date": o.created_at, "status": o.status,
             "results": [{"test": r.test.name, "value": r.value, "unit": r.test.unit, "flag": r.flag} for r in o.results]}
            for o in db.scalars(select(LabOrder).where(LabOrder.patient_id == pid))
        ],
        "invoices": rows(Invoice, "id", "number", "total", "currency", "status"),
        "communications": rows(Communication, "id", "channel", "body", "created_at"),
        "exported_at": local_now(),
        "format": "Klinexa patient export v1 (GDPR Art. 15/20)",
    }


@router.get("/patients/{patient_id}/export")
def export_patient(patient_id: int, db: Session = Depends(get_db), user: User = Depends(require_roles(*DPO))):
    patient = get_or_404(db, Patient, patient_id)
    data = build_export(db, patient)
    audit(db, user, "export", "patient", patient_id)
    db.commit()
    return data


@router.post("/patients/{patient_id}/anonymize")
def anonymize_patient(patient_id: int, db: Session = Depends(get_db), user: User = Depends(require_roles(*DPO))):
    """Right to erasure. Identifying data is removed; clinical/financial records are kept
    pseudonymised because medical-record retention laws override erasure for those."""
    patient = get_or_404(db, Patient, patient_id)
    if patient.is_anonymized:
        raise HTTPException(409, "Already anonymised")
    patient.first_name, patient.last_name = "Anonymized", f"#{patient.id}"
    for field in ("national_id", "insurance_number", "phone", "email", "address", "emergency_contact", "date_of_birth"):
        setattr(patient, field, None)
    patient.gdpr_consent = patient.marketing_consent = False
    patient.is_anonymized = True
    for comm in db.scalars(select(Communication).where(Communication.patient_id == patient_id)):
        comm.body = "[redacted]"
    for req in db.scalars(select(DataRequest).where(DataRequest.patient_id == patient_id,
                                                     DataRequest.request_type == "erasure",
                                                     DataRequest.status == "open")):
        req.status, req.completed_at = "completed", local_now()
    audit(db, user, "anonymize", "patient", patient_id)
    db.commit()
    return {"status": "anonymized", "patient_id": patient_id}
