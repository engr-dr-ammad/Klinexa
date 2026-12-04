from datetime import date, timedelta

from app.agents import knowledge as kb
from app.agents.clinical import check_medications, extract_vitals, suggest_icd10


def run(client, headers, name, payload):
    r = client.post(f"/api/agents/{name}/run", headers=headers, json={"input": payload})
    assert r.status_code == 200, r.text
    return r.json()


# ---------------------------------------------------------------- unit: knowledge & rule engines
def test_transliteration():
    assert kb.latin_to_cyrillic("Ljubljana Njegoš Džep") == "Љубљана Његош Џеп"
    assert kb.latin_to_cyrillic("Zdravo {first_name}") == "Здраво {first_name}"


def test_icd_negation_and_serbian():
    codes = [c["code"] for c in suggest_icd10("Patient with hypertension, no diabetes")]
    assert "I10" in codes and "E11.9" not in codes
    assert suggest_icd10("Pacijent ima upala pluća")[0]["code"] == "J18.9"


def test_vitals_extraction():
    v = extract_vitals("BP 150/95, pulse 88, temperature 38.4 C, SpO2 94%")
    assert v == {"bp_systolic": 150, "bp_diastolic": 95, "heart_rate": 88, "temperature": 38.4, "spo2": 94}


def test_medication_safety_rules():
    alerts = check_medications(["ibuprofen", "amoxicillin"], ["warfarin"], ["penicillin"], age=72)
    kinds = {(a["type"], a["severity"]) for a in alerts}
    assert ("allergy", "contraindicated") in kinds
    assert ("interaction", "major") in kinds
    assert any(a["type"] == "geriatric" for a in alerts)
    assert alerts[0]["severity"] == "contraindicated"
    pde = check_medications(["sildenafil"], ["isosorbide mononitrate"], [], age=50)
    assert pde[0]["severity"] == "contraindicated"


# ---------------------------------------------------------------- API: agents
def test_agent_catalog(client, doctor):
    data = client.get("/api/agents", headers=doctor).json()
    names = {a["name"] for a in data["agents"]}
    assert {"clinical_scribe", "triage", "clinical_decision_support", "medical_coding", "lab_interpreter", "billing",
            "inventory", "scheduling", "patient_engagement", "care_gaps", "copilot"} <= names
    assert data["provider"] == "offline"


def test_triage_levels(client, doctor):
    assert run(client, doctor, "triage", {"symptoms": "crushing chest pain and sweating"})["output"]["level"] == 2
    assert run(client, doctor, "triage", {"symptoms": "dizzy", "spo2": 82})["output"]["level"] == 1
    assert run(client, doctor, "triage", {"symptoms": "needs prescription refill"})["output"]["level"] == 5
    assert run(client, doctor, "triage", {"symptoms": "bol u grudima"})["output"]["level"] == 2
    out = run(client, doctor, "triage", {"symptoms": "thoughts of suicide"})["output"]
    assert out["level"] == 2 and out["safety_notes"]


def test_scribe_writes_encounter_after_approval(client, doctor):
    enc = client.post("/api/encounters", headers=doctor, json={"patient_id": 4}).json()
    transcript = ("Patient complains of sore throat and fever for 3 days. On exam throat red, temperature 38.3 C, pulse 92. "
                  "Likely acute tonsillitis. Prescribe azithromycin and follow up in 5 days.")
    res = run(client, doctor, "clinical_scribe", {"transcript": transcript, "encounter_id": enc["id"]})
    assert res["status"] == "pending_review"
    soap = res["output"]["soap"]
    assert "tonsillitis" in soap["assessment"].lower() and "azithromycin" in soap["plan"].lower()
    assert res["output"]["vitals"]["heart_rate"] == 92
    approved = client.post(f"/api/agents/runs/{res['id']}/approve", headers=doctor).json()
    assert approved["status"] == "approved"
    enc2 = client.get(f"/api/encounters/{enc['id']}", headers=doctor).json()
    assert enc2["assessment"] and any(d["icd10_code"] == "J03.9" for d in enc2["diagnoses"])
    assert client.post(f"/api/agents/runs/{res['id']}/approve", headers=doctor).status_code == 409


def test_cds_with_patient(client, doctor, reception):
    p = client.post("/api/patients", headers=reception, json={
        "first_name": "Stara", "last_name": "Baka", "date_of_birth": (date.today() - timedelta(days=80 * 365)).isoformat(),
        "allergies": "sulfa", "current_medications": "warfarin"}).json()
    out = run(client, doctor, "clinical_decision_support",
              {"patient_id": p["id"], "medications": "co-trimoxazole, diazepam, ibuprofen", "symptoms": "cough and fever"})["output"]
    types = {a["type"] for a in out["alerts"]}
    assert {"allergy", "interaction", "geriatric"} <= types
    assert any(d["code"] == "J18.9" for d in out["differential_diagnosis"])


