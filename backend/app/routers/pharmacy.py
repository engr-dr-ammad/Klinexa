"""Pharmacy & inventory: formulary, batches (FEFO), dispensing, stock movements."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Medication, Prescription, StockBatch, StockMovement, User
from ..schemas import BatchIn, BatchOut, MedicationIn, MedicationOut, MedicationUpdate, PrescriptionOut, StockAdjust
from ..security import audit, get_current_user, require_roles
from ..utils import get_or_404

router = APIRouter(prefix="/api/pharmacy", tags=["pharmacy"])
PHARMA = ("pharmacist", "manager")


@router.get("/medications", response_model=list[MedicationOut])
def list_medications(q: str | None = None, low_stock: bool = False, db: Session = Depends(get_db),
                     _: User = Depends(get_current_user)):
    stmt = select(Medication).order_by(Medication.name)
    if q:
        stmt = stmt.where(Medication.name.ilike(f"%{q}%") | Medication.generic_name.ilike(f"%{q}%"))
    if low_stock:
        stmt = stmt.where(Medication.stock_quantity <= Medication.reorder_level)
    return db.scalars(stmt).all()


@router.post("/medications", response_model=MedicationOut, status_code=201)
def create_medication(data: MedicationIn, db: Session = Depends(get_db), user: User = Depends(require_roles(*PHARMA))):
    med = Medication(**data.model_dump())
    db.add(med)
    db.flush()
    audit(db, user, "create", "medication", med.id)
    db.commit()
    return med


@router.patch("/medications/{med_id}", response_model=MedicationOut)
def update_medication(med_id: int, data: MedicationUpdate, db: Session = Depends(get_db),
                      user: User = Depends(require_roles(*PHARMA))):
    med = get_or_404(db, Medication, med_id)
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(med, k, v)
    audit(db, user, "update", "medication", med_id)
    db.commit()
    return med


@router.get("/medications/{med_id}/batches", response_model=list[BatchOut])
def list_batches(med_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return db.scalars(select(StockBatch).where(StockBatch.medication_id == med_id).order_by(StockBatch.expiry_date)).all()


@router.post("/medications/{med_id}/batches", response_model=BatchOut, status_code=201)
def receive_batch(med_id: int, data: BatchIn, db: Session = Depends(get_db), user: User = Depends(require_roles(*PHARMA))):
    med = get_or_404(db, Medication, med_id)
    batch = StockBatch(medication_id=med_id, **data.model_dump())
    med.stock_quantity += data.quantity
    db.add(batch)
    db.add(StockMovement(medication_id=med_id, quantity=data.quantity, reason="receive", reference=data.batch_number))
    audit(db, user, "receive", "medication", med_id, details=f"{data.quantity} units, batch {data.batch_number}")
    db.commit()
    return batch


def _consume(db: Session, med: Medication, qty: int, reason: str, reference: str | None) -> None:
    """Remove stock first-expiry-first-out across batches."""
    if med.stock_quantity < qty:
        raise HTTPException(409, f"Insufficient stock for {med.name}: {med.stock_quantity} available, {qty} needed")
    remaining = qty
    for batch in sorted(med.batches, key=lambda b: b.expiry_date):
        if remaining <= 0:
            break
        take = min(batch.quantity, remaining)
        batch.quantity -= take
        remaining -= take
    med.stock_quantity -= qty
    db.add(StockMovement(medication_id=med.id, quantity=-qty, reason=reason, reference=reference))


@router.post("/medications/{med_id}/adjust", response_model=MedicationOut)
def adjust_stock(med_id: int, data: StockAdjust, db: Session = Depends(get_db), user: User = Depends(require_roles(*PHARMA))):
    med = get_or_404(db, Medication, med_id)
    if data.quantity < 0:
        _consume(db, med, -data.quantity, data.reason, "manual")
    else:
        med.stock_quantity += data.quantity
        db.add(StockMovement(medication_id=med.id, quantity=data.quantity, reason=data.reason, reference="manual"))
    audit(db, user, "adjust", "medication", med_id, details=str(data.quantity))
    db.commit()
    return med


@router.post("/prescriptions/{rx_id}/dispense", response_model=PrescriptionOut)
def dispense(rx_id: int, db: Session = Depends(get_db), user: User = Depends(require_roles("pharmacist"))):
    rx = get_or_404(db, Prescription, rx_id)
    if rx.status != "active":
        raise HTTPException(409, f"Prescription is {rx.status}")
    med = db.get(Medication, rx.medication_id) if rx.medication_id else db.scalar(
        select(Medication).where(Medication.name.ilike(rx.drug_name.split()[0] + "%"))
    )
    if med is None:
        raise HTTPException(404, f"No stocked medication matches '{rx.drug_name}'")
    _consume(db, med, rx.quantity, "dispense", f"RX-{rx.id}")
    rx.medication_id = med.id
    rx.status = "dispensed"
    audit(db, user, "dispense", "prescription", rx_id)
    db.commit()
    return rx
