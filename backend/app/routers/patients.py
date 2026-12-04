"""Patient master index (EHR demographics) and 360° timeline."""
from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import (
    Appointment,
    Communication,
    Encounter,
    Invoice,
    LabOrder,
    Patient,
    Prescription,
    User,
    local_now,
)
from ..schemas import PatientCreate, PatientUpdate
from ..security import audit, get_current_user, is_clinical_reader, require_roles
from ..utils import full_name, get_or_404, next_mrn, patient_out

router = APIRouter(prefix="/api/patients", tags=["patients"])


@router.get("")
def list_patients(
    q: str | None = Query(None, description="Search by name, MRN, phone, email or insurance number"),
    condition: str | None = None,
    limit: int = Query(100, le=500),
    offset: int = 0,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    stmt = select(Patient).where(Patient.is_anonymized.is_(False))
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Patient.first_name.ilike(like),
                Patient.last_name.ilike(like),
                (Patient.first_name + " " + Patient.last_name).ilike(like),
                Patient.mrn.ilike(like),
                Patient.phone.ilike(like),
                Patient.email.ilike(like),
                Patient.insurance_number.ilike(like),
            )
        )
    if condition:
        stmt = stmt.where(Patient.chronic_conditions.ilike(f"%{condition}%"))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(Patient.last_name, Patient.first_name).limit(limit).offset(offset)).all()
    return {"total": total, "items": [patient_out(p) for p in rows]}


@router.post("", status_code=201)
def create_patient(
    data: PatientCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("doctor", "nurse", "receptionist", "manager")),
):
    patient = Patient(**data.model_dump(), mrn=next_mrn(db))
    if data.gdpr_consent:
        patient.consent_date = local_now()
    db.add(patient)
    db.flush()
    audit(db, user, "create", "patient", patient.id, request=request)
    db.commit()
    return patient_out(patient)


@router.get("/{patient_id}")
def get_patient(patient_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    patient = get_or_404(db, Patient, patient_id)
    audit(db, user, "read", "patient", patient_id, request=request)
    db.commit()
    return patient_out(patient)


@router.patch("/{patient_id}")
def update_patient(
    patient_id: int,
    data: PatientUpdate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("doctor", "nurse", "receptionist", "manager")),
):
    patient = get_or_404(db, Patient, patient_id)
    changes = data.model_dump(exclude_unset=True)
    if changes.get("gdpr_consent") and not patient.gdpr_consent:
        patient.consent_date = local_now()
    for k, v in changes.items():
        setattr(patient, k, v)
    audit(db, user, "update", "patient", patient_id, details=",".join(changes), request=request)
    db.commit()
    return patient_out(patient)


@router.get("/{patient_id}/timeline")
def patient_timeline(patient_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Unified 360° view across all modules, newest first."""
    get_or_404(db, Patient, patient_id)
    events: list[dict] = []
    for a in db.scalars(select(Appointment).where(Appointment.patient_id == patient_id)):
        events.append({"kind": "appointment", "id": a.id, "date": a.start_time, "title": f"{a.type} ({a.status})",
                       "detail": a.reason, "by": full_name(a.doctor)})
    for e in db.scalars(select(Encounter).where(Encounter.patient_id == patient_id)):
        dx = ", ".join(f"{d.icd10_code} {d.description}" for d in e.diagnoses)
        events.append({"kind": "encounter", "id": e.id, "date": e.date, "title": e.chief_complaint or e.encounter_type,
                       "detail": dx or e.assessment, "by": full_name(e.doctor)})
    for o in db.scalars(select(LabOrder).where(LabOrder.patient_id == patient_id)):
        abnormal = [f"{r.test.name}: {r.value} {r.test.unit or ''} ({r.flag})" for r in o.results if r.flag not in (None, "N")]
        events.append({"kind": "lab", "id": o.id, "date": o.created_at, "title": f"Lab order #{o.id} ({o.status})",
                       "detail": "; ".join(abnormal) or None})
    for rx in db.scalars(select(Prescription).where(Prescription.patient_id == patient_id)):
        events.append({"kind": "prescription", "id": rx.id, "date": rx.created_at,
                       "title": f"{rx.drug_name} {rx.dosage or ''}".strip(), "detail": rx.frequency})
    for inv in db.scalars(select(Invoice).where(Invoice.patient_id == patient_id)):
        events.append({"kind": "invoice", "id": inv.id, "date": inv.created_at, "title": f"{inv.number} ({inv.status})",
                       "detail": f"{inv.total:.2f} {inv.currency}"})
    for c in db.scalars(select(Communication).where(Communication.patient_id == patient_id)):
        events.append({"kind": "communication", "id": c.id, "date": c.created_at, "title": f"{c.channel} {c.direction}",
                       "detail": c.body[:160]})
    if not is_clinical_reader(user):
        # administrative staff see that events happened, not their clinical content
        for ev in events:
            if ev["kind"] in ("encounter", "lab", "prescription"):
                ev["title"] = {"encounter": "Clinical encounter", "lab": "Laboratory order", "prescription": "Prescription"}[ev["kind"]]
                ev["detail"] = None
    events.sort(key=lambda ev: ev["date"], reverse=True)
    audit(db, user, "read", "patient_timeline", patient_id, request=request)
    db.commit()
    return events
