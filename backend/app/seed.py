"""Demo data for a Serbian multi-specialty clinic. Run automatically on first start when KLINEXA_SEED_DEMO=true,
or manually: `python -m app.seed`."""
import random
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import settings
from .database import Base, SessionLocal, engine
from .models import (
    Appointment,
    Communication,
    Department,
    Diagnosis,
    Encounter,
    Invoice,
    InvoiceItem,
    LabOrder,
    LabResult,
    LabTest,
    Medication,
    Patient,
    Payment,
    Prescription,
    ServiceItem,
    Shift,
    StockBatch,
    StockMovement,
    User,
)
from .routers.labs import compute_flag
from .security import hash_password
from .utils import recalc_invoice

DEMO_PASSWORD = "Klinexa2026!"

DEPARTMENTS = [("General Practice", "GP"), ("Cardiology", "CARD"), ("Internal Medicine", "INT"), ("Pediatrics", "PED"),
               ("Laboratory", "LAB"), ("Pharmacy", "PHA"), ("Administration", "ADM")]

USERS = [
    ("admin@klinexa.rs", "Ammad Aslam", "admin", None, "ADM"),
    ("ana.jovanovic@klinexa.rs", "Dr Ana Jovanović", "doctor", "General Practice", "GP"),
    ("marko.petrovic@klinexa.rs", "Dr Marko Petrović", "doctor", "Cardiology", "CARD"),
    ("jelena.nikolic@klinexa.rs", "Dr Jelena Nikolić", "doctor", "Internal Medicine", "INT"),
    ("milica.ilic@klinexa.rs", "Milica Ilić", "nurse", None, "GP"),
    ("stefan.markovic@klinexa.rs", "Stefan Marković", "receptionist", None, "ADM"),
    ("ivana.djordjevic@klinexa.rs", "Ivana Đorđević", "pharmacist", None, "PHA"),
    ("nikola.stojanovic@klinexa.rs", "Nikola Stojanović", "lab_tech", None, "LAB"),
    ("tamara.popovic@klinexa.rs", "Tamara Popović", "billing", None, "ADM"),
    ("dragan.kostic@klinexa.rs", "Dragan Kostić", "manager", None, "ADM"),
]

SERVICES = [
    ("CONS-GP", "General practitioner consultation", "consultation", 3000),
    ("CONS-SPEC", "Specialist consultation", "consultation", 5000),
    ("CONS-FU", "Follow-up consultation", "consultation", 2000),
    ("TELE", "Telemedicine consultation", "consultation", 2500),
    ("ECG", "12-lead ECG", "diagnostics", 1500),
    ("US-ABD", "Abdominal ultrasound", "diagnostics", 4500),
    ("SPIRO", "Spirometry", "diagnostics", 2500),
    ("INJ", "Intramuscular injection", "procedure", 500),
    ("VAC", "Vaccination (administration)", "procedure", 800),
    ("DRESS", "Wound dressing", "procedure", 900),
]

LAB_TESTS = [
    ("GLU", "Glucose (fasting)", "1558-6", "mmol/L", 3.9, 6.1, 2.5, 25, 250),
    ("HBA1C", "Haemoglobin A1c", "4548-4", "%", 4.0, 5.6, None, None, 1200),
    ("HGB", "Haemoglobin", "718-7", "g/L", 120, 170, 70, 200, 300),
    ("WBC", "White blood cells", "6690-2", "×10⁹/L", 4.0, 10.0, 2.0, 30, 300),
    ("PLT", "Platelets", "777-3", "×10⁹/L", 150, 400, 50, 1000, 300),
    ("CRP", "C-reactive protein", "1988-5", "mg/L", 0, 5, None, None, 700),
    ("CREA", "Creatinine", "2160-0", "µmol/L", 60, 110, None, 500, 300),
    ("UREA", "Urea", None, "mmol/L", 2.5, 7.5, None, None, 300),
    ("K", "Potassium", "2823-3", "mmol/L", 3.5, 5.1, 2.8, 6.2, 350),
    ("NA", "Sodium", "2951-2", "mmol/L", 136, 145, 120, 160, 350),
    ("TSH", "Thyroid-stimulating hormone", "3016-3", "mIU/L", 0.4, 4.0, None, None, 1100),
    ("CHOL", "Total cholesterol", "2093-3", "mmol/L", 0, 5.2, None, None, 300),
    ("LDL", "LDL cholesterol", "13457-7", "mmol/L", 0, 3.0, None, None, 400),
    ("ALT", "Alanine aminotransferase", "1742-6", "U/L", 0, 40, None, None, 300),
    ("TROP", "Troponin I (high-sensitivity)", "89579-7", "ng/L", 0, 34, None, 100, 2500),
    ("FERR", "Ferritin", "2276-4", "µg/L", 30, 300, None, None, 1300),
]

