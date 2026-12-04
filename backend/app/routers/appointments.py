"""Scheduling: appointments, calendar, check-in, conflict detection."""
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import APPOINTMENT_STATUSES, Appointment, Patient, User
from ..schemas import AppointmentCreate, AppointmentOut, AppointmentUpdate
from ..security import audit, get_current_user, require_roles
from ..utils import full_name, get_or_404

router = APIRouter(prefix="/api/appointments", tags=["appointments"])

WRITE_ROLES = ("doctor", "nurse", "receptionist", "manager")


def to_out(a: Appointment) -> AppointmentOut:
    out = AppointmentOut.model_validate(a)
    out.patient_name = full_name(a.patient)
    out.doctor_name = full_name(a.doctor)
    return out


def _check_conflict(db: Session, doctor_id: int, start: datetime, end: datetime, exclude_id: int | None = None):
    stmt = select(Appointment).where(
        and_(
            Appointment.doctor_id == doctor_id,
            Appointment.status.notin_(("cancelled", "no_show")),
            Appointment.start_time < end,
            Appointment.end_time > start,
        )
    )
    if exclude_id:
        stmt = stmt.where(Appointment.id != exclude_id)
    clash = db.scalars(stmt).first()
    if clash:
        raise HTTPException(409, f"Doctor already booked {clash.start_time:%Y-%m-%d %H:%M}-{clash.end_time:%H:%M}")


@router.get("", response_model=list[AppointmentOut])
def list_appointments(
    start: datetime | None = None,
    end: datetime | None = None,
    doctor_id: int | None = None,
    patient_id: int | None = None,
    status: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    stmt = select(Appointment).order_by(Appointment.start_time)
    if start:
        stmt = stmt.where(Appointment.start_time >= start)
    if end:
        stmt = stmt.where(Appointment.start_time < end)
    if doctor_id:
        stmt = stmt.where(Appointment.doctor_id == doctor_id)
    if patient_id:
        stmt = stmt.where(Appointment.patient_id == patient_id)
    if status:
        stmt = stmt.where(Appointment.status == status)
    return [to_out(a) for a in db.scalars(stmt.limit(1000))]


def book_appointment(db: Session, data: AppointmentCreate) -> Appointment:
    """Validate and add an appointment (no commit), shared by the API and the scheduling agent."""
    get_or_404(db, Patient, data.patient_id)
    doctor = get_or_404(db, User, data.doctor_id)
    if doctor.role != "doctor":
        raise HTTPException(422, "Selected user is not a doctor")
    end = data.start_time + timedelta(minutes=data.duration_minutes)
    _check_conflict(db, data.doctor_id, data.start_time, end)
    appt = Appointment(**data.model_dump(exclude={"duration_minutes"}), end_time=end)
    db.add(appt)
    db.flush()
    return appt


@router.post("", response_model=AppointmentOut, status_code=201)
def create_appointment(data: AppointmentCreate, request: Request, db: Session = Depends(get_db),
                       user: User = Depends(require_roles(*WRITE_ROLES))):
    appt = book_appointment(db, data)
    audit(db, user, "create", "appointment", appt.id, request=request)
    db.commit()
    db.refresh(appt)
    return to_out(appt)


@router.patch("/{appt_id}", response_model=AppointmentOut)
def update_appointment(appt_id: int, data: AppointmentUpdate, request: Request, db: Session = Depends(get_db),
                       user: User = Depends(require_roles(*WRITE_ROLES))):
    appt = get_or_404(db, Appointment, appt_id)
    changes = data.model_dump(exclude_unset=True)
    if "status" in changes and changes["status"] not in APPOINTMENT_STATUSES:
        raise HTTPException(422, f"Invalid status. Allowed: {', '.join(APPOINTMENT_STATUSES)}")
    duration = changes.pop("duration_minutes", None)
    new_start = changes.pop("start_time", None)
    if new_start or duration:
        start = new_start or appt.start_time
        minutes = duration or int((appt.end_time - appt.start_time).total_seconds() // 60)
        end = start + timedelta(minutes=minutes)
        _check_conflict(db, appt.doctor_id, start, end, exclude_id=appt.id)
        appt.start_time, appt.end_time = start, end
    for k, v in changes.items():
        setattr(appt, k, v)
    audit(db, user, "update", "appointment", appt.id, details=",".join(data.model_dump(exclude_unset=True)), request=request)
    db.commit()
    return to_out(appt)


@router.delete("/{appt_id}", status_code=204)
def cancel_appointment(appt_id: int, db: Session = Depends(get_db), user: User = Depends(require_roles(*WRITE_ROLES))):
    appt = get_or_404(db, Appointment, appt_id)
    appt.status = "cancelled"
    audit(db, user, "cancel", "appointment", appt.id)
    db.commit()