def test_lab_interpreter_critical(client, doctor):
    orders = client.get("/api/labs/orders", headers=doctor, params={"status": "resulted"}).json()
    crit = next(o for o in orders if any(r["flag"] == "HH" for r in o["results"]))
    out = run(client, doctor, "lab_interpreter", {"order_id": crit["id"]})["output"]
    assert out["critical"] and out["escalation"]
    assert "резултат" in out["patient_summary"]["sr-Cyrl"]


def test_billing_agent_creates_invoice(client, doctor, billing):
    enc = client.post("/api/encounters", headers=doctor, json={"patient_id": 5, "objective": "ECG performed, sinus rhythm"}).json()
    client.post(f"/api/encounters/{enc['id']}/diagnoses", headers=doctor, json={"icd10_code": "I10", "description": "HTN"})
    res = run(client, billing, "billing", {"encounter_id": enc["id"]})
    codes = {i["code"] for i in res["output"]["items"]}
    assert {"CONS-GP", "ECG"} <= codes
    approved = client.post(f"/api/agents/runs/{res['id']}/approve", headers=billing).json()
    inv_id = approved["output"]["executed_actions"][0]["invoice_id"]
    inv = client.get(f"/api/billing/invoices/{inv_id}", headers=billing).json()
    assert inv["total"] == 4500 and inv["status"] == "draft"


def test_inventory_agent(client, pharmacist):
    out = run(client, pharmacist, "inventory", {})
    names = [x["name"] for x in out["output"]["low_stock"]]
    assert any(n.startswith("Levothyroxine") for n in names) and any(n.startswith("Warfarin") for n in names)
    assert out["status"] == "pending_review"


def test_scheduling_and_booking(client, reception):
    day = (date.today() + timedelta(days=60)).isoformat()
    res = run(client, reception, "scheduling", {"doctor_id": 2, "date": day, "patient_id": 6, "duration": 30})
    assert res["output"]["free_slots"][0].endswith("08:00")
    approved = client.post(f"/api/agents/runs/{res['id']}/approve", headers=reception).json()
    assert approved["output"]["executed_actions"][0]["appointment_id"]
    res2 = run(client, reception, "scheduling", {"doctor_id": 2, "date": day})
    assert not res2["output"]["free_slots"][0].endswith("08:00")


def test_engagement_cyrillic(client, reception):
    p = client.post("/api/patients", headers=reception, json={
        "first_name": "Jovana", "last_name": "Cirilić", "phone": "+381601234567", "preferred_language": "sr-Cyrl"}).json()
    out = run(client, reception, "patient_engagement", {"patient_id": p["id"], "purpose": "recall"})
    assert out["output"]["message"].startswith("Поштовани/а Jovana")
    assert out["output"]["proposed_actions"][0]["type"] == "create_communication"


def test_care_gaps(client, doctor):
    out = run(client, doctor, "care_gaps", {})["output"]
    assert out["total_gaps"] >= 1


def test_copilot_routes(client, doctor):
    r = client.post("/api/agents/copilot", headers=doctor, json={"message": "What's on my schedule today?"}).json()
    assert r["output"]["tool"] == "todays_appointments"
    r = client.post("/api/agents/copilot", headers=doctor, json={"message": "check interaction: warfarin, ibuprofen"}).json()
    assert r["output"]["tool"] == "medication_check"
    assert r["output"]["data"]["output"]["alerts"]
    r = client.post("/api/agents/copilot", headers=doctor, json={"message": "triage: bol u grudima i znojenje"}).json()
    assert r["output"]["data"]["output"]["level"] == 2


def test_agent_rbac(client, reception):
    r = client.post("/api/agents/clinical_scribe/run", headers=reception, json={"input": {"transcript": "x"}})
    assert r.status_code == 403


def test_negation_is_word_bounded():
    # "verovatno" ends in "no" but is not a negation
    assert suggest_icd10("Verovatno hipertenzija.")[0]["code"] == "I10"
    assert suggest_icd10("Pacijent negira bol u grudima") == []


def test_agent_runs_are_private(client, doctor, reception):
    mine = run(client, doctor, "triage", {"symptoms": "cough"})
    assert client.get(f"/api/agents/runs/{mine['id']}", headers=reception).status_code == 404
    assert all(r["id"] != mine["id"] for r in client.get("/api/agents/runs", headers=reception).json())