MEDICATIONS = [
    ("Amoxicillin", "amoxicillin", "J01CA04", "capsule", "500 mg", 18, 200, 50, "Hemofarm"),
    ("Ibuprofen", "ibuprofen", "M01AE01", "tablet", "400 mg", 9, 300, 80, "Galenika"),
    ("Paracetamol", "paracetamol", "N02BE01", "tablet", "500 mg", 5, 400, 100, "Galenika"),
    ("Metformin", "metformin", "A10BA02", "tablet", "850 mg", 7, 25, 60, "Hemofarm"),
    ("Enalapril", "enalapril", "C09AA02", "tablet", "10 mg", 6, 150, 50, "Zdravlje Actavis"),
    ("Amlodipine", "amlodipine", "C08CA01", "tablet", "5 mg", 8, 120, 40, "Krka"),
    ("Atorvastatin", "atorvastatin", "C10AA05", "tablet", "20 mg", 14, 90, 40, "Pfizer"),
    ("Warfarin", "warfarin", "B01AA03", "tablet", "5 mg", 11, 12, 20, "Galenika"),
    ("Bisoprolol", "bisoprolol", "C07AB07", "tablet", "5 mg", 10, 80, 30, "Hemofarm"),
    ("Pantoprazole", "pantoprazole", "A02BC02", "tablet", "40 mg", 12, 110, 40, "Takeda"),
    ("Azithromycin", "azithromycin", "J01FA10", "tablet", "500 mg", 45, 40, 20, "Pliva"),
    ("Sertraline", "sertraline", "N06AB06", "tablet", "50 mg", 16, 60, 20, "Pfizer"),
    ("Levothyroxine", "levothyroxine", "H03AA01", "tablet", "50 mcg", 7, 0, 30, "Merck"),
    ("Salbutamol inhaler", "salbutamol", "R03AC02", "inhaler", "100 mcg/dose", 320, 35, 10, "GSK"),
]

FIRST_M = ["Miloš", "Nikola", "Stefan", "Luka", "Dušan", "Vuk", "Aleksandar", "Petar", "Đorđe", "Lazar", "Jovan", "Bojan"]
FIRST_F = ["Jelena", "Marija", "Ana", "Milica", "Teodora", "Sanja", "Ivana", "Katarina", "Dragana", "Mina", "Ljiljana", "Snežana"]
LAST = ["Jovanović", "Petrović", "Nikolić", "Marković", "Đorđević", "Stojanović", "Ilić", "Stanković", "Pavlović",
        "Milošević", "Popović", "Živković", "Todorović", "Kovačević", "Lazić", "Mitrović", "Ristić", "Savić"]
CITIES = ["Beograd", "Novi Sad", "Niš", "Kragujevac", "Subotica", "Čačak", "Zrenjanin"]
CONDITIONS = ["hypertension", "type 2 diabetes", "hyperlipidemia", "asthma", "hypothyroidism", "COPD",
              "atrial fibrillation", "chronic kidney disease"]
ALLERGIES = ["penicillin", "sulfa", "aspirin", "latex", "pollen"]

