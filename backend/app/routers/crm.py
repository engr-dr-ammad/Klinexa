"""Patient CRM: communications, tasks, segmented campaigns (consent-aware)."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Campaign, Communication, Patient, Task, User, local_now
from ..schemas import CampaignIn, CampaignOut, CommunicationIn, CommunicationOut, TaskIn, TaskOut, TaskUpdate
from ..security import audit, get_current_user
from ..utils import age_of, get_or_404

router = APIRouter(prefix="/api/crm", tags=["crm"])


@router.get("/communications", response_model=list[CommunicationOut])
def list_communications(patient_id: int | None = None, status: str | None = None, db: Session = Depends(get_db),
                        _: User = Depends(get_current_user)):
    stmt = select(Communication).order_by(Communication.created_at.desc())
    if patient_id:
        stmt = stmt.where(Communication.patient_id == patient_id)
    if status:
        stmt = stmt.where(Communication.status == status)
    return db.scalars(stmt.limit(500)).all()


@router.post("/communications", response_model=CommunicationOut, status_code=201)
def create_communication(data: CommunicationIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    comm = Communication(**data.model_dump(), created_by=user.id)
    if comm.status == "sent":
        comm.sent_at = local_now()
    db.add(comm)
    db.flush()
    audit(db, user, "create", "communication", comm.id)
    db.commit()
    return comm


@router.post("/communications/{comm_id}/send", response_model=CommunicationOut)
def send_communication(comm_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Marks as sent. Plug an SMS/e-mail/Viber gateway into this endpoint for real delivery."""
    comm = get_or_404(db, Communication, comm_id)
    if comm.status == "sent":
        raise HTTPException(409, "Already sent")
    comm.status, comm.sent_at = "sent", local_now()
    audit(db, user, "send", "communication", comm_id)
    db.commit()
    return comm


@router.get("/tasks", response_model=list[TaskOut])
def list_tasks(status: str | None = None, assigned_to: int | None = None, patient_id: int | None = None,
               db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    stmt = select(Task).order_by(Task.due_date.is_(None), Task.due_date, Task.id.desc())
    if status:
        stmt = stmt.where(Task.status == status)
    if assigned_to:
        stmt = stmt.where(Task.assigned_to == assigned_to)
    if patient_id:
        stmt = stmt.where(Task.patient_id == patient_id)
    return db.scalars(stmt.limit(500)).all()


@router.post("/tasks", response_model=TaskOut, status_code=201)
def create_task(data: TaskIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    task = Task(**data.model_dump())
    db.add(task)
    db.flush()
    audit(db, user, "create", "task", task.id)
    db.commit()
    return task


@router.patch("/tasks/{task_id}", response_model=TaskOut)
def update_task(task_id: int, data: TaskUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    task = get_or_404(db, Task, task_id)
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(task, k, v)
    audit(db, user, "update", "task", task_id)
    db.commit()
    return task


def segment_patients(db: Session, segment: dict | None, channel: str) -> list[Patient]:
    """Patients matching a segment who gave marketing consent and have contact details for the channel."""
    segment = segment or {}
    stmt = select(Patient).where(Patient.is_anonymized.is_(False), Patient.marketing_consent.is_(True))
    if segment.get("condition"):
        stmt = stmt.where(Patient.chronic_conditions.ilike(f"%{segment['condition']}%"))
    if segment.get("city"):
        stmt = stmt.where(Patient.city.ilike(segment["city"]))
    if segment.get("sex"):
        stmt = stmt.where(Patient.sex == segment["sex"])
    patients = []
    for p in db.scalars(stmt):
        age = age_of(p.date_of_birth)
        if segment.get("min_age") is not None and (age is None or age < int(segment["min_age"])):
            continue
        if segment.get("max_age") is not None and (age is None or age > int(segment["max_age"])):
            continue
        if channel == "email" and not p.email:
            continue
        if channel in ("sms", "viber") and not p.phone:
            continue
        patients.append(p)
    return patients


@router.get("/campaigns", response_model=list[CampaignOut])
def list_campaigns(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return db.scalars(select(Campaign).order_by(Campaign.created_at.desc())).all()


@router.post("/campaigns", response_model=CampaignOut, status_code=201)
def create_campaign(data: CampaignIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    camp = Campaign(**data.model_dump())
    camp.recipients = len(segment_patients(db, data.segment, data.channel))
    db.add(camp)
    db.flush()
    audit(db, user, "create", "campaign", camp.id)
    db.commit()
    return camp


@router.post("/campaigns/{camp_id}/send", response_model=CampaignOut)
def send_campaign(camp_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    camp = get_or_404(db, Campaign, camp_id)
    if camp.status == "sent":
        raise HTTPException(409, "Campaign already sent")
    patients = segment_patients(db, camp.segment, camp.channel)
    for p in patients:
        body = camp.message.replace("{first_name}", p.first_name).replace("{last_name}", p.last_name)
        db.add(Communication(patient_id=p.id, channel=camp.channel, body=body, status="queued",
                             created_by=user.id, source="campaign", subject=camp.name))
    camp.status, camp.recipients = "sent", len(patients)
    audit(db, user, "send", "campaign", camp_id, details=f"{len(patients)} recipients")
    db.commit()
    return camp
