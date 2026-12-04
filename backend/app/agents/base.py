"""Agent framework: base class, context, results, registry and human-in-the-loop actions."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, ClassVar

from fastapi import HTTPException
from sqlalchemy.orm import Session

from ..models import User
from .llm import LLMClient


@dataclass
class AgentContext:
    db: Session
    user: User
    llm: LLMClient


@dataclass
class AgentResult:
    output: dict[str, Any]
    summary: str
    # Actions an agent proposes that change records. They are only executed after a
    # clinician/staff member approves the run (EU AI Act Art. 14 human oversight).
    proposed_actions: list[dict[str, Any]] = field(default_factory=list)
    used_llm: bool = False


class Agent:
    name: ClassVar[str]
    title: ClassVar[str]
    description: ClassVar[str]
    category: ClassVar[str] = "clinical"
    roles: ClassVar[tuple[str, ...]] = ()  # empty = all authenticated users
    # inputs drive the auto-generated UI form: {name, label, type: text|textarea|number|date|select|patient|doctor|encounter, options?, required?}
    inputs: ClassVar[list[dict[str, Any]]] = []

    def run(self, ctx: AgentContext, payload: dict[str, Any]) -> AgentResult:  # pragma: no cover - abstract
        raise NotImplementedError

    # helpers
    @staticmethod
    def require(payload: dict, *keys: str) -> None:
        missing = [k for k in keys if payload.get(k) in (None, "")]
        if missing:
            raise HTTPException(422, f"Missing required input(s): {', '.join(missing)}")

    @classmethod
    def meta(cls) -> dict[str, Any]:
        return {"name": cls.name, "title": cls.title, "description": cls.description,
                "category": cls.category, "inputs": cls.inputs, "roles": list(cls.roles)}


REGISTRY: dict[str, Agent] = {}


def register(cls: type[Agent]) -> type[Agent]:
    REGISTRY[cls.name] = cls()
    return cls
