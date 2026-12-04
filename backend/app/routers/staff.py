"""Staff, departments and shifts (HR module)."""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import ROLES, Department, Shift, User
from ..schemas import DepartmentIn, DepartmentOut, ShiftIn, ShiftOut, UserCreate, UserOut, UserUpdate
from ..security import audit, get_current_user, hash_password, require_roles
from ..utils import get_or_404

router = APIRouter(prefix="/api/staff", tags=["staff"])


@router.get("/users", response_model=list[UserOut])
def list_users(role: str | None = None, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    stmt = select(User).order_by(User.full_name)
    if role:
        stmt = stmt.where(User.role == role)
    return db.scalars(stmt).all()


@router.post("/users", response_model=UserOut, status_code=201)
def create_user(data: UserCreate, db: Session = Depends(get_db), admin: User = Depends(require_roles())):
    if admin.role != "admin":
        raise HTTPException(403, "Only administrators can create users")
    if data.role not in ROLES:
        raise HTTPException(422, f"Unknown role. Allowed: {', '.join(ROLES)}")
    if db.scalar(select(User).where(User.email == data.email.lower())):
        raise HTTPException(409, "Email already registered")
    user = User(**data.model_dump(exclude={"password"}), password_hash=hash_password(data.password))
    user.email = user.email.lower()
    db.add(user)
    db.flush()
    audit(db, admin, "create", "user", user.id)
    db.commit()
    return user


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(user_id: int, data: UserUpdate, db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
    user = get_or_404(db, User, user_id)
    if actor.role != "admin" and actor.id != user.id:
        raise HTTPException(403, "Not allowed")
    changes = data.model_dump(exclude_unset=True)
    if actor.role != "admin":
        for restricted in ("role", "is_active", "department_id"):
            changes.pop(restricted, None)
    if "role" in changes and changes["role"] not in ROLES:
        raise HTTPException(422, "Unknown role")
    if "password" in changes:
        user.password_hash = hash_password(changes.pop("password"))
    for k, v in changes.items():
        setattr(user, k, v)
    audit(db, actor, "update", "user", user.id)
    db.commit()
    return user


@router.get("/roles")
def roles(_: User = Depends(get_current_user)):
    return list(ROLES)


@router.get("/departments", response_model=list[DepartmentOut])
def list_departments(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return db.scalars(select(Department).order_by(Department.name)).all()


@router.post("/departments", response_model=DepartmentOut, status_code=201)
def create_department(data: DepartmentIn, db: Session = Depends(get_db), actor: User = Depends(require_roles("manager"))):
    dep = Department(**data.model_dump())
    db.add(dep)
    audit(db, actor, "create", "department", data.code)
    db.commit()
    return dep


@router.get("/shifts", response_model=list[ShiftOut])
def list_shifts(
    user_id: int | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    stmt = select(Shift).order_by(Shift.start)
    if user_id:
        stmt = stmt.where(Shift.user_id == user_id)
    if start:
        stmt = stmt.where(Shift.end >= start)
    if end:
        stmt = stmt.where(Shift.start <= end)
    return db.scalars(stmt).all()


@router.post("/shifts", response_model=ShiftOut, status_code=201)
def create_shift(data: ShiftIn, db: Session = Depends(get_db), actor: User = Depends(require_roles("manager"))):
    if data.end <= data.start:
        raise HTTPException(422, "Shift end must be after start")
    get_or_404(db, User, data.user_id)
    shift = Shift(**data.model_dump())
    db.add(shift)
    audit(db, actor, "create", "shift")
    db.commit()
    return shift


@router.delete("/shifts/{shift_id}", status_code=204)
def delete_shift(shift_id: int, db: Session = Depends(get_db), actor: User = Depends(require_roles("manager"))):
    db.delete(get_or_404(db, Shift, shift_id))
    audit(db, actor, "delete", "shift", shift_id)
    db.commit()
