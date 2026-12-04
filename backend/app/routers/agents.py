"""AI agent API: catalogue, runs, history, human-in-the-loop review."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..agents import REGISTRY
from ..agents.llm import LLMClient
from ..agents.service import review_run, run_agent
from ..database import get_db
from ..models import AgentRun, User
from ..schemas import AgentRunIn, AgentRunOut, CopilotIn
from ..security import get_current_user

router = APIRouter(prefix="/api/agents", tags=["ai-agents"])


class ReviewIn(BaseModel):
    selected: list[int] | None = None  # indexes of proposed actions to execute; None = all


@router.get("")
def list_agents(user: User = Depends(get_current_user)):
    llm = LLMClient()
    return {
        "provider": llm.label,
        "agents": [
            {**a.meta(), "allowed": user.role == "admin" or not a.roles or user.role in a.roles}
            for a in REGISTRY.values()
        ],
    }


@router.post("/copilot", response_model=AgentRunOut)
def copilot(data: CopilotIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return run_agent(db, user, "copilot", {"message": data.message, "language": data.language})


@router.get("/runs", response_model=list[AgentRunOut])
def list_runs(agent: str | None = None, status: str | None = None, limit: int = 100,
              db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    stmt = select(AgentRun).order_by(AgentRun.created_at.desc())
    if user.role not in ("admin", "manager"):
        stmt = stmt.where(AgentRun.user_id == user.id)
    if agent:
        stmt = stmt.where(AgentRun.agent == agent)
    if status:
        stmt = stmt.where(AgentRun.status == status)
    return db.scalars(stmt.limit(min(limit, 500))).all()


@router.get("/runs/{run_id}", response_model=AgentRunOut)
def get_run(run_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    run = db.get(AgentRun, run_id)
    if not run or (user.role not in ("admin", "manager") and run.user_id != user.id):
        raise HTTPException(404, "Run not found")
    return run


@router.post("/runs/{run_id}/approve", response_model=AgentRunOut)
def approve(run_id: int, data: ReviewIn | None = None, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return review_run(db, user, run_id, approve=True, selected=data.selected if data else None)


@router.post("/runs/{run_id}/reject", response_model=AgentRunOut)
def reject(run_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return review_run(db, user, run_id, approve=False)


@router.post("/{name}/run", response_model=AgentRunOut)
def run(name: str, data: AgentRunIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return run_agent(db, user, name, data.input)
