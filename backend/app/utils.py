"""Shared helpers."""
from datetime import date, datetime

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import Invoice, Patient, local_now


def get_or_404(db: Session, model, obj_id: int):
    obj = db.get(model, obj_id)
    if obj is None:
        raise HTTPException(status_code=404, detail=f"{model.__name__} {obj_id} not found")
    return obj


def age_of(dob: date | None, today: date | None = None) -> int | None:
    if not dob:
        return None
    today = today or date.today()
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


def full_name(person) -> str | None:
    if person is None:
        return None
    if hasattr(person, "first_name"):
        return f"{person.first_name} {person.last_name}"
    return getattr(person, "full_name", None)


def split_list(value: str | None) -> list[str]:
    return [v.strip() for v in (value or "").split(",") if v.strip()]


def next_mrn(db: Session) -> str:
    count = db.scalar(select(func.count(Patient.id))) or 0
    year = datetime.now().year
    while True:
        count += 1
        mrn = f"KX-{year}-{count:06d}"
        if not db.scalar(select(Patient.id).where(Patient.mrn == mrn)):
            return mrn


def next_invoice_number(db: Session) -> str:
    count = db.scalar(select(func.count(Invoice.id))) or 0
    year = local_now().year
    while True:
        count += 1
        number = f"INV-{year}-{count:06d}"
        if not db.scalar(select(Invoice.id).where(Invoice.number == number)):
            return number


def patient_out(p: Patient) -> dict:
    from .schemas import PatientOut

    data = PatientOut.model_validate(p).model_dump()
    data["age"] = age_of(p.date_of_birth)
    return data


def recalc_invoice(inv: Invoice, vat_rate: float) -> None:
    subtotal = 0.0
    for item in inv.items:
        item.total = round(item.quantity * item.unit_price, 2)
        subtotal += item.total
    inv.subtotal = round(subtotal, 2)
    inv.tax = round(subtotal * vat_rate, 2)
    inv.total = round(inv.subtotal + inv.tax, 2)
    inv.amount_paid = round(sum(p.amount for p in inv.payments), 2)
    if inv.status in ("cancelled", "draft"):
        return
    if inv.amount_paid >= inv.total and inv.total > 0:
        inv.status = "paid"
    elif inv.amount_paid > 0:
        inv.status = "partially_paid"
    else:
        inv.status = "issued"
