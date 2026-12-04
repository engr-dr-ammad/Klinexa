"""Laboratory information system (LIS): catalog, orders, results with automatic flagging."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import LabOrder, LabResult, LabTest, Patient, User, local_now
from ..schemas import LabOrderCreate, LabOrderOut, LabResultIn, LabResultOut, LabTestIn, LabTestOut
from ..security import CLINICAL_READ, audit, get_current_user, require_roles
from ..utils import full_name, get_or_404

router = APIRouter(prefix="/api/labs", tags=["laboratory"])


def compute_flag(test: LabTest, value: float | None) -> str | None:
    if value is None:
        return None
    if test.critical_low is not None and value < test.critical_low:
        return "LL"
    if test.critical_high is not None and value > test.critical_high:
        return "HH"
    if test.ref_low is not None and value < test.ref_low:
        return "L"
    if test.ref_high is not None and value > test.ref_high:
        return "H"
    return "N"


def result_out(r: LabResult) -> LabResultOut:
    out = LabResultOut.model_validate(r)
    out.test_name, out.unit, out.ref_low, out.ref_high = r.test.name, r.test.unit, r.test.ref_low, r.test.ref_high
    return out


def order_out(o: LabOrder) -> LabOrderOut:
    out = LabOrderOut.model_validate(o)
    out.results = [result_out(r) for r in o.results]
    out.patient_name = full_name(o.patient)
    return out


@router.get("/tests", response_model=list[LabTestOut])
def list_tests(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return db.scalars(select(LabTest).order_by(LabTest.name)).all()


@router.post("/tests", response_model=LabTestOut, status_code=201)
def create_test(data: LabTestIn, db: Session = Depends(get_db), user: User = Depends(require_roles("lab_tech", "manager"))):
    test = LabTest(**data.model_dump())
    db.add(test)
    audit(db, user, "create", "lab_test", data.code)
    db.commit()
    return test


@router.get("/orders", response_model=list[LabOrderOut])
def list_orders(patient_id: int | None = None, status: str | None = None, db: Session = Depends(get_db),
                _: User = Depends(require_roles(*CLINICAL_READ))):
    stmt = select(LabOrder).order_by(LabOrder.created_at.desc())
    if patient_id:
        stmt = stmt.where(LabOrder.patient_id == patient_id)
    if status:
        stmt = stmt.where(LabOrder.status == status)
    return [order_out(o) for o in db.scalars(stmt.limit(500))]


@router.post("/orders", response_model=LabOrderOut, status_code=201)
def create_order(data: LabOrderCreate, db: Session = Depends(get_db), user: User = Depends(require_roles("doctor", "nurse"))):
    get_or_404(db, Patient, data.patient_id)
    order = LabOrder(patient_id=data.patient_id, encounter_id=data.encounter_id, ordered_by=user.id,
                     priority=data.priority, clinical_notes=data.clinical_notes)
    for test_id in dict.fromkeys(data.test_ids):
        get_or_404(db, LabTest, test_id)
        order.results.append(LabResult(test_id=test_id))
    db.add(order)
    db.flush()
    audit(db, user, "create", "lab_order", order.id)
    db.commit()
    db.refresh(order)
    return order_out(order)


@router.get("/orders/{order_id}", response_model=LabOrderOut)
def get_order(order_id: int, db: Session = Depends(get_db), user: User = Depends(require_roles(*CLINICAL_READ))):
    order = get_or_404(db, LabOrder, order_id)
    audit(db, user, "read", "lab_order", order_id)
    db.commit()
    return order_out(order)


@router.post("/orders/{order_id}/collect", response_model=LabOrderOut)
def collect(order_id: int, db: Session = Depends(get_db), user: User = Depends(require_roles("lab_tech", "nurse"))):
    order = get_or_404(db, LabOrder, order_id)
    order.status = "collected"
    audit(db, user, "update", "lab_order", order_id, details="collected")
    db.commit()
    return order_out(order)


@router.post("/orders/{order_id}/results", response_model=LabOrderOut)
def enter_results(order_id: int, results: list[LabResultIn], db: Session = Depends(get_db),
                  user: User = Depends(require_roles("lab_tech"))):
    order = get_or_404(db, LabOrder, order_id)
    if order.status == "verified":
        raise HTTPException(409, "Results already verified")
    by_test = {r.test_id: r for r in order.results}
    for item in results:
        row = by_test.get(item.test_id)
        if row is None:
            row = LabResult(test_id=item.test_id)
            get_or_404(db, LabTest, item.test_id)
            order.results.append(row)
            db.flush()
        row.value, row.value_text, row.resulted_at = item.value, item.value_text, local_now()
        test = row.test or db.get(LabTest, item.test_id)
        row.flag = compute_flag(test, item.value)
    if all(r.resulted_at for r in order.results):
        order.status = "resulted"
    audit(db, user, "update", "lab_order", order_id, details="results entered")
    db.commit()
    db.refresh(order)
    return order_out(order)


@router.post("/orders/{order_id}/verify", response_model=LabOrderOut)
def verify(order_id: int, db: Session = Depends(get_db), user: User = Depends(require_roles("lab_tech", "doctor"))):
    order = get_or_404(db, LabOrder, order_id)
    if order.status != "resulted":
        raise HTTPException(409, "All results must be entered before verification")
    order.status = "verified"
    audit(db, user, "verify", "lab_order", order_id)
    db.commit()
    return order_out(order)
