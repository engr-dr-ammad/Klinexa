"""Clinical documentation: encounters (SOAP), vitals, diagnoses, e-prescriptions."""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Appointment, Diagnosis, Encounter, Medication, Patient, Prescription, User, local_now
from ..schemas import (
    DiagnosisIn,
    EncounterCreate,
    EncounterOut,
    EncounterUpdate,
    PrescriptionIn,
    PrescriptionOut,
)
from ..security import CLINICAL, CLINICAL_READ, audit, require_roles
from ..utils import full_name, get_or_404

router = APIRouter(prefix="/api/encounters", tags=["clinical"])


def to_out(e: Encounter) -> EncounterOut:
    out = EncounterOut.model_validate(e)
    out.patient_name = full_name(e.patient)
    out.doctor_name = full_name(e.doctor)
    return out


def _editable(e: Encounter):
    if e.status == "signed":
        raise HTTPException(409, "Encounter is signed and locked. Create an addendum encounter instead.")


@router.get("", response_model=list[EncounterOut])
def list_encounters(patient_id: int | None = None, doctor_id: int | None = None, status: str | None = None,
                    db: Session = Depends(get_db), _: User = Depends(require_roles(*CLINICAL_READ))):
    stmt = select(Encounter).order_by(Encounter.date.desc())
    if patient_id:
        stmt = stmt.where(Encounter.patient_id == patient_id)
    if doctor_id:
        stmt = stmt.where(Encounter.doctor_id == doctor_id)
    if status:
        stmt = stmt.where(Encounter.status == status)
    return [to_out(e) for e in db.scalars(stmt.limit(500))]


@router.post("", response_model=EncounterOut, status_code=201)
def create_encounter(data: EncounterCreate, request: Request, db: Session = Depends(get_db),
                     user: User = Depends(require_roles(*CLINICAL))):
    get_or_404(db, Patient, data.patient_id)
    enc = Encounter(**data.model_dump(), doctor_id=user.id)
    if data.appointment_id:
        appt = get_or_404(db, Appointment, data.appointment_id)
        appt.status = "in_progress"
    db.add(enc)
    db.flush()
    audit(db, user, "create", "encounter", enc.id, request=request)
    db.commit()
    db.refresh(enc)
    return to_out(enc)


@router.get("/{enc_id}", response_model=EncounterOut)
def get_encounter(enc_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(require_roles(*CLINICAL_READ))):
    enc = get_or_404(db, Encounter, enc_id)
    audit(db, user, "read", "encounter", enc_id, request=request)
    db.commit()
    return to_out(enc)


@router.patch("/{enc_id}", response_model=EncounterOut)
def update_encounter(enc_id: int, data: EncounterUpdate, db: Session = Depends(get_db),
                     user: User = Depends(require_roles(*CLINICAL))):
    enc = get_or_404(db, Encounter, enc_id)
    _editable(enc)
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(enc, k, v)
    audit(db, user, "update", "encounter", enc_id)
    db.commit()
    return to_out(enc)


@router.post("/{enc_id}/sign", response_model=EncounterOut)
def sign_encounter(enc_id: int, db: Session = Depends(get_db), user: User = Depends(require_roles("doctor"))):
    enc = get_or_404(db, Encounter, enc_id)
    _editable(enc)
    enc.status = "signed"
    enc.signed_at = local_now()
    if enc.appointment_id:
        appt = db.get(Appointment, enc.appointment_id)
        if appt:
            appt.status = "completed"
    audit(db, user, "sign", "encounter", enc_id)
    db.commit()
    return to_out(enc)


@router.post("/{enc_id}/diagnoses", response_model=EncounterOut, status_code=201)
def add_diagnosis(enc_id: int, data: DiagnosisIn, db: Session = Depends(get_db),
                  user: User = Depends(require_roles(*CLINICAL))):
    enc = get_or_404(db, Encounter, enc_id)
    _editable(enc)
    if data.is_primary:
        for d in enc.diagnoses:
            d.is_primary = False
    enc.diagnoses.append(
        Diagnosis(icd10_code=data.icd10_code.upper(), description=data.description, is_primary=data.is_primary)
    )
    audit(db, user, "create", "diagnosis", enc_id, details=data.icd10_code)
    db.commit()
    return to_out(enc)


@router.delete("/{enc_id}/diagnoses/{dx_id}", response_model=EncounterOut)
def remove_diagnosis(enc_id: int, dx_id: int, db: Session = Depends(get_db),
                     user: User = Depends(require_roles(*CLINICAL))):
    enc = get_or_404(db, Encounter, enc_id)
    _editable(enc)
    dx = get_or_404(db, Diagnosis, dx_id)
    if dx.encounter_id != enc_id:
        raise HTTPException(404, "Diagnosis not in this encounter")
    db.delete(dx)
    audit(db, user, "delete", "diagnosis", dx_id)
    db.commit()
    db.refresh(enc)
    return to_out(enc)


@router.post("/{enc_id}/prescriptions", response_model=PrescriptionOut, status_code=201)
def add_prescription(enc_id: int, data: PrescriptionIn, db: Session = Depends(get_db),
                     user: User = Depends(require_roles("doctor"))):
    enc = get_or_404(db, Encounter, enc_id)
    _editable(enc)
    if data.medication_id:
        get_or_404(db, Medication, data.medication_id)
    rx = Prescription(**data.model_dump(), encounter_id=enc.id, patient_id=enc.patient_id, prescriber_id=user.id)
    db.add(rx)
    db.flush()
    audit(db, user, "create", "prescription", rx.id, details=data.drug_name)
    db.commit()
    return rx


@router.get("/prescriptions/all", response_model=list[PrescriptionOut])
def list_prescriptions(patient_id: int | None = None, status: str | None = None, db: Session = Depends(get_db),
                       _: User = Depends(require_roles(*CLINICAL_READ))):
    stmt = select(Prescription).order_by(Prescription.created_at.desc())
    if patient_id:
        stmt = stmt.where(Prescription.patient_id == patient_id)
    if status:
        stmt = stmt.where(Prescription.status == status)
    return db.scalars(stmt.limit(500)).all()