VISIT_TEMPLATES = [
    ("Sore throat and fever", "Sore throat for 3 days, fever up to 38.5.", "Throat erythematous, tonsils enlarged. Temp 38.2 C.",
     "Acute tonsillitis", "Azithromycin 500 mg once daily for 3 days, fluids, paracetamol for fever. Follow up if not better in 5 days.",
     [("J03.9", "Acute tonsillitis, unspecified")]),
    ("Blood pressure control", "Hypertension follow-up, occasional headaches.", "BP 150/95, pulse 78. Heart sounds regular.",
     "Essential hypertension, suboptimally controlled", "Increase enalapril to 20 mg. Home BP monitoring. ECG done. Follow up in 4 weeks.",
     [("I10", "Essential (primary) hypertension")]),
    ("Diabetes review", "Type 2 diabetes review, more thirst lately.", "BP 135/85, weight 92 kg.",
     "Type 2 diabetes mellitus, glycaemic control to be checked", "HbA1c and lipids ordered. Continue metformin. Dietary advice.",
     [("E11.9", "Type 2 diabetes mellitus without complications")]),
    ("Cough", "Productive cough for one week, no fever.", "Lungs: scattered rhonchi, SpO2 97%.",
     "Acute bronchitis", "Symptomatic treatment, hydration. Return if fever or dyspnoea.", [("J20.9", "Acute bronchitis, unspecified")]),
    ("Low back pain", "Low back pain after lifting, 5 days.", "Paravertebral muscle tenderness, no neurological deficit.",
     "Mechanical low back pain", "Ibuprofen 400 mg three times daily for 5 days, activity as tolerated.", [("M54.5", "Low back pain")]),
    ("Palpitations", "Intermittent palpitations for 2 weeks.", "Pulse irregular 96, BP 130/80. ECG: atrial fibrillation.",
     "Atrial fibrillation", "Bisoprolol 5 mg. Anticoagulation discussed. TSH ordered. Cardiology follow-up.",
     [("I48.9", "Atrial fibrillation and atrial flutter, unspecified")]),
]


