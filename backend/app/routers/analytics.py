"""Executive & operational dashboard KPIs."""
from collections import Counter
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import (
    AgentRun,
    Appointment,
    Diagnosis,
    Encounter,
    Invoice,
    LabOrder,
    LabResult,
    Medication,
    Patient,
    Payment,
    Task,
    User,
)
from ..security import get_current_user

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    now = datetime.now()
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    tomorrow = today + timedelta(days=1)
    month_start = today.replace(day=1)
    since_30 = today - timedelta(days=30)

    todays = db.scalars(select(Appointment).where(Appointment.start_time >= today, Appointment.start_time < tomorrow)).all()
    status_counts = Counter(a.status for a in todays)
    recent = db.scalars(select(Appointment).where(Appointment.start_time >= since_30, Appointment.start_time < today)).all()
    no_shows = sum(1 for a in recent if a.status == "no_show")
    revenue_month = db.scalar(select(func.coalesce(func.sum(Payment.amount), 0)).where(Payment.paid_at >= month_start))
    outstanding = db.scalar(
        select(func.coalesce(func.sum(Invoice.total - Invoice.amount_paid), 0)).where(
            Invoice.status.in_(("issued", "partially_paid"))
        )
    )

    # revenue per day for the last 14 days
    payments = db.scalars(select(Payment).where(Payment.paid_at >= today - timedelta(days=13))).all()
    per_day = {(today - timedelta(days=i)).date().isoformat(): 0.0 for i in range(13, -1, -1)}
    for p in payments:
        key = p.paid_at.date().isoformat()
        if key in per_day:
            per_day[key] += p.amount

    # appointments per day for the next 7 days
    upcoming = db.scalars(select(Appointment).where(Appointment.start_time >= today,
                                                    Appointment.start_time < today + timedelta(days=7))).all()
    load = {(today + timedelta(days=i)).date().isoformat(): 0 for i in range(7)}
    for a in upcoming:
        if a.status != "cancelled":
            load[a.start_time.date().isoformat()] = load.get(a.start_time.date().isoformat(), 0) + 1

    top_dx = db.execute(
        select(Diagnosis.icd10_code, Diagnosis.description, func.count(Diagnosis.id).label("n"))
        .join(Encounter, Encounter.id == Diagnosis.encounter_id)
        .where(Encounter.date >= today - timedelta(days=90))
        .group_by(Diagnosis.icd10_code, Diagnosis.description)
        .order_by(func.count(Diagnosis.id).desc())
        .limit(5)
    ).all()

    critical_labs = db.scalar(
        select(func.count(LabResult.id)).join(LabOrder).where(LabResult.flag.in_(("LL", "HH")), LabOrder.status != "verified")
    )

    return {
        "patients_total": db.scalar(select(func.count(Patient.id)).where(Patient.is_anonymized.is_(False))),
        "patients_new_30d": db.scalar(select(func.count(Patient.id)).where(Patient.created_at >= since_30)),
        "appointments_today": len(todays),
        "appointments_today_by_status": dict(status_counts),
        "no_show_rate_30d": round(no_shows / len(recent), 3) if recent else 0,
        "encounters_open": db.scalar(select(func.count(Encounter.id)).where(Encounter.status == "open")),
        "labs_pending": db.scalar(select(func.count(LabOrder.id)).where(LabOrder.status.in_(("ordered", "collected")))),
        "labs_critical_unverified": critical_labs,
        "low_stock_items": db.scalar(select(func.count(Medication.id)).where(Medication.stock_quantity <= Medication.reorder_level)),
        "revenue_month": round(revenue_month or 0, 2),
        "outstanding_receivables": round(outstanding or 0, 2),
        "open_tasks": db.scalar(select(func.count(Task.id)).where(Task.status != "done")),
        "agent_runs_30d": db.scalar(select(func.count(AgentRun.id)).where(AgentRun.created_at >= since_30)),
        "agent_pending_review": db.scalar(select(func.count(AgentRun.id)).where(AgentRun.status == "pending_review")),
        "revenue_by_day": [{"date": d, "amount": round(v, 2)} for d, v in per_day.items()],
        "appointments_next_7d": [{"date": d, "count": c} for d, c in load.items()],
        "top_diagnoses_90d": [{"code": c, "description": d, "count": n} for c, d, n in top_dx],
    }
