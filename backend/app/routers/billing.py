"""Billing & revenue cycle: service catalog, invoices, payments, payer split (self / RFZO / private)."""
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models import Invoice, InvoiceItem, Patient, Payment, ServiceItem, User, local_now
from ..schemas import InvoiceCreate, InvoiceItemIn, InvoiceOut, PaymentIn, ServiceIn, ServiceOut
from ..security import audit, get_current_user, require_roles
from ..utils import full_name, get_or_404, next_invoice_number, recalc_invoice

router = APIRouter(prefix="/api/billing", tags=["billing"])
BILLING = ("billing", "receptionist", "manager")


def to_out(inv: Invoice) -> InvoiceOut:
    out = InvoiceOut.model_validate(inv)
    out.patient_name = full_name(inv.patient)
    return out


@router.get("/services", response_model=list[ServiceOut])
def list_services(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return db.scalars(select(ServiceItem).order_by(ServiceItem.category, ServiceItem.name)).all()


@router.post("/services", response_model=ServiceOut, status_code=201)
def create_service(data: ServiceIn, db: Session = Depends(get_db), user: User = Depends(require_roles("billing", "manager"))):
    svc = ServiceItem(**data.model_dump())
    db.add(svc)
    audit(db, user, "create", "service", data.code)
    db.commit()
    return svc


@router.get("/invoices", response_model=list[InvoiceOut])
def list_invoices(patient_id: int | None = None, status: str | None = None, db: Session = Depends(get_db),
                  _: User = Depends(get_current_user)):
    stmt = select(Invoice).order_by(Invoice.created_at.desc())
    if patient_id:
        stmt = stmt.where(Invoice.patient_id == patient_id)
    if status:
        stmt = stmt.where(Invoice.status == status)
    return [to_out(i) for i in db.scalars(stmt.limit(500))]


def create_invoice_record(db: Session, data: InvoiceCreate) -> Invoice:
    get_or_404(db, Patient, data.patient_id)
    inv = Invoice(
        number=next_invoice_number(db),
        patient_id=data.patient_id,
        encounter_id=data.encounter_id,
        payer=data.payer,
        status="draft",
        currency=data.currency or settings.DEFAULT_CURRENCY,
        notes=data.notes,
        due_date=data.due_date,
    )
    for item in data.items:
        inv.items.append(InvoiceItem(**item.model_dump()))
    recalc_invoice(inv, settings.VAT_RATE)
    db.add(inv)
    db.flush()
    return inv


@router.post("/invoices", response_model=InvoiceOut, status_code=201)
def create_invoice(data: InvoiceCreate, db: Session = Depends(get_db), user: User = Depends(require_roles(*BILLING))):
    inv = create_invoice_record(db, data)
    audit(db, user, "create", "invoice", inv.id)
    db.commit()
    db.refresh(inv)
    return to_out(inv)


@router.get("/invoices/{inv_id}", response_model=InvoiceOut)
def get_invoice(inv_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return to_out(get_or_404(db, Invoice, inv_id))


@router.post("/invoices/{inv_id}/items", response_model=InvoiceOut)
def add_item(inv_id: int, data: InvoiceItemIn, db: Session = Depends(get_db), user: User = Depends(require_roles(*BILLING))):
    inv = get_or_404(db, Invoice, inv_id)
    if inv.status != "draft":
        raise HTTPException(409, "Only draft invoices can be edited")
    inv.items.append(InvoiceItem(**data.model_dump()))
    recalc_invoice(inv, settings.VAT_RATE)
    audit(db, user, "update", "invoice", inv_id)
    db.commit()
    return to_out(inv)


@router.post("/invoices/{inv_id}/issue", response_model=InvoiceOut)
def issue_invoice(inv_id: int, db: Session = Depends(get_db), user: User = Depends(require_roles(*BILLING))):
    inv = get_or_404(db, Invoice, inv_id)
    if inv.status != "draft":
        raise HTTPException(409, f"Invoice is already {inv.status}")
    if not inv.items:
        raise HTTPException(422, "Invoice has no items")
    inv.status = "issued"
    now = local_now()
    inv.issued_at = now
    inv.due_date = inv.due_date or (now + timedelta(days=15)).date()
    recalc_invoice(inv, settings.VAT_RATE)
    audit(db, user, "issue", "invoice", inv_id)
    db.commit()
    return to_out(inv)


@router.post("/invoices/{inv_id}/payments", response_model=InvoiceOut)
def add_payment(inv_id: int, data: PaymentIn, db: Session = Depends(get_db), user: User = Depends(require_roles(*BILLING))):
    inv = get_or_404(db, Invoice, inv_id)
    if inv.status in ("draft", "cancelled"):
        raise HTTPException(409, "Issue the invoice before recording payments")
    if inv.amount_paid + data.amount > inv.total + 0.005:
        raise HTTPException(422, f"Payment exceeds balance ({inv.total - inv.amount_paid:.2f} {inv.currency})")
    inv.payments.append(Payment(**data.model_dump()))
    recalc_invoice(inv, settings.VAT_RATE)
    audit(db, user, "payment", "invoice", inv_id, details=f"{data.amount} {data.method}")
    db.commit()
    return to_out(inv)


@router.post("/invoices/{inv_id}/cancel", response_model=InvoiceOut)
def cancel_invoice(inv_id: int, db: Session = Depends(get_db), user: User = Depends(require_roles("billing", "manager"))):
    inv = get_or_404(db, Invoice, inv_id)
    if inv.payments:
        raise HTTPException(409, "Invoices with payments cannot be cancelled; issue a credit note instead")
    inv.status = "cancelled"
    audit(db, user, "cancel", "invoice", inv_id)
    db.commit()
    return to_out(inv)
