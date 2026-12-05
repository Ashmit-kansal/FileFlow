# FileFlow — AI Government File Stagnation System

FileFlow is an intelligent government workflow monitoring and decision-support application. It answers three core operational questions for every active case: **where is the file stuck, why might it be delayed, and what should an officer do next?**

The application includes a React interface, Python FastAPI backend, persistent SQLite database, local Scikit-learn inference, live WebSocket refresh, five separate role workspaces, and auditable human decisions. It runs completely locally without requiring external API keys or cloud AI providers.

## Start on Windows

Prerequisites: Python 3.13 and Node.js 22 with npm. From this project directory:

```powershell
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

Open **http://127.0.0.1:8010**. The launcher installs dependencies, builds the UI, and starts one local server. Internet is required for initial dependency installation. Stop with Ctrl+C. Subsequent starts with existing dependencies and build can use:

```powershell
.venv\Scripts\python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8010
```

## Workspace accounts

All five seeded workspace accounts use password **FileFlow@123**. Sign in with any account's email and password to open its corresponding role workspace automatically.

| Role | Email | Dedicated workspace |
|---|---|---|
| Citizen | citizen@fileflow.app | Separate citizen login, profile, applications, complaints, public status and messages |
| Section Officer | officer@fileflow.app | Priority overview, action queue, diagnosis, decisions, movements, alerts |
| Clerk / Staff | clerk@fileflow.app | Department register, assisted citizen submissions and receipts, file intake, JSON import, remarks, early-stage movements |
| Monitoring Authority | monitor@fileflow.app | Organisation analytics, department charts, compliance CSV, alerts |
| Administrator | admin@fileflow.app | Accounts, activation/deactivation, SLA rules, audit trail |

Citizens can register an account themselves through the Citizen portal. People without digital access can visit a clerk; no email or account is needed for assisted intake. Clerk-issued receipts allow private tracking and later linking to a citizen account.

Officer and clerk seeded accounts belong to Revenue. Administrators can create accounts for other departments. A role card fills credentials; actual access comes from the server-authenticated account, not the selected card.

## Main capabilities

- Citizen applications and complaints become normal staff workflow files with generated tracking numbers.
- Clerk-assisted intake records the applicant and issues a downloadable/printable receipt with a private access code.
- Citizens see only their own submissions, public messages and stage changes; internal remarks and AI scores stay staff-only.
- 30 automatically seeded records across Revenue, Finance and Public Works.
- Five-stage workflow: Submission → Verification → Department Review → Officer Approval → Resolution.
- Server-side validation, duplicate detection, all-or-nothing JSON imports.
- Configurable stage SLA warnings and breaches, Isolation Forest duration anomaly detection.
- TF-IDF and Logistic Regression for four delay categories plus an explicit unclassified fallback.
- Transparent priority contributions and suggested follow-up, information request, review or escalation.
- Officer actions recorded independently of file movement; approval stages require explicit officer action.
- Authenticated WebSockets, reconnection, periodic checks, alert clearing after resumed movement.
- Persistent relational records and administrator audit visibility.

## Project layout

```text
backend/app/       API, models, schemas, security, services and intelligence
backend/tests/     Authentication, RBAC, workflow, WebSocket and NLP tests
backend/evaluate.py  Reproducible model evaluation
frontend/src/pages/  Separate citizen/staff login and five role workspaces
frontend/src/components/  Shared file table, details and UI components
data/             SQLite runtime database and sample JSON import
docs/             Architecture, API, user guide and validation documentation
start.ps1         Windows setup/build/run launcher
```

## Develop and test

Backend: `.venv\Scripts\python -m uvicorn backend.app.main:app --reload --port 8010`

Frontend, in a second terminal: `cd frontend` then `npm.cmd run dev`. Open http://127.0.0.1:5173. Vite proxies `/api` and `/ws` to the backend.

```powershell
.venv\Scripts\python -m pytest backend/tests -q
.venv\Scripts\python -m backend.evaluate
```

API documentation is available at http://127.0.0.1:8010/docs. Frontend build: `npm.cmd run build` from `frontend`. Exact installed Python dependencies are recorded in `backend/requirements.lock.txt`; npm dependencies are locked in `frontend/package-lock.json`.

## Production deployment

See [Production deployment](docs/DEPLOYMENT.md). The repository includes a Render free-preview Blueprint and Dockerfile for PostgreSQL, HTTPS cookies, synthetic startup records, and automatic deployment from GitHub. Free-tier database lifetime and file-storage limits make this setup suitable for demos only. Local demo passwords are for development only; the deployment disables those accounts.

## Documentation

- [Citizen and assisted-service guide](docs/CITIZEN_SERVICES.md): citizen accounts, profile, submissions, tracking and clerk assistance.
- [Project documentation](docs/PROJECT_DOCUMENTATION.md): architecture, schema, algorithms, role matrix and boundaries.
- [API reference](docs/API_REFERENCE.md): actual implemented routes and payloads.
- [User guide](docs/USER_GUIDE.md): operational sequence and troubleshooting.
- [Validation report](docs/TEST_REPORT.md): observed checks and evaluation boundaries.
- [Evaluation results](docs/evaluation.json): generated benchmark outputs.

## AI case assistant

Staff file details include **AI case assistant** with **Generate case brief**, Case summary and Document checks. It uses local extractive templates from recorded descriptions, staff remarks, and public correspondence without connecting an external LLM. Document suggestions are unverified checklists for staff review before requesting items.
