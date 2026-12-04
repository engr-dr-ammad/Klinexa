from datetime import datetime, timedelta


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["agents"] >= 11


def test_auth_required_and_bad_login(client):
    assert client.get("/api/patients").status_code == 401
    r = client.post("/api/auth/login", data={"username": "admin@klinexa.rs", "password": "wrong"})
    assert r.status_code == 401


def test_me(client, doctor):
    r = client.get("/api/auth/me", headers=doctor)
    assert r.json()["role"] == "doctor"


def test_patient_crud_and_search(client, reception):
    r = client.post("/api/patients", headers=reception, json={
        "first_name": "Petar", "last_name": "Testović", "date_of_birth": "1980-05-01", "sex": "M",
        "phone": "+381 64 111 2222", "allergies": "penicillin", "gdpr_consent": True})
    assert r.status_code == 201, r.text
    p = r.json()
    assert p["mrn"].startswith("KX-") and p["age"] >= 44 and p["consent_date"]
    r = client.get("/api/patients", headers=reception, params={"q": "Testović"})
    assert r.json()["total"] == 1
    r = client.patch(f"/api/patients/{p['id']}", headers=reception, json={"city": "Niš"})
    assert r.json()["city"] == "Niš"


def test_rbac_pharmacist_cannot_create_encounter(client, pharmacist):
    r = client.post("/api/encounters", headers=pharmacist, json={"patient_id": 1})
    assert r.status_code == 403


def test_appointment_conflict(client, reception):
    start = (datetime.now() + timedelta(days=30)).replace(hour=9, minute=0, second=0, microsecond=0)
    body = {"patient_id": 1, "doctor_id": 2, "start_time": start.isoformat(), "duration_minutes": 30}
    assert client.post("/api/appointments", headers=reception, json=body).status_code == 201
    body["start_time"] = (start + timedelta(minutes=15)).isoformat()
    assert client.post("/api/appointments", headers=reception, json=body).status_code == 409


def test_encounter_sign_locks(client, doctor):
    enc = client.post("/api/encounters", headers=doctor, json={"patient_id": 1, "chief_complaint": "Cough"}).json()
    r = client.post(f"/api/encounters/{enc['id']}/diagnoses", headers=doctor,
                    json={"icd10_code": "j20.9", "description": "Acute bronchitis", "is_primary": True})
    assert r.json()["diagnoses"][0]["icd10_code"] == "J20.9"
    assert client.post(f"/api/encounters/{enc['id']}/sign", headers=doctor).json()["status"] == "signed"
    assert client.patch(f"/api/encounters/{enc['id']}", headers=doctor, json={"plan": "x"}).status_code == 409


def test_lab_flow_flags(client, doctor, lab):
    tests = {t["code"]: t["id"] for t in client.get("/api/labs/tests", headers=doctor).json()}
    order = client.post("/api/labs/orders", headers=doctor, json={"patient_id": 1, "test_ids": [tests["K"], tests["GLU"]]}).json()
    r = client.post(f"/api/labs/orders/{order['id']}/results", headers=lab,
                    json=[{"test_id": tests["K"], "value": 6.8}, {"test_id": tests["GLU"], "value": 5.0}])
    flags = {x["test_name"]: x["flag"] for x in r.json()["results"]}
    assert flags == {"Potassium": "HH", "Glucose (fasting)": "N"}
    assert r.json()["status"] == "resulted"
    assert client.post(f"/api/labs/orders/{order['id']}/verify", headers=lab).json()["status"] == "verified"


def test_pharmacy_dispense_fefo(client, doctor, pharmacist):
    meds = {m["name"]: m for m in client.get("/api/pharmacy/medications", headers=pharmacist).json()}
    amox = meds["Amoxicillin"]
    client.post(f"/api/pharmacy/medications/{amox['id']}/batches", headers=pharmacist,
                json={"batch_number": "EARLY", "quantity": 10, "expiry_date": "2027-01-31"})
    enc = client.post("/api/encounters", headers=doctor, json={"patient_id": 3}).json()
    rx = client.post(f"/api/encounters/{enc['id']}/prescriptions", headers=doctor,
                     json={"drug_name": "Amoxicillin 500 mg", "medication_id": amox["id"], "quantity": 4}).json()
    r = client.post(f"/api/pharmacy/prescriptions/{rx['id']}/dispense", headers=pharmacist)
    assert r.json()["status"] == "dispensed"
    after = client.get(f"/api/pharmacy/medications?q=Amoxicillin", headers=pharmacist).json()[0]
    assert after["stock_quantity"] == amox["stock_quantity"] + 10 - 4
    batches = client.get(f"/api/pharmacy/medications/{amox['id']}/batches", headers=pharmacist).json()
    assert {b["batch_number"]: b["quantity"] for b in batches}["EARLY"] == 6


