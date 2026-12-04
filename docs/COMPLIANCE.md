# Compliance notes (Serbia and EU)

> This is engineering guidance, not legal advice. Get qualified regulatory and legal advice before selling
> or deploying Klinexa.

## Data protection: GDPR and Serbian ZZPL

Serbia's Personal Data Protection Law (*Zakon o zaštiti podataka o ličnosti*, 2018) closely follows the GDPR.
Health data is a special category (GDPR Art. 9, ZZPL Art. 17).

| Requirement | What Klinexa provides |
|---|---|
| Lawful basis and consent records | `gdpr_consent` and `marketing_consent` flags with a timestamp per patient |
| Data minimisation and need-to-know | RBAC. Clinical notes are restricted to clinical roles. Timelines are redacted for admin staff. |
| Accountability and audit | Append-only audit log of reads, changes, exports, logins and agent runs |
| Right of access and portability (Art. 15/20) | `GET /api/compliance/patients/{id}/export` (JSON) |
| Right to erasure (Art. 17) | `POST /api/compliance/patients/{id}/anonymize`. Identity is removed; medical records are kept pseudonymised as retention law requires. |
| Data-subject request register | `/api/compliance/requests` |
| Processors (Art. 28) | Offline AI by default. If you enable an LLM provider, sign a DPA with it and check where data is transferred. |
| Security of processing (Art. 32) | Hashed passwords, JWT expiry, login throttling, security headers. Add TLS, disk encryption and backups when you deploy. |

## AI: EU AI Act and MDR

- **Human oversight (AI Act Art. 14):** agents only *propose* changes. A person approves each one, and the
  approval is logged.
- **Transparency and record-keeping:** each `AgentRun` stores the input, output, engine (rule engine or which LLM),
  duration and reviewer.
- **Medical device status:** decision-support features (triage, CDS, lab interpretation, the scribe's coding
  suggestions) are likely software as a medical device under **MDR 2017/745, Rule 11** (class IIa or higher).
  Before you place them on the market:
  - Quality management system per ISO 13485, risk management per ISO 14971, software lifecycle per IEC 62304,
    usability per IEC 62366-1
  - Clinical evaluation and technical documentation, then a notified-body conformity assessment and CE marking
  - Registration with ALIMS for the Serbian market
- One option is to launch the non-clinical modules first (scheduling, billing, CRM, inventory, administrative
  Copilot). These usually fall outside the MDR. You can then certify the clinical agents in a later phase.

## Clinical content

The bundled ICD-10 subset, interaction rules, Beers list and reference ranges are **starter content for
development**. Replace them with licensed, validated sources and have them reviewed by clinicians.
