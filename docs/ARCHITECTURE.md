# Architecture

## Backend (`backend/`)

- **FastAPI** REST API, OpenAPI docs at `/docs`
- **SQLAlchemy 2** ORM. SQLite for development, PostgreSQL in production (`KLINEXA_DATABASE_URL`)
- **Auth:** OAuth2 password flow, JWT (HS256), PBKDF2-SHA256 password hashing (260k iterations),
  login throttling (5 failures per 15 minutes per account)
- **RBAC:** `admin`, `doctor`, `nurse`, `receptionist`, `pharmacist`, `lab_tech`, `billing`, `manager`.
  Clinical documentation is readable only on a need-to-know basis. Administrative roles see that an event
  happened, not its clinical content.
- **Audit:** every create, read of patient data, update, sign, export and agent run is logged with user and IP
- **Time:** naive local clinic time. Set `TZ` (for example `Europe/Belgrade`) on the server.

| Router | Prefix |
|---|---|
| auth | `/api/auth` |
| staff (users, departments, shifts) | `/api/staff` |
| patients (+ 360° timeline) | `/api/patients` |
| appointments | `/api/appointments` |
| encounters (SOAP, diagnoses, prescriptions) | `/api/encounters` |
| labs | `/api/labs` |
| pharmacy | `/api/pharmacy` |
| billing | `/api/billing` |
| crm | `/api/crm` |
| analytics | `/api/analytics` |
| compliance | `/api/compliance` |
| agents | `/api/agents` |

## Frontend (`frontend/`)

- React 18, TypeScript, Vite, React Router
- No UI framework: a small set of components (`components/ui.tsx`) and one stylesheet with design tokens
- i18n: English, Serbian Latin, Serbian Cyrillic (automatic transliteration)
- Agent forms are generated from the backend agent metadata
- Golos Text font, self-hosted (Latin and Cyrillic), so the app works on an offline hospital network

## Deployment

A single container serves the API and the built web app (`Dockerfile`). `docker-compose.yml` adds PostgreSQL.
Put a TLS-terminating reverse proxy (nginx, Traefik) in front of it. For production, also add:

- Database migrations (Alembic) before the first schema change
- Backups and point-in-time recovery for PostgreSQL
- An SMS / Viber / e-mail gateway behind `POST /api/crm/communications/{id}/send`
- HL7 FHIR R4 endpoints and eZdravlje / RFZO integrations (on the roadmap)
