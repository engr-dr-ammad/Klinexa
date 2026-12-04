"""Agent runtime: permission checks, run logging, and human-in-the-loop approval/execution."""
from __future__ import annotations

import time
from datetime import date, datetime
from typing import Any

from fastapi import HTTPException
from sqlalchemy.orm import Session

from ..models import AgentRun, Communication, Diagnosis, Encounter, Task, User, local_now
from ..security import audit
from .base import REGISTRY, AgentContext
from .llm import LLMClient

CLINICAL_ACTIONS = {"update_encounter", "add_diagnosis"}


def _can_use(agent, user: User) -> bool:
    return user.role == "admin" or not agent.roles or user.role in agent.roles


def run_agent(db: Session, user: User, name: str, payload: dict[str, Any]) -> AgentRun:
    agent = REGISTRY.get(name)
    if agent is None:
        raise HTTPException(404, f"Unknown agent '{name}'")
    if not _can_use(agent, user):
        raise HTTPException(403, f"Role '{user.role}' cannot use the {agent.title} agent")
    llm = LLMClient()
    started = time.perf_counter()
    result = agent.run(AgentContext(db=db, user=user, llm=llm), payload)
    elapsed = int((time.perf_counter() - started) * 1000)
    output = dict(result.output)
    output["proposed_actions"] = result.proposed_actions
    run = AgentRun(
        agent=name, user_id=user.id, input=payload, output=output, summary=result.summary,
        provider=llm.label if result.used_llm else "offline",
        status="pending_review" if result.proposed_actions else "completed", duration_ms=elapsed,
    )
    db.add(run)
    db.flush()
    audit(db, user, "agent_run", "agent", run.id, details=f"{name}: {result.summary}")
    db.commit()
    return run


def _parse_date(value):
    if isinstance(value, str) and value:
        return date.fromisoformat(value[:10])
    return value


def execute_action(db: Session, user: User, action: dict[str, Any]) -> dict[str, Any]:
    kind, data = action["type"], action["data"]
    if kind in CLINICAL_ACTIONS and user.role not in ("doctor", "nurse", "admin"):
        raise HTTPException(403, "Only clinicians can approve changes to clinical documentation")
    if kind == "update_encounter":
        enc = db.get(Encounter, data["encounter_id"])
        if not enc or enc.status == "signed":
            raise HTTPException(409, "Encounter missing or signed")
        for k, v in data["fields"].items():
            setattr(enc, k, v)
        return {"type": kind, "encounter_id": enc.id}
    if kind == "add_diagnosis":
        enc = db.get(Encounter, data["encounter_id"])
        if not enc or enc.status == "signed":
            raise HTTPException(409, "Encounter missing or signed")
        if any(d.icd10_code == data["icd10_code"] for d in enc.diagnoses):
            return {"type": kind, "skipped": "already present"}
        if data.get("is_primary"):
            for d in enc.diagnoses:
                d.is_primary = False
        enc.diagnoses.append(Diagnosis(icd10_code=data["icd10_code"], description=data["description"],
                                       is_primary=bool(data.get("is_primary"))))
        return {"type": kind, "code": data["icd10_code"]}
    if kind == "create_invoice":
        from ..routers.billing import create_invoice_record
        from ..schemas import InvoiceCreate

        inv = create_invoice_record(db, InvoiceCreate(**data))
        return {"type": kind, "invoice_id": inv.id, "number": inv.number}
    if kind == "create_communication":
        comm = Communication(**data, created_by=user.id, source="agent")
        db.add(comm)
        db.flush()
        return {"type": kind, "communication_id": comm.id}
    if kind == "create_task":
        task = Task(**{**data, "due_date": _parse_date(data.get("due_date"))}, source="agent")
        db.add(task)
        db.flush()
        return {"type": kind, "task_id": task.id}
    if kind == "create_appointment":
        from ..routers.appointments import book_appointment
        from ..schemas import AppointmentCreate

        appt = book_appointment(db, AppointmentCreate(**{**data, "start_time": datetime.fromisoformat(data["start_time"])}))
        return {"type": kind, "appointment_id": appt.id}
    raise HTTPException(422, f"Unknown action type {kind}")


def review_run(db: Session, user: User, run_id: int, approve: bool, selected: list[int] | None = None) -> AgentRun:
    run = db.get(AgentRun, run_id)
    if run is None:
        raise HTTPException(404, "Agent run not found")
    if run.status != "pending_review":
        raise HTTPException(409, f"Run is {run.status}")
    if run.user_id != user.id and user.role not in ("admin", "manager"):
        raise HTTPException(403, "Only the user who ran the agent (or a manager) can review it")
    agent = REGISTRY.get(run.agent)
    if agent and not _can_use(agent, user):
        raise HTTPException(403, "Not allowed to review this agent's output")
    output = dict(run.output or {})
    if approve:
        actions = output.get("proposed_actions", [])
        chosen = [a for i, a in enumerate(actions) if selected is None or i in selected]
        executed = []
        try:
            for action in chosen:
                executed.append(execute_action(db, user, action))
        except HTTPException:
            db.rollback()
            raise
        output["executed_actions"] = executed
        run.status = "approved"
    else:
        run.status = "rejected"
    run.output = output
    run.reviewed_by, run.reviewed_at = user.id, local_now()
    audit(db, user, "agent_" + run.status, "agent", run.id)
    db.commit()
    return run
