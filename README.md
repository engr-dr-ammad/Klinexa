# Klinexa (Клинекса)

**Smart support for doctors · Pametna podrška za lekare**

Klinexa is an AI-powered medical ERP and CRM for clinics, polyclinics and hospitals in Serbia and the EU.
It brings the electronic health record, scheduling, laboratory, pharmacy, billing, patient CRM and compliance
into one system. Eleven AI agents work across all of them, and a clinician approves every change they propose.

![Klinexa dashboard](docs/screenshots/dashboard.png)

## Why Klinexa

Klinexa takes ideas from the leading systems and goes further where clinics in this region need it:

| Capability | Inspired by | What Klinexa adds |
|---|---|---|
| EHR, SOAP notes, e-prescribing | Epic, Oracle Health, OpenEMR | An ambient AI scribe that writes the note in English **or Serbian** |
| Patient 360° and CRM | Salesforce Health Cloud | Consent-aware campaigns and messages in Serbian Latin **and Cyrillic** |
| Revenue cycle | athenahealth | A billing agent that knows RFZO, LBO and private insurers and flags coding gaps |
| Pharmacy and inventory | Odoo, hospital ERPs | First-expiry-first-out batches and a forecasting agent that drafts purchase orders |
| Clinical decision support | Epic CDS, UpToDate-style alerts | Deterministic safety checks (allergies, interactions, Beers criteria, renal flags) that run even without an LLM |
| Population health | Epic Healthy Planet | A care-gap agent that finds overdue HbA1c, lipid, kidney, TSH and BP reviews |
| Compliance | — | GDPR / Serbian ZZPL tooling built in: audit trail, export, anonymisation; EU AI Act-style human oversight |

## The AI agents

| Agent | What it does | Writes to records? |
|---|---|---|
| ✦ **Copilot** | Answers questions in plain English or Serbian and routes them to the right tool or agent | Only through the other agents |
| ✦ **Ambient Clinical Scribe** | Turns a transcript or dictation into a SOAP note, extracts vitals and suggests ICD-10 codes | After approval |
| ✦ **Emergency Triage** | Five-level acuity (ESI/Manchester style) from symptoms and vitals, with red flags in EN/SR | No |
| ✦ **Clinical Decision Support** | Allergies, drug–drug interactions, duplicate therapy, Beers criteria, renal flags, differential diagnosis | No |
| ✦ **Medical Coding (ICD-10)** | Suggests WHO ICD-10 codes with negation handling (e.g. "no diabetes", "negira bol") | After approval |
| ✦ **Lab Result Interpreter** | Explains results, escalates critical values, writes a patient-friendly summary in EN/SR | No |
| ✦ **Revenue Cycle / Billing** | Builds the invoice from an encounter, chooses the payer and flags claim problems | After approval |
| ✦ **Pharmacy Inventory Optimizer** | Low stock, expiring batches, demand forecast, draft purchase order | After approval |
| ✦ **Smart Scheduling** | Free slots, no-show risk prediction, books the first suitable slot | After approval |
| ✦ **Patient Engagement** | Reminders, recalls, follow-ups and payment notices in the patient's language and channel | After approval |
| ✦ **Population Health / Care Gaps** | Finds chronic patients overdue for monitoring and creates recall tasks | After approval |

**Human in the loop.** Agents never change a record on their own. Each run is logged with its inputs, outputs,
engine and duration. Proposed changes wait in *pending review* until the person who ran the agent (or a manager)
approves or rejects them.

**Works offline.** By default every agent runs on Klinexa's built-in clinical rule engine, and no patient data
leaves your server. If you connect an LLM (Anthropic Claude or OpenAI), it improves the narrative, extraction and
routing. Safety-critical checks always stay deterministic. Details: [docs/AGENTS.md](docs/AGENTS.md).

![AI scribe](docs/screenshots/ai-scribe.png)

## Modules