def test_billing_lifecycle(client, billing):
    inv = client.post("/api/billing/invoices", headers=billing, json={
        "patient_id": 1, "items": [{"description": "Consultation", "quantity": 1, "unit_price": 3000},
                                   {"description": "ECG", "quantity": 1, "unit_price": 1500}]}).json()
    assert inv["total"] == 4500 and inv["status"] == "draft"
    assert client.post(f"/api/billing/invoices/{inv['id']}/payments", headers=billing, json={"amount": 100}).status_code == 409
    client.post(f"/api/billing/invoices/{inv['id']}/issue", headers=billing)
    r = client.post(f"/api/billing/invoices/{inv['id']}/payments", headers=billing, json={"amount": 2000})
    assert r.json()["status"] == "partially_paid"
    assert client.post(f"/api/billing/invoices/{inv['id']}/payments", headers=billing, json={"amount": 9999}).status_code == 422
    r = client.post(f"/api/billing/invoices/{inv['id']}/payments", headers=billing, json={"amount": 2500})
    assert r.json()["status"] == "paid"


def test_crm_campaign_respects_consent(client, admin):
    camp = client.post("/api/crm/campaigns", headers=admin, json={
        "name": "Flu vaccine", "channel": "sms", "message": "Poštovani {first_name}, vakcina protiv gripa je dostupna."}).json()
    sent = client.post(f"/api/crm/campaigns/{camp['id']}/send", headers=admin).json()
    assert sent["status"] == "sent"
    comms = client.get("/api/crm/communications", headers=admin, params={"status": "queued"}).json()
    assert len([c for c in comms if c["source"] == "campaign"]) == sent["recipients"]


def test_dashboard(client, admin):
    d = client.get("/api/analytics/dashboard", headers=admin).json()
    assert d["patients_total"] > 0 and len(d["revenue_by_day"]) == 14
    assert d["labs_critical_unverified"] >= 1


def test_gdpr_export_and_anonymize(client, admin, reception):
    p = client.post("/api/patients", headers=reception, json={"first_name": "Erase", "last_name": "Me", "phone": "1"}).json()
    assert client.post("/api/compliance/requests", headers=admin,
                       json={"patient_id": p["id"], "request_type": "erasure"}).status_code == 201
    export = client.get(f"/api/compliance/patients/{p['id']}/export", headers=admin).json()
    assert export["patient"]["first_name"] == "Erase"
    assert client.post(f"/api/compliance/patients/{p['id']}/anonymize", headers=admin).status_code == 200
    got = client.get(f"/api/patients/{p['id']}", headers=admin).json()
    assert got["is_anonymized"] and got["phone"] is None
    audit = client.get("/api/compliance/audit", headers=admin, params={"entity": "patient", "entity_id": str(p["id"])}).json()
    assert {"export", "anonymize", "create"} <= {a["action"] for a in audit}
    assert client.get("/api/compliance/audit", headers=reception).status_code == 403


def test_receptionist_cannot_read_clinical_notes(client, reception):
    assert client.get("/api/encounters", headers=reception).status_code == 403
    assert client.get("/api/labs/orders", headers=reception).status_code == 403
    tl = client.get("/api/patients/1/timeline", headers=reception).json()
    assert all(e["detail"] is None for e in tl if e["kind"] in ("encounter", "lab", "prescription"))


def test_login_lockout(client):
    for _ in range(5):
        assert client.post("/api/auth/login", data={"username": "nobody@x.rs", "password": "bad"}).status_code == 401
    assert client.post("/api/auth/login", data={"username": "nobody@x.rs", "password": "bad"}).status_code == 429
