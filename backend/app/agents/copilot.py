"""Klinexa Copilot: a conversational orchestrator that routes requests to data tools and other agents."""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta
from typing import Any, Callable

from sqlalchemy import or_, select

from ..models import Appointment, Invoice, LabOrder, LabResult, Patient
from ..utils import age_of, full_name
from .base import REGISTRY, Agent, AgentContext, AgentResult, register


def _after_colon(text: str) -> str:
    return text.split(":", 1)[1].strip() if ":" in text else text


def tool_today(ctx: AgentContext, args: dict) -> dict:
    start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    if args.get("day") == "tomorrow":
        start += timedelta(days=1)
    stmt = select(Appointment).where(Appointment.start_time >= start, Appointment.start_time < start + timedelta(days=1),
                                     Appointment.status != "cancelled").order_by(Appointment.start_time)
    if ctx.user.role == "doctor":
        stmt = stmt.where(Appointment.doctor_id == ctx.user.id)
    rows = [{"time": a.start_time.strftime("%H:%M"), "patient": full_name(a.patient), "doctor": a.doctor.full_name,
             "type": a.type, "status": a.status} for a in ctx.db.scalars(stmt)]
    return {"date": start.date().isoformat(), "appointments": rows, "count": len(rows)}


def tool_find_patient(ctx: AgentContext, args: dict) -> dict:
    q = (args.get("query") or "").strip()
    like = f"%{q}%"
    rows = ctx.db.scalars(select(Patient).where(Patient.is_anonymized.is_(False), or_(
        Patient.first_name.ilike(like), Patient.last_name.ilike(like), Patient.mrn.ilike(like),
        (Patient.first_name + " " + Patient.last_name).ilike(like))).limit(10)).all()
    from ..security import is_clinical_reader

    clinical = is_clinical_reader(ctx.user)
    return {"query": q, "patients": [{"id": p.id, "mrn": p.mrn, "name": full_name(p), "age": age_of(p.date_of_birth),
                                      "conditions": p.chronic_conditions if clinical else None,
                                      "allergies": p.allergies} for p in rows]}


def tool_unpaid(ctx: AgentContext, args: dict) -> dict:
    rows = ctx.db.scalars(select(Invoice).where(Invoice.status.in_(("issued", "partially_paid"))).order_by(Invoice.due_date)).all()
    return {"invoices": [{"number": i.number, "patient": full_name(i.patient), "balance": round(i.total - i.amount_paid, 2),
                          "currency": i.currency, "due": i.due_date.isoformat() if i.due_date else None} for i in rows],
            "total_outstanding": round(sum(i.total - i.amount_paid for i in rows), 2)}


def tool_abnormal_labs(ctx: AgentContext, args: dict) -> dict:
    from fastapi import HTTPException

    from ..security import is_clinical_reader

    if not is_clinical_reader(ctx.user):
        raise HTTPException(403, "Lab results are only available to clinical staff")
    rows = ctx.db.scalars(select(LabResult).join(LabOrder).where(LabResult.flag.in_(("H", "L", "HH", "LL")),
                                                                 LabOrder.status != "verified")).all()
    return {"results": [{"order_id": r.order_id, "patient": full_name(r.order.patient), "test": r.test.name,
                         "value": r.value, "unit": r.test.unit, "flag": r.flag} for r in rows],
            "critical": sum(r.flag in ("HH", "LL") for r in rows)}


def tool_dashboard(ctx: AgentContext, args: dict) -> dict:
    from ..routers.analytics import dashboard

    data = dashboard(db=ctx.db, _=ctx.user)
    return {k: v for k, v in data.items() if not isinstance(v, list)}


def _agent_tool(agent_name: str, mapper: Callable[[dict], dict]):
    def tool(ctx: AgentContext, args: dict) -> dict:
        from fastapi import HTTPException

        agent = REGISTRY[agent_name]
        if ctx.user.role != "admin" and agent.roles and ctx.user.role not in agent.roles:
            raise HTTPException(403, f"Your role cannot use the {agent.title} agent")
        res = agent.run(ctx, mapper(args))
        return {"agent": agent_name, "summary": res.summary, "output": res.output, "_actions": res.proposed_actions}
    return tool