def seed(db: Session) -> None:
    if db.scalar(select(User.id).limit(1)):
        return
    rnd = random.Random(42)
    now = datetime.now().replace(second=0, microsecond=0)
    today = now.replace(hour=0, minute=0)

    deps = {code: Department(name=name, code=code) for name, code in DEPARTMENTS}
    db.add_all(deps.values())
    db.flush()
    pw = hash_password(DEMO_PASSWORD)
    users = {}
    for email, name, role, spec, dep in USERS:
        u = User(email=email, full_name=name, role=role, specialty=spec, department_id=deps[dep].id, password_hash=pw,
                 language="sr-Latn" if role != "admin" else "en", license_number=f"LK-{rnd.randint(10000, 99999)}" if role == "doctor" else None)
        db.add(u)
        users[email] = u
    db.flush()
    doctors = [u for u in users.values() if u.role == "doctor"]

    for code, name, cat, price in SERVICES:
        db.add(ServiceItem(code=code, name=name, category=cat, price=price))
    tests = {}
    for code, name, loinc, unit, lo, hi, clo, chi, price in LAB_TESTS:
        t = LabTest(code=code, name=name, loinc=loinc, unit=unit, ref_low=lo, ref_high=hi, critical_low=clo, critical_high=chi, price=price)
        db.add(t)
        tests[code] = t
    meds = []
    for name, generic, atc, form, strength, price, stock, reorder, supplier in MEDICATIONS:
        m = Medication(name=name, generic_name=generic, atc_code=atc, form=form, strength=strength, unit_price=price,
                       stock_quantity=stock, reorder_level=reorder, supplier=supplier)
        if stock:
            expiry = date.today() + timedelta(days=rnd.choice([25, 60, 200, 400, 600]))
            m.batches.append(StockBatch(batch_number=f"B{rnd.randint(100000, 999999)}", quantity=stock, expiry_date=expiry))
        db.add(m)
        meds.append(m)
    db.flush()
    for m in meds:  # 30-day dispensing history for forecasting
        for _ in range(rnd.randint(2, 8)):
            db.add(StockMovement(medication_id=m.id, quantity=-rnd.randint(5, 25), reason="dispense",
                                 created_at=now - timedelta(days=rnd.randint(1, 29))))

    patients = []
    for i in range(30):
        sex = rnd.choice(["M", "F"])
        first = rnd.choice(FIRST_M if sex == "M" else FIRST_F)
        last = rnd.choice(LAST)
        age = rnd.randint(3, 88)
        conds = rnd.sample(CONDITIONS, k=rnd.choice([0, 0, 1, 1, 2])) if age > 30 else []
        p = Patient(
            mrn=f"KX-{now.year}-{i + 1:06d}", first_name=first, last_name=last, sex=sex,
            date_of_birth=date.today() - timedelta(days=age * 365 + rnd.randint(0, 364)),
            national_id=None, insurance_provider=rnd.choice(["RFZO", "RFZO", "RFZO", "Generali Osiguranje", None]),
            phone=f"+381 6{rnd.randint(0, 9)} {rnd.randint(100, 999)} {rnd.randint(1000, 9999)}",
            email=f"{first.lower().replace('š', 's').replace('đ', 'dj').replace('č', 'c').replace('ć', 'c').replace('ž', 'z')}.{i}@example.rs",
            address=f"Ulica {rnd.randint(1, 120)}", city=rnd.choice(CITIES), blood_type=rnd.choice(["A+", "0+", "B+", "AB+", "A-", "0-"]),
            allergies=", ".join(rnd.sample(ALLERGIES, k=rnd.choice([0, 0, 0, 1]))) or None,
            chronic_conditions=", ".join(conds) or None,
            current_medications=", ".join({"hypertension": "enalapril", "type 2 diabetes": "metformin", "atrial fibrillation": "warfarin",
                                           "hyperlipidemia": "atorvastatin", "hypothyroidism": "levothyroxine"}.get(c, "") for c in conds if c in
                                          ("hypertension", "type 2 diabetes", "atrial fibrillation", "hyperlipidemia", "hypothyroidism")) or None,
            preferred_language=rnd.choice(["sr-Latn", "sr-Latn", "sr-Cyrl", "en"]), preferred_channel=rnd.choice(["sms", "sms", "email", "viber"]),
            gdpr_consent=True, marketing_consent=rnd.random() < 0.6, consent_date=now - timedelta(days=rnd.randint(30, 700)),
            created_at=now - timedelta(days=rnd.randint(0, 700)),
        )
        if p.insurance_provider == "RFZO":
            p.insurance_number = str(rnd.randint(10**10, 10**11 - 1))
        db.add(p)
        patients.append(p)
    db.flush()

    # past visits with encounters, labs, invoices
    for k in range(40):
        p = rnd.choice(patients)
        doc = rnd.choice(doctors)
        start = today - timedelta(days=rnd.randint(1, 120)) + timedelta(hours=rnd.randint(8, 15), minutes=rnd.choice([0, 30]))
        status = "no_show" if rnd.random() < 0.12 else "completed"
        appt = Appointment(patient_id=p.id, doctor_id=doc.id, start_time=start, end_time=start + timedelta(minutes=30),
                           status=status, type="consultation", created_at=start - timedelta(days=rnd.randint(1, 20)))
        db.add(appt)
        db.flush()
        if status != "completed":
            continue
        cc, subj, obj, assess, plan, dxs = rnd.choice(VISIT_TEMPLATES)
        enc = Encounter(patient_id=p.id, doctor_id=doc.id, appointment_id=appt.id, date=start, chief_complaint=cc,
                        subjective=subj, objective=obj, assessment=assess, plan=plan, status="signed", signed_at=start + timedelta(minutes=25),
                        vitals={"bp_systolic": rnd.randint(110, 160), "bp_diastolic": rnd.randint(70, 100), "heart_rate": rnd.randint(60, 100)})
        for i, (code, desc) in enumerate(dxs):
            enc.diagnoses.append(Diagnosis(icd10_code=code, description=desc, is_primary=i == 0))
        db.add(enc)
        db.flush()
        if "Azithromycin" in plan:
            db.add(Prescription(encounter_id=enc.id, patient_id=p.id, prescriber_id=doc.id, drug_name="Azithromycin 500 mg",
                                dosage="500 mg", frequency="once daily", duration_days=3, quantity=3, status="dispensed", created_at=start))
        items = [InvoiceItem(code="CONS-SPEC" if doc.specialty != "General Practice" else "CONS-GP",
                             description="Consultation", quantity=1, unit_price=5000 if doc.specialty != "General Practice" else 3000)]
        if "HbA1c" in plan or "TSH" in plan or k % 4 == 0:
            order = LabOrder(patient_id=p.id, encounter_id=enc.id, ordered_by=doc.id, status="verified", created_at=start)
            codes = ["HBA1C", "GLU", "LDL"] if "HbA1c" in plan else ["TSH", "K", "CREA"] if "TSH" in plan else ["HGB", "WBC", "CRP"]
            for c in codes:
                t = tests[c]
                lo, hi = t.ref_low or 0, t.ref_high or 10
                value = round(rnd.uniform(lo * 0.85, hi * 1.35), 1)
                order.results.append(LabResult(test_id=t.id, value=value, flag=compute_flag(t, value), resulted_at=start + timedelta(hours=5)))
                items.append(InvoiceItem(code=f"LAB-{c}", description=f"Lab: {t.name}", quantity=1, unit_price=t.price))
            db.add(order)
        inv = Invoice(number=f"INV-{start.year}-{k + 1:06d}", patient_id=p.id, encounter_id=enc.id,
                      payer="rfzo" if p.insurance_provider == "RFZO" else "self", currency=settings.DEFAULT_CURRENCY,
                      status="issued", issued_at=start, due_date=(start + timedelta(days=15)).date(), created_at=start)
        inv.items = items
        if rnd.random() < 0.75:
            inv.payments.append(Payment(amount=0, method=rnd.choice(["card", "cash", "insurance"]), paid_at=start + timedelta(days=rnd.randint(0, 10))))
        recalc_invoice(inv, settings.VAT_RATE)
        if inv.payments:
            inv.payments[0].amount = inv.total
            recalc_invoice(inv, settings.VAT_RATE)
        db.add(inv)

    # today's and upcoming appointments
    reasons = ["Control visit", "Blood pressure check", "Cough", "Lab results review", "Headache", "Diabetes review", "Check-up"]
    for d in range(0, 8):
        for doc in doctors:
            for slot in rnd.sample(range(16), k=rnd.randint(3, 7)):
                start = today + timedelta(days=d, hours=8, minutes=30 * slot)
                p = rnd.choice(patients)
                db.add(Appointment(patient_id=p.id, doctor_id=doc.id, start_time=start, end_time=start + timedelta(minutes=30),
                                   status=rnd.choice(["scheduled", "confirmed"]) if start > now else "completed",
                                   type=rnd.choice(["consultation", "follow_up"]), reason=rnd.choice(reasons),
                                   channel="telemedicine" if rnd.random() < 0.15 else "in_person",
                                   created_at=start - timedelta(days=rnd.randint(1, 30))))

    # an open encounter today and a pending critical lab for demos
    p0 = patients[0]
    db.add(Encounter(patient_id=p0.id, doctor_id=doctors[0].id, date=now, chief_complaint="Fatigue", status="open"))
    crit = LabOrder(patient_id=patients[1].id, ordered_by=doctors[1].id, status="resulted", priority="urgent", created_at=now)
    for code, value in (("K", 6.5), ("CREA", 180), ("HGB", 118)):
        crit.results.append(LabResult(test_id=tests[code].id, value=value, flag=compute_flag(tests[code], value), resulted_at=now))
    db.add(crit)

    for u in users.values():
        if u.role in ("doctor", "nurse", "receptionist"):
            for d in range(5):
                s = today + timedelta(days=d, hours=8)
                db.add(Shift(user_id=u.id, start=s, end=s + timedelta(hours=8), location="Main clinic"))
    db.add(Communication(patient_id=patients[2].id, channel="sms", body="Poštovani, podsećamo Vas na termin sutra u 10:00.",
                         status="sent", sent_at=now - timedelta(days=1), source="manual"))
    db.commit()


def init_db(with_demo: bool | None = None) -> None:
    import os

    Base.metadata.create_all(bind=engine)
    if with_demo if with_demo is not None else settings.SEED_DEMO_DATA:
        with SessionLocal() as db:
            seed(db)
        return
    # production bootstrap: create the first administrator from environment variables
    email, password = os.getenv("KLINEXA_ADMIN_EMAIL"), os.getenv("KLINEXA_ADMIN_PASSWORD")
    if email and password:
        with SessionLocal() as db:
            if not db.scalar(select(User.id).limit(1)):
                db.add(User(email=email.lower(), full_name="Administrator", role="admin", password_hash=hash_password(password)))
                db.commit()


if __name__ == "__main__":
    init_db(with_demo=True)
    print(f"Database initialised. Demo login: admin@klinexa.rs / {DEMO_PASSWORD}")