- **Patients:** master patient index with MRN, JMBG, RFZO/LBO, allergies, chronic conditions, consent and a 360° timeline
- **Appointments:** day view per doctor, conflict detection, check-in workflow, telemedicine flag
- **Clinical:** SOAP encounters, vitals, ICD-10 diagnoses, e-prescriptions with a required safety check, sign and lock
- **Laboratory:** test catalogue with LOINC codes, orders, results with automatic L/H and critical flags, verification
- **Pharmacy:** formulary (ATC), batches with expiry dates, first-expiry-first-out dispensing, stock movements
- **Billing:** service catalogue, invoices, payments, payer split (self / RFZO / private insurance), receivables
- **CRM:** tasks, communications (SMS / Viber / e-mail), consent-aware segmented campaigns
- **Staff:** users with 8 roles, departments, shifts
- **Analytics:** KPIs, revenue, no-show rate, clinic load, top diagnoses
- **Compliance:** full audit log, data-subject requests, GDPR export (Art. 15/20), anonymisation (Art. 17)
- **Languages:** English, Srpski (latinica), Српски (ћирилица)

## Quick start

### Deploy to Render (public demo)

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/engr-dr-ammad/klinexa)

Creates the web app and a PostgreSQL database in Render's Frankfurt region from [`render.yaml`](render.yaml),
with demo data. The Blueprint uses Render's free tier: the app sleeps after 15 minutes without visitors (the
first page load then takes about a minute) and Render deletes the free database after 30 days. For an always-on
demo, change both `plan: free` lines to the paid plans noted in the file (about $13/month). Use demo data only: read
[docs/COMPLIANCE.md](docs/COMPLIANCE.md) before storing real patient data.

### Run it on GitHub (no installation)

[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/engr-dr-ammad/klinexa?quickstart=1)

1. Click the button and choose **Create codespace**.
2. Wait about 2–3 minutes while dependencies install and the web app builds.
3. Klinexa opens in a new browser tab on port 8000. If it doesn't, open the **Ports** tab and click the globe icon
   next to *Klinexa*.
4. Sign in with a demo account (see below).

The app runs on a cloud machine in your GitHub account. Its address is private to you unless you change the
port visibility. Personal GitHub accounts include free Codespaces hours each month. Stop the codespace when
you're done (**Codespaces → Stop**).

### Docker image

Every push to `main` publishes an image to the GitHub Container Registry:

```bash
docker run -p 8080:8000 -e KLINEXA_SECRET_KEY=change-me-to-a-long-random-string ghcr.io/engr-dr-ammad/klinexa:latest
# open http://localhost:8080
```

### Docker Compose with PostgreSQL (recommended for production)

```bash
cp .env.example .env              # set KLINEXA_SECRET_KEY and KLINEXA_ADMIN_* first
docker compose up --build
# open http://localhost:8080
```

### Local development with demo data

```bash
# API
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload            # http://localhost:8000/docs

# Web app (second terminal)
cd frontend
npm install
npm run dev                              # http://localhost:5173
```

On first start the database is seeded with a demo clinic. Sign in as `admin@klinexa.rs`,
`ana.jovanovic@klinexa.rs` (doctor), `stefan.markovic@klinexa.rs` (reception),
`ivana.djordjevic@klinexa.rs` (pharmacy), `nikola.stojanovic@klinexa.rs` (lab) or
`tamara.popovic@klinexa.rs` (billing). Every demo account uses the password `Klinexa2026!`.
Set `KLINEXA_SEED_DEMO=false` in production.

### Tests

```bash
cd backend && python -m pytest -q
```

## Architecture

```
React + TypeScript (Vite)  ──►  FastAPI REST API  ──►  PostgreSQL / SQLite
        EN · SR-Latn · SR-Cyrl        │
                                      ├─ RBAC (8 roles) + JWT + audit trail
                                      ├─ 12 domain modules
                                      └─ Agent runtime ──► rule engine (offline)
                                                       └─► Claude / OpenAI (optional)
```

More: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) · [docs/COMPLIANCE.md](docs/COMPLIANCE.md) · [docs/AGENTS.md](docs/AGENTS.md)

## Regulatory note

Klinexa's AI features support clinical judgement and do not replace it. Software that gives diagnostic or
therapeutic recommendations may be a **medical device under EU MDR 2017/745** (typically class IIa or higher) and a
**high-risk AI system under the EU AI Act**. In Serbia it falls under the rules on medical devices (ALIMS).
Before you use it with real patients you need a conformity assessment, a clinical evaluation, a quality management
system (ISO 13485) and risk management (ISO 14971). The built-in drug-interaction and ICD-10 knowledge bases are
starter sets: replace them with licensed, certified sources before going live. See [docs/COMPLIANCE.md](docs/COMPLIANCE.md).

## License

Copyright © 2026 Ammad Aslam. All rights reserved. See [LICENSE](LICENSE).
