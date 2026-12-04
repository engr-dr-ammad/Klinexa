import time
from collections import defaultdict

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import User
from ..schemas import Token, UserOut
from ..security import audit, create_access_token, get_current_user, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])

MAX_FAILURES, WINDOW_SECONDS = 5, 15 * 60
_failures: dict[str, list[float]] = defaultdict(list)


def _recent_failures(key: str) -> list[float]:
    now = time.monotonic()
    _failures[key] = [t for t in _failures[key] if now - t < WINDOW_SECONDS]
    return _failures[key]


@router.post("/login", response_model=Token)
def login(request: Request, form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    email = form.username.lower().strip()
    if len(_recent_failures(email)) >= MAX_FAILURES:
        raise HTTPException(status_code=429, detail="Too many failed attempts. Try again in 15 minutes.")
    user = db.scalar(select(User).where(User.email == email))
    if not user or not user.is_active or not verify_password(form.password, user.password_hash):
        _failures[email].append(time.monotonic())
        audit(db, None, "login_failed", "user", details=email, request=request)
        db.commit()
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    _failures.pop(email, None)
    audit(db, user, "login", "user", user.id, request=request)
    db.commit()
    return Token(access_token=create_access_token(user), user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user
