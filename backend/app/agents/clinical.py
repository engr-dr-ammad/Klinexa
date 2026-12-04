"""Clinical agents: scribe, triage, decision support, medical coding, lab interpretation."""
from __future__ import annotations

import re
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select

from ..models import Encounter, LabOrder, LabResult, LabTest, Patient, Prescription
from ..utils import age_of, get_or_404, split_list
from . import knowledge as kb
from .base import Agent, AgentContext, AgentResult, register

NEGATION_RE = re.compile(r"(?:^|\s)(?:no|not|denies|denied|without|negative for|bez|negira|nema)\s")


def _negated(text: str, idx: int) -> bool:
    window = text[max(0, idx - 25):idx]
    # only consider negation inside the same clause
    window = re.split(r"[.;,:]", window)[-1]
    return bool(NEGATION_RE.search(window))


def find_keywords(text: str, keywords: list[str]) -> list[str]:
    t = kb.normalize(text)
    hits = []
    for kw in keywords:
        # short keywords need a whole-word match; longer ones also match as word stems (e.g. "samoubist" -> "samoubistvo")
        tail = r"(?![\w])" if len(kw) < 6 else ""
        for m in re.finditer(r"(?<![\w])" + re.escape(kw.lower()) + tail, t):
            if not _negated(t, m.start()):
                hits.append(kw)
                break
    return hits


def suggest_icd10(text: str, limit: int = 5) -> list[dict[str, Any]]:
    scored = []
    for code, desc, keywords in kb.ICD10:
        hits = find_keywords(text, keywords)
        if hits:
            longest = max(len(h) for h in hits)
            confidence = min(0.95, 0.55 + 0.08 * len(hits) + longest / 120)
            scored.append({"code": code, "description": desc, "confidence": round(confidence, 2), "matched": hits})
    # prefer specific disease codes over symptom codes (R..) when both match
    scored.sort(key=lambda s: (s["code"].startswith("R"), -s["confidence"]))
    return scored[:limit]


VITAL_PATTERNS = {
    "bp": r"(?:bp|blood pressure|ta|pritisak|krvni pritisak)[^\d]{0,12}(\d{2,3})\s*/\s*(\d{2,3})",
    "hr": r"(?:hr|heart rate|pulse|puls|srčana frekvencija)[^\d]{0,12}(\d{2,3})",
    "temp": r"(?:temp(?:erature)?|temperatura|t)[^\d]{0,6}(\d{2}(?:[.,]\d)?)\s*(?:°|c\b|degrees)",
    "spo2": r"(?:spo2|sp02|saturation|saturacija|sat)[^\d]{0,12}(\d{2,3})\s*%?",
    "rr": r"(?:rr|respiratory rate|respiration|disanje)[^\d]{0,12}(\d{1,2})\b",
    "weight": r"(?:weight|težina|tm)[^\d]{0,10}(\d{2,3}(?:[.,]\d)?)\s*kg",
}


def extract_vitals(text: str) -> dict[str, Any]:
    t = text.lower()
    vitals: dict[str, Any] = {}
    if m := re.search(VITAL_PATTERNS["bp"], t):
        vitals["bp_systolic"], vitals["bp_diastolic"] = int(m.group(1)), int(m.group(2))
    for key, name in (("hr", "heart_rate"), ("spo2", "spo2"), ("rr", "respiratory_rate")):
        if m := re.search(VITAL_PATTERNS[key], t):
            vitals[name] = int(m.group(1))
    for key, name in (("temp", "temperature"), ("weight", "weight_kg")):
        if m := re.search(VITAL_PATTERNS[key], t):
            vitals[name] = float(m.group(1).replace(",", "."))
    return vitals


SECTION_CUES = {
    "objective": ["on exam", "examination", "auscultation", "bp ", "blood pressure", "pulse", "heart rate", "temperature",
                  "spo2", "saturation", "lungs", "throat", "tender", "palpation", "rash on", "pregled", "auskultacij",
                  "pritisak", "puls", "temperatura", "saturacija", "ždrelo", "pluća", "bolno na palpaciju", "nalaz"],
    "assessment": ["likely", "diagnosis", "impression", "consistent with", "suspect", "assessment", "probable",
                   "differential", "dijagnoza", "verovatno", "sumnja na", "zaključak"],
    "plan": ["prescribe", "prescribed", "start ", "order", "follow up", "follow-up", "return", "recommend", "refer",
             "advise", "advised", "continue", "plan", "propisujem", "propisan", "kontrola", "uputiti", "uput",
             "preporuka", "preporučujem", "terapija", "nastaviti"],
}