TOOLS: dict[str, tuple[Callable, str]] = {
    "todays_appointments": (tool_today, 'Appointments for today. args: {"day": "today"|"tomorrow"}'),
    "find_patient": (tool_find_patient, 'Search patients. args: {"query": "name or MRN"}'),
    "unpaid_invoices": (tool_unpaid, "Open/unpaid invoices and total receivables. args: {}"),
    "abnormal_labs": (tool_abnormal_labs, "Unverified abnormal/critical lab results. args: {}"),
    "dashboard": (tool_dashboard, "Clinic KPIs: revenue, no-show rate, pending labs, low stock. args: {}"),
    "triage": (_agent_tool("triage", lambda a: {"symptoms": a.get("symptoms", "")}), 'Triage symptoms. args: {"symptoms": "..."}'),
    "icd10_coding": (_agent_tool("medical_coding", lambda a: {"text": a.get("text", "")}), 'ICD-10 codes for text. args: {"text": "..."}'),
    "medication_check": (_agent_tool("clinical_decision_support", lambda a: {"medications": a.get("medications", ""),
                                                                              "patient_id": a.get("patient_id"),
                                                                              "symptoms": a.get("symptoms")}),
                         'Check drug interactions/allergies. args: {"medications": "a, b", "patient_id": optional}'),
    "inventory": (_agent_tool("inventory", lambda a: {}), "Low stock, expiring medication. args: {}"),
    "care_gaps": (_agent_tool("care_gaps", lambda a: {"condition": a.get("condition")}), 'Overdue chronic-care monitoring. args: {"condition": optional}'),
}

INTENTS = [
    (r"\b(triage|trijaž)", "triage", lambda m: {"symptoms": _after_colon(m)}),
    (r"\b(icd|code|coding|šifr|kodir)", "icd10_coding", lambda m: {"text": _after_colon(m)}),
    (r"(interaction|interakcij|medication check|check med|lekov|drug)", "medication_check", lambda m: {"medications": _after_colon(m)}),
    (r"(stock|inventory|zalih|lager|expir|rok trajanja)", "inventory", lambda m: {}),
    (r"(care gap|overdue|recall|kontrol.*propušt|population)", "care_gaps", lambda m: {}),
    (r"(unpaid|outstanding|receivable|neplaćen|dug)", "unpaid_invoices", lambda m: {}),
    (r"(abnormal|critical|kritičn|lab)", "abnormal_labs", lambda m: {}),
    (r"(revenue|dashboard|kpi|prihod|statistik|no-show)", "dashboard", lambda m: {}),
    (r"(tomorrow|sutra)", "todays_appointments", lambda m: {"day": "tomorrow"}),
    (r"(today|schedule|appointment|danas|termin|raspored)", "todays_appointments", lambda m: {"day": "today"}),
    (r"(find|search|patient|pacijent|pronađi|nađi)\s*:?\s*(.+)", "find_patient",
     lambda m: {"query": re.sub(r"^(find|search|patient|pacijent|pronađi|nađi)\s*(patient|pacijent(a)?)?\s*:?\s*", "", m.strip(), flags=re.I)}),
]

HELP = ("I can help with: today's/tomorrow's schedule, finding patients, triage (\"triage: chest pain, sweating\"), "
        "ICD-10 coding (\"code: acute bronchitis\"), medication checks (\"check interaction: warfarin, ibuprofen\"), "
        "inventory, care gaps, unpaid invoices, abnormal labs and clinic KPIs.")