@register
class ClinicalScribeAgent(Agent):
    name = "clinical_scribe"
    title = "Ambient Clinical Scribe"
    description = ("Turns a consultation transcript or dictation (English or Serbian) into a structured SOAP note, "
                   "extracts vital signs and suggests ICD-10 codes. Can write the note into an encounter after approval.")
    category = "clinical"
    roles = ("doctor", "nurse")
    inputs = [
        {"name": "transcript", "label": "Transcript / dictation", "type": "textarea", "required": True},
        {"name": "encounter_id", "label": "Write into encounter (optional)", "type": "encounter"},
    ]

    def run(self, ctx: AgentContext, payload: dict[str, Any]) -> AgentResult:
        self.require(payload, "transcript")
        transcript: str = payload["transcript"]
        sections: dict[str, list[str]] = {"subjective": [], "objective": [], "assessment": [], "plan": []}
        for sentence in [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", transcript) if s.strip()]:
            low = " " + sentence.lower() + " "
            target = "subjective"
            for section in ("plan", "assessment", "objective"):
                if any(cue in low for cue in SECTION_CUES[section]):
                    target = section
                    break
            sections[target].append(sentence)
        note = {k: " ".join(v) or None for k, v in sections.items()}
        first = sections["subjective"][0] if sections["subjective"] else transcript.strip().split("\n")[0]
        note["chief_complaint"] = first[:140]
        vitals = extract_vitals(transcript)
        used_llm = False

        llm = ctx.llm.complete_json(
            "Convert this clinical consultation transcript into a SOAP note. Keys: chief_complaint, subjective, "
            "objective, assessment, plan (strings), vitals (object with bp_systolic, bp_diastolic, heart_rate, "
            "temperature, spo2, respiratory_rate, weight_kg when stated). Keep the transcript's language. "
            f"Do not add findings that are not stated.\n\nTRANSCRIPT:\n{transcript}"
        )
        if llm:
            used_llm = True
            for k in ("chief_complaint", "subjective", "objective", "assessment", "plan"):
                if isinstance(llm.get(k), str) and llm[k].strip():
                    note[k] = llm[k].strip()
            if isinstance(llm.get("vitals"), dict):
                vitals.update({k: v for k, v in llm["vitals"].items() if isinstance(v, (int, float))})

        codes = suggest_icd10(" ".join(filter(None, [note.get("assessment"), note.get("subjective")])) or transcript)
        output = {"soap": note, "vitals": vitals, "suggested_icd10": codes}
        actions = []
        if payload.get("encounter_id"):
            enc = get_or_404(ctx.db, Encounter, int(payload["encounter_id"]))
            if enc.status == "signed":
                raise HTTPException(409, "Encounter is signed")
            fields: dict[str, Any] = {k: note[k] for k in ("chief_complaint", "subjective", "objective", "assessment", "plan") if note.get(k)}
            if vitals:
                fields["vitals"] = {**(enc.vitals or {}), **vitals}
            actions.append({"type": "update_encounter", "label": f"Write SOAP note into encounter #{enc.id}",
                            "data": {"encounter_id": enc.id, "fields": fields}})
            for i, c in enumerate(codes[:3]):
                actions.append({"type": "add_diagnosis", "label": f"Add diagnosis {c['code']} {c['description']}",
                                "data": {"encounter_id": enc.id, "icd10_code": c["code"], "description": c["description"],
                                         "is_primary": i == 0}})
        summary = f"SOAP note drafted; {len(vitals)} vital sign(s) extracted; {len(codes)} ICD-10 suggestion(s)."
        return AgentResult(output, summary, actions, used_llm)


@register
class TriageAgent(Agent):
    name = "triage"
    title = "Emergency Triage"
    description = ("Five-level acuity triage (ESI/Manchester-style) from symptoms and vital signs, with red-flag "
                   "detection in English and Serbian. Deterministic and explainable.")
    category = "clinical"
    inputs = [
        {"name": "symptoms", "label": "Presenting symptoms", "type": "textarea", "required": True},
        {"name": "age", "label": "Age (years)", "type": "number"},
        {"name": "heart_rate", "label": "Heart rate (bpm)", "type": "number"},
        {"name": "bp_systolic", "label": "Systolic BP (mmHg)", "type": "number"},
        {"name": "spo2", "label": "SpO₂ (%)", "type": "number"},
        {"name": "temperature", "label": "Temperature (°C)", "type": "number"},
        {"name": "respiratory_rate", "label": "Respiratory rate (/min)", "type": "number"},
        {"name": "patient_id", "label": "Patient (optional)", "type": "patient"},
    ]

    @staticmethod
    def _num(payload, key):
        try:
            v = payload.get(key)
            return float(v) if v not in (None, "") else None
        except (TypeError, ValueError):
            return None

    def run(self, ctx: AgentContext, payload: dict[str, Any]) -> AgentResult:
        self.require(payload, "symptoms")
        symptoms = payload["symptoms"]
        age = self._num(payload, "age")
        if age is None and payload.get("patient_id"):
            age = age_of(get_or_404(ctx.db, Patient, int(payload["patient_id"])).date_of_birth)
        hr, sbp, spo2 = self._num(payload, "heart_rate"), self._num(payload, "bp_systolic"), self._num(payload, "spo2")
        temp, rr = self._num(payload, "temperature"), self._num(payload, "respiratory_rate")

        level, reasons = 5, []

        def bump(new_level: int, reason: str):
            nonlocal level
            reasons.append({"level": new_level, "reason": reason})
            level = min(level, new_level)

        # vital-sign danger zones
        if spo2 is not None:
            if spo2 < 85:
                bump(1, f"SpO₂ {spo2:.0f}% (<85%)")
            elif spo2 < 92:
                bump(2, f"SpO₂ {spo2:.0f}% (<92%)")
        if sbp is not None:
            if sbp < 80:
                bump(1, f"Systolic BP {sbp:.0f} mmHg (shock range)")
            elif sbp < 90:
                bump(2, f"Systolic BP {sbp:.0f} mmHg (hypotension)")
            elif sbp >= 220:
                bump(2, f"Systolic BP {sbp:.0f} mmHg (severe hypertension)")
            elif sbp >= 180:
                bump(3, f"Systolic BP {sbp:.0f} mmHg")
        if hr is not None:
            if hr > 130 or hr < 40:
                bump(2, f"Heart rate {hr:.0f} bpm")
            elif hr > 110:
                bump(3, f"Heart rate {hr:.0f} bpm (tachycardia)")
        if rr is not None:
            if rr > 30 or rr < 8:
                bump(2, f"Respiratory rate {rr:.0f}/min")
            elif rr > 22:
                bump(3, f"Respiratory rate {rr:.0f}/min")
        if temp is not None:
            if temp >= 40 or temp < 35:
                bump(2, f"Temperature {temp:.1f} °C")
            elif temp >= 38.5:
                bump(3, f"Temperature {temp:.1f} °C")
                if age is not None and (age >= 75 or age < 0.25):
                    bump(2, "Fever in very old or very young patient")

        matched_any = False
        for rule_level, keywords in kb.TRIAGE_RULES:
            hits = find_keywords(symptoms, keywords)
            if hits:
                matched_any = True
                bump(rule_level, f"Red flag / symptom: {', '.join(hits)}")
        if not matched_any and level == 5 and symptoms.strip():
            bump(4, "Symptomatic presentation without red flags")

        label, target, minutes = kb.TRIAGE_LEVELS[level]
        recommendations = {
            1: "Immediate resuscitation. Call the emergency team, ABCDE assessment, continuous monitoring.",
            2: "High risk. Physician assessment immediately, continuous monitoring, do not leave in waiting room.",
            3: "Physician assessment within 30 minutes. Likely needs diagnostics (labs/imaging) and re-assessment.",
            4: "Standard consultation. Re-triage if condition changes.",
            5: "Non-urgent. Can be scheduled as a routine appointment.",
        }
        safety = []
        if find_keywords(symptoms, ["suicidal", "suicide", "self-harm", "kill myself", "samoubist", "samopovređ"]):
            safety.append("Possible suicide/self-harm risk: do not leave the patient alone; follow your local "
                          "suicide-risk protocol and involve psychiatry/crisis services.")
        output = {
            "level": level, "label": label, "target_time": target, "max_wait_minutes": minutes,
            "reasons": sorted(reasons, key=lambda r: r["level"]),
            "recommendation": recommendations[level], "safety_notes": safety,
            "disclaimer": "Decision support only. Final triage category is set by the triage nurse/physician.",
        }
        return AgentResult(output, f"Triage level {level} – {label} ({target}).")


THERAPEUTIC_DUPLICATE_CLASSES = {"nsaid", "statin", "ace_inhibitor", "arb", "ssri", "ppi", "benzodiazepine",
                                 "beta_blocker", "anticoagulant", "opioid", "sulfonylurea", "penicillin", "macrolide",
                                 "fluoroquinolone", "cephalosporin"}


def check_medications(proposed: list[str], current: list[str], allergies: list[str], age: int | None,
                      renal_impaired: bool = False) -> list[dict[str, Any]]:
    alerts: list[dict[str, Any]] = []
    proposed_cls = {d: kb.drug_classes(d) for d in proposed}
    current_cls = {d: kb.drug_classes(d) for d in current}

    for drug, classes in proposed_cls.items():
        for allergy in allergies:
            al = allergy.lower()
            for key, (contra, caution) in kb.ALLERGY_RULES.items():
                if key in al:
                    if classes & set(contra):
                        alerts.append({"severity": "contraindicated", "type": "allergy", "drug": drug,
                                       "message": f"Patient allergic to '{allergy}'. {drug} belongs to a contraindicated class."})
                    elif classes & set(caution):
                        alerts.append({"severity": "caution", "type": "allergy", "drug": drug,
                                       "message": f"Allergy to '{allergy}': possible cross-reactivity with {drug}."})
            if al.split()[0] in drug.lower() and not any(a["drug"] == drug and a["type"] == "allergy" for a in alerts):
                alerts.append({"severity": "contraindicated", "type": "allergy", "drug": drug,
                               "message": f"Documented allergy to '{allergy}'."})

    def pair_check(a_name, a_cls, b_name, b_cls):
        for x, y, sev, msg in kb.INTERACTIONS:
            if (x in a_cls and y in b_cls) or (y in a_cls and x in b_cls):
                alerts.append({"severity": sev, "type": "interaction", "drug": f"{a_name} + {b_name}", "message": msg})
                return

    names = list(proposed_cls)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            pair_check(a, proposed_cls[a], b, proposed_cls[b])
        for c, c_cls in current_cls.items():
            if c.lower() != a.lower():
                pair_check(a, proposed_cls[a], c, c_cls)

    all_meds = {**current_cls, **proposed_cls}
    for cls in THERAPEUTIC_DUPLICATE_CLASSES:
        members = [d for d, c in all_meds.items() if cls in c]
        if len({m.lower() for m in members}) > 1 and any(m in proposed_cls for m in members):
            alerts.append({"severity": "moderate", "type": "duplicate_therapy", "drug": ", ".join(members),
                           "message": f"Therapeutic duplication within class '{cls.replace('_', ' ')}'."})

    if age is not None and age >= 65:
        for drug, classes in proposed_cls.items():
            for key, msg in kb.BEERS.items():
                if key in classes or key in drug.lower():
                    alerts.append({"severity": "caution", "type": "geriatric", "drug": drug,
                                   "message": f"Beers Criteria (age {age}): {msg}"})
                    break
    if renal_impaired:
        for drug, classes in proposed_cls.items():
            if classes & {"biguanide", "nsaid", "lithium"}:
                alerts.append({"severity": "major", "type": "renal", "drug": drug,
                               "message": "Raised creatinine on recent labs: check eGFR and adjust or avoid."})
    order = {"contraindicated": 0, "major": 1, "moderate": 2, "caution": 3, "minor": 4}
    alerts.sort(key=lambda a: order.get(a["severity"], 9))
    return alerts


def differential(symptoms: str) -> list[dict[str, str]]:
    seen, out = set(), []
    for keywords, dxs in kb.DIFFERENTIALS:
        if find_keywords(symptoms, keywords):
            for code, desc in dxs:
                if code not in seen:
                    seen.add(code)
                    out.append({"code": code, "description": desc, "trigger": keywords[0]})
    return out


@register
class ClinicalDecisionSupportAgent(Agent):
    name = "clinical_decision_support"
    title = "Clinical Decision Support"
    description = ("Medication safety (allergies, drug–drug interactions, duplicate therapy, Beers criteria for "
                   "older adults, renal flags from recent labs) plus differential-diagnosis suggestions.")
    category = "clinical"
    roles = ("doctor", "nurse", "pharmacist")
    inputs = [
        {"name": "patient_id", "label": "Patient", "type": "patient"},
        {"name": "medications", "label": "Proposed medications (comma separated)", "type": "text"},
        {"name": "symptoms", "label": "Symptoms / findings (for differential)", "type": "textarea"},
    ]

    def run(self, ctx: AgentContext, payload: dict[str, Any]) -> AgentResult:
        proposed = split_list(payload.get("medications"))
        symptoms = payload.get("symptoms") or ""
        if not proposed and not symptoms:
            raise HTTPException(422, "Provide medications and/or symptoms")
        allergies, current, age, renal = [], [], None, False
        patient = None
        if payload.get("patient_id"):
            patient = get_or_404(ctx.db, Patient, int(payload["patient_id"]))
            allergies = split_list(patient.allergies)
            current = split_list(patient.current_medications)
            current += [rx.drug_name for rx in ctx.db.scalars(
                select(Prescription).where(Prescription.patient_id == patient.id, Prescription.status == "active"))]
            age = age_of(patient.date_of_birth)
            crea = ctx.db.scalars(
                select(LabResult).join(LabOrder).join(LabTest)
                .where(LabOrder.patient_id == patient.id, LabTest.code == "CREA", LabResult.value.is_not(None))
                .order_by(LabResult.resulted_at.desc())
            ).first()
            renal = bool(crea and crea.flag in ("H", "HH"))
        current = list(dict.fromkeys(current))
        alerts = check_medications(proposed, current, allergies, age, renal)
        ddx = differential(symptoms) if symptoms else []
        output: dict[str, Any] = {
            "patient": {"age": age, "allergies": allergies, "current_medications": current,
                        "chronic_conditions": split_list(patient.chronic_conditions) if patient else []},
            "proposed_medications": proposed, "alerts": alerts, "differential_diagnosis": ddx,
            "disclaimer": "Decision support only. Verify against the official SmPC / national drug registry.",
        }
        used_llm = False
        if symptoms or proposed:
            text = ctx.llm.complete(
                f"Patient age: {age}. Allergies: {allergies}. Chronic conditions: {output['patient']['chronic_conditions']}. "
                f"Current meds: {current}. Proposed meds: {proposed}. Symptoms: {symptoms}.\n"
                f"Rule-engine alerts: {[a['message'] for a in alerts]}.\n"
                "Give at most 6 short bullet points of additional clinical considerations (red flags to exclude, "
                "investigations, dose/monitoring notes). Do not repeat the rule-engine alerts."
            )
            if text:
                output["llm_considerations"] = text.strip()
                used_llm = True
        worst = alerts[0]["severity"] if alerts else "none"
        summary = f"{len(alerts)} medication alert(s) (highest: {worst}); {len(ddx)} differential(s)."
        return AgentResult(output, summary, used_llm=used_llm)


@register
class MedicalCodingAgent(Agent):
    name = "medical_coding"
    title = "Medical Coding (ICD-10)"
    description = ("Suggests WHO ICD-10 codes from free-text diagnoses or notes (English/Serbian) with confidence "
                   "and negation handling. Can attach approved codes to an encounter.")
    category = "revenue"
    roles = ("doctor", "nurse", "billing")
    inputs = [
        {"name": "text", "label": "Diagnosis text or clinical note", "type": "textarea"},
        {"name": "encounter_id", "label": "Encounter (uses its note if text empty; attaches codes after approval)", "type": "encounter"},
    ]

    def run(self, ctx: AgentContext, payload: dict[str, Any]) -> AgentResult:
        text = payload.get("text") or ""
        enc = None
        if payload.get("encounter_id"):
            enc = get_or_404(ctx.db, Encounter, int(payload["encounter_id"]))
            if not text:
                text = " ".join(filter(None, [enc.chief_complaint, enc.subjective, enc.assessment]))
        if not text.strip():
            raise HTTPException(422, "Provide text or an encounter with documentation")
        codes = suggest_icd10(text, limit=6)
        used_llm = False
        llm = ctx.llm.complete_json(
            "Suggest the most appropriate WHO ICD-10 codes (not ICD-10-CM) for this clinical text. "
            'Return {"codes":[{"code":"...","description":"...","confidence":0-1}]}, max 5, most specific first.\n\n' + text
        )
        if llm and isinstance(llm.get("codes"), list):
            used_llm = True
            existing = {c["code"] for c in codes}
            for c in llm["codes"]:
                if isinstance(c, dict) and c.get("code") and c["code"] not in existing:
                    codes.append({"code": str(c["code"]).upper(), "description": str(c.get("description", "")),
                                  "confidence": float(c.get("confidence", 0.6)), "matched": ["llm"]})
        actions = []
        if enc is not None and codes and enc.status != "signed":
            existing_dx = {d.icd10_code for d in enc.diagnoses}
            for i, c in enumerate(codes[:3]):
                if c["code"] not in existing_dx:
                    actions.append({"type": "add_diagnosis", "label": f"Add {c['code']} {c['description']} to encounter #{enc.id}",
                                    "data": {"encounter_id": enc.id, "icd10_code": c["code"], "description": c["description"],
                                             "is_primary": i == 0 and not enc.diagnoses}})
        return AgentResult({"codes": codes, "source_text": text[:500]},
                           f"{len(codes)} ICD-10 code suggestion(s)" + (f": top {codes[0]['code']}" if codes else ""),
                           actions, used_llm)


@register
class LabInterpretationAgent(Agent):
    name = "lab_interpreter"
    title = "Lab Result Interpreter"
    description = ("Explains every result of a lab order against reference ranges, escalates critical values, "
                   "suggests follow-up investigations and writes a patient-friendly summary (EN/SR).")
    category = "clinical"
    roles = ("doctor", "nurse", "lab_tech")
    inputs = [{"name": "order_id", "label": "Lab order ID", "type": "number", "required": True}]

    def run(self, ctx: AgentContext, payload: dict[str, Any]) -> AgentResult:
        self.require(payload, "order_id")
        order = get_or_404(ctx.db, LabOrder, int(payload["order_id"]))
        rows, criticals, abnormal, follow_up = [], [], [], []
        for r in order.results:
            if r.value is None and not r.value_text:
                rows.append({"test": r.test.name, "status": "pending"})
                continue
            flag = r.flag or "N"
            rule = kb.LAB_RULES.get(r.test.code, {})
            note = rule.get(flag) or rule.get(flag[0] if flag in ("LL", "HH") else flag) or (
                "Within reference range." if flag == "N" else "Outside reference range; interpret clinically.")
            row = {"test": r.test.name, "code": r.test.code, "value": r.value, "unit": r.test.unit,
                   "reference": f"{r.test.ref_low}–{r.test.ref_high}", "flag": flag, "interpretation": note}
            rows.append(row)
            if flag in ("LL", "HH"):
                criticals.append(row)
            if flag != "N":
                abnormal.append(row)
                follow_up.append(note)
        n_abn = len(abnormal)
        patient_summary = {
            "en": ("All your results are within the normal range." if not n_abn else
                   f"{n_abn} of your results are outside the normal range. Your doctor will discuss them with you."),
            "sr-Latn": ("Svi Vaši rezultati su u granicama normale." if not n_abn else
                        f"{n_abn} rezultat(a) je van referentnih vrednosti. Vaš lekar će ih razmotriti sa Vama."),
        }
        patient_summary["sr-Cyrl"] = kb.latin_to_cyrillic(patient_summary["sr-Latn"])
        output = {"order_id": order.id, "patient_id": order.patient_id, "results": rows, "critical": criticals,
                  "abnormal_count": n_abn, "follow_up": list(dict.fromkeys(follow_up)),
                  "patient_summary": patient_summary,
                  "escalation": "CRITICAL VALUES: notify the responsible physician immediately and document the call."
                  if criticals else None}
        used_llm = False
        if abnormal:
            text = ctx.llm.complete(
                "Write a concise clinician-facing interpretation (max 120 words) of these lab results, "
                f"considering them together:\n{[{k: r[k] for k in ('test', 'value', 'unit', 'reference', 'flag')} for r in abnormal]}"
            )
            if text:
                output["clinical_narrative"] = text.strip()
                used_llm = True
        summary = f"{len(rows)} result(s): {n_abn} abnormal, {len(criticals)} critical."
        return AgentResult(output, summary, used_llm=used_llm)