@register
class CopilotAgent(Agent):
    name = "copilot"
    title = "Klinexa Copilot"
    description = ("Ask anything in plain English or Serbian. The Copilot routes your request to the right data "
                   "tool or specialist agent and answers with sources from your clinic's records.")
    category = "assistant"
    inputs = [{"name": "message", "label": "Ask Klinexa", "type": "textarea", "required": True}]

    def _route_offline(self, message: str) -> tuple[str | None, dict]:
        low = message.lower()
        for pattern, tool, mapper in INTENTS:
            if re.search(pattern, low):
                return tool, mapper(message)
        return None, {}

    def run(self, ctx: AgentContext, payload: dict[str, Any]) -> AgentResult:
        self.require(payload, "message")
        message = payload["message"].strip()
        used_llm = False
        tool, args = None, {}
        catalog = "\n".join(f"- {name}: {desc}" for name, (_, desc) in TOOLS.items())
        routed = ctx.llm.complete_json(
            f"Pick the single best tool for the user's request.\nTools:\n{catalog}\n"
            f'Return {{"tool": "<name or null>", "args": {{...}}}}.\nUser: {message}'
        )
        if routed and routed.get("tool") in TOOLS:
            tool, args, used_llm = routed["tool"], routed.get("args") or {}, True
        if tool is None:
            tool, args = self._route_offline(message)
        if tool is None:
            answer = ctx.llm.complete(f"User question in a clinic ERP: {message}\nAnswer briefly. If it needs patient data, say which module to open.")
            return AgentResult({"answer": answer or HELP, "tool": None}, "General answer", used_llm=bool(answer))
        result = TOOLS[tool][0](ctx, args)
        actions = result.pop("_actions", []) if isinstance(result, dict) else []
        answer = ctx.llm.complete(
            f"User asked: {message}\nTool '{tool}' returned JSON:\n{json.dumps(result, default=str)[:6000]}\n"
            "Answer the user concisely in their language, using only this data. Use short bullet points."
        )
        if answer:
            used_llm = True
        else:
            answer = self._format(tool, result)
        return AgentResult({"answer": answer, "tool": tool, "args": args, "data": result}, f"Copilot used '{tool}'", actions, used_llm)

    @staticmethod
    def _format(tool: str, data: dict) -> str:
        if tool == "todays_appointments":
            if not data["appointments"]:
                return f"No appointments on {data['date']}."
            lines = [f"• {a['time']} {a['patient']} ({a['type']}, {a['status']}) with {a['doctor']}" for a in data["appointments"]]
            return f"{data['count']} appointment(s) on {data['date']}:\n" + "\n".join(lines)
        if tool == "find_patient":
            if not data["patients"]:
                return f"No patients match '{data['query']}'."
            return "\n".join(f"• {p['name']} (MRN {p['mrn']}, age {p['age']}) {p['conditions'] or ''}" for p in data["patients"])
        if tool == "unpaid_invoices":
            return f"{len(data['invoices'])} open invoice(s), total outstanding {data['total_outstanding']:,.2f}."
        if tool == "abnormal_labs":
            return f"{len(data['results'])} abnormal unverified result(s), {data['critical']} critical."
        if tool == "dashboard":
            return (f"Patients: {data['patients_total']} · Today: {data['appointments_today']} appointments · "
                    f"No-show (30d): {data['no_show_rate_30d']:.0%} · Revenue this month: {data['revenue_month']:,.2f} · "
                    f"Outstanding: {data['outstanding_receivables']:,.2f} · Low stock: {data['low_stock_items']}")
        if "output" in data:  # specialist agent
            out, lines = data["output"], [data["summary"]]
            if tool == "medication_check":
                lines += [f"• [{a['severity']}] {a['drug']}: {a['message']}" for a in out.get("alerts", [])]
                lines += [f"• Consider {d['code']} {d['description']}" for d in out.get("differential_diagnosis", [])[:5]]
            elif tool == "triage":
                lines += [out["recommendation"]] + [f"• {r['reason']}" for r in out.get("reasons", [])] + out.get("safety_notes", [])
            elif tool == "icd10_coding":
                lines += [f"• {c['code']} {c['description']} ({c['confidence']:.0%})" for c in out.get("codes", [])]
            elif tool == "inventory":
                lines += [f"• {m['name']}: {m['stock']} in stock, order {m['suggested_order_qty']}" for m in out.get("low_stock", [])]
                lines += [f"• Expiring: {e['medication']} batch {e['batch']} in {e['days_left']} days" for e in out.get("expiring_soon", [])[:5]]
            elif tool == "care_gaps":
                lines += [f"• {g['patient']}: {'; '.join(g['gaps'])}" for g in out.get("patients_with_gaps", [])[:15]]
            return "\n".join(lines)
        return json.dumps(data, default=str)[:1000]
