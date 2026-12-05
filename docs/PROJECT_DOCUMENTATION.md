# AI Government File Stagnation System

## Architecture and implementation overview

FileFlow implements an intelligent monitoring and decision-support pipeline for multi-stage government file processing, featuring separate role workspaces, citizen self-service, clerk-assisted intake, modular backend services, and persistent local storage.

## Problem and solution

Static status labels hide processing delay causes and urgency. FileFlow adds stage-duration analysis, remark classification, dependency identification, priority ranking and administrative recommendations. The official reviews the recommendation and records a decision. File movement is a separate explicit operation, so the model cannot approve or resolve cases.

## Architecture

```mermaid
flowchart TD
  UI[React role-specific workspaces] -->|Session cookie and JSON| API[FastAPI routes and RBAC]
  API --> Validation[Pydantic validation]
  Validation --> Service[Workflow and audit service]
  Service --> SQL[(SQLite via SQLAlchemy)]
  Service --> AI[SLA rules + Isolation Forest + TF-IDF classifier]
  AI --> SQL
  Service --> WS[Authenticated WebSocket refresh]
  WS --> UI
  Timer[30 second analysis timer] --> Service
```

The built React application is served by FastAPI, enabling a single local URL. Development uses a Vite proxy.

## Technology decisions

| Layer | Actual implementation | Reason |
|---|---|---|
| UI | React 19, JavaScript, CSS, Lucide | Reusable components and separate role pages |
| Charts | Recharts 2.15.3 | Department backlog bars and delay-cause donut |
| Backend | Python 3.13, FastAPI 0.115.12 | Validated REST routes and WebSocket support |
| Persistence | SQLite locally; PostgreSQL in production, via SQLAlchemy 2.0.40 | Simple local setup and managed production storage |
| Intelligence | Scikit-learn 1.6.1 | Local text classifier and duration anomaly baseline |
| Evaluation | Pandas 2.2.3 | Structured benchmark cases and accuracy aggregation |
| Testing | Pytest 8.3.5, HTTPX 0.28.1 | API, workflow and live-event tests |
| Build | Vite 6.4.6 | Local development and production static build |

Pandas is used in evaluation rather than operational ingestion, which uses Pydantic. No external LLM adapter is used. PostgreSQL connections use psycopg; `DATABASE_URL` values using either `postgres://` or `postgresql://` are normalized at startup.

## Module responsibilities

`db.py` owns engine and transaction sessions. `models.py` defines 15 tables. `schemas.py` owns enums and input validation. `security.py` owns password hashing, session lifetime and role guards. `intelligence.py` isolates model training, diagnosis, scoring and action mapping. `services.py` owns seed data, analysis persistence, alert lifecycle and audit helpers. `citizen.py` owns citizen accounts, submissions, receipts and public correspondence. `main.py` binds REST and WebSocket routes and the periodic analysis task.

The frontend separates `Login`, `Officer`, `Clerk`, `Monitor`, `Admin` and `Citizen`. `FileTable` provides searchable and filterable queues. `FileDetail` provides workflow history, diagnosis and explicit action controls. `AiShowcase` and `caseAssistant.js` generate local case briefs and document checklists. `api.js` centralises requests and readable error handling.

## Role and permission matrix

| Operation | Clerk | Officer | Monitoring | Administrator |
|---|---|---|---|---|
| Read files/alerts | Own department | Own department | All departments | All departments |
| Ingest files | Own department | No | No | All departments via API |
| Add remarks | Own department | Own department | No | No |
| Move early workflow stages | Own department | Own department | No | No |
| Move into approval or resolution | No | Own department | No | No |
| Record decisions / escalation | No | Own department | No | No |
| Export CSV | No | Own department via API | All departments | No |
| Manage users and SLAs | No | No | No | Yes |
| Read audit records | No | No | API access | Dedicated UI |

Ingestion imports existing workflow snapshots, including resolved files. It is not an approval command. Imported snapshots are audited as ingestion. Operational moves must proceed one stage at a time; no skipping, reopening, automatic reassignment or autonomous approval is implemented.

Citizens use separate ownership-scoped endpoints: they can register, edit their own profile, submit applications/complaints, view their own public status and send clarification messages. They cannot use internal file, alert, audit, administration or reporting endpoints. Clerks additionally have a department-scoped assisted-intake operation.

## Database design

| Table | Key fields and relationship |
|---|---|
| departments | id, unique name |
| users | id, unique email, password hash, role, department_id, active |
| applications | id, citizen_ref, created_at |
| files | id, application_id, department_id, stage, entered_at, impact, status |
| file_movement_history | id, file_id, from_stage, to_stage, entered_at, exited_at, actor_id |
| remarks | id, file_id, author_id, text, created_at |
| sla_rules | id, department_id, stage, max_hours, warning_hours; unique department/stage |
| ai_analysis | id, unique file_id, JSON result, created_at |
| pending_actions | id, file_id, recommendation, officer decision, note, status, actor_id |
| alerts | id, file_id, severity, is_active, created_at, cleared_at |
| escalations | id, action_id, department_id, created_at |
| citizen_profiles | user_id primary/foreign key, optional phone and locality |
| citizen_submissions | file_id unique, citizen_id nullable, submitted_by, kind, channel, applicant_name, phone, description, receipt_hash |
| public_updates | file_id, author_id, author_kind, text, created_at |
| audit_logs | id, user_id, action_type, entity_ref, detail, timestamp |

SQLite foreign keys are enabled. All mutations use database transactions; a failed bulk import rolls back the complete batch. Analysis stores the latest snapshot, while movements, remarks and decisions retain history.

## Intelligence pipeline

1. Validate file ID, known stage, timestamp timezone, nonfuture time, department and remark length.
2. Calculate dwell hours from current stage entry timestamp in UTC.
3. Compare with the department/stage SLA. At or above the maximum is `Breached`; at or above warning hours is `At risk`.
4. Isolation Forest is fitted with a deterministic seed to 300 normalised duration samples in [0.08, 0.9]. An outlier only raises warning when the current SLA ratio exceeds 0.9.
5. TF-IDF unigrams/bigrams and Logistic Regression are fitted to 16 labelled examples. The latest remark is classified as missing information, cross-department dependency, pending verification or delayed approval. Empty, unknown or low-confidence input produces `unclassified`. Known department names are extracted by case-insensitive matching.
6. Priority = min(100, round(30 × min(dwell/SLA, 2) + impact weight + anomaly weight + stage weight)). Impact weights are 0/12/20; anomaly contributes 10; Department Review contributes 5 and Officer Approval 10. Resolved files score 0.
7. Map the probable cause to an administrative action. Store the snapshot, create or update one active alert, or clear active alerts when the file returns within limits.

An action record alone does not clear an alert, because the file remains stalled until movement resumes or its SLA configuration changes. The 30-second timer detects time-driven changes even when no user writes data. Mutation events refresh other signed-in clients immediately; a 60-second UI polling fallback supplements reconnecting WebSockets.

## Security and reliability

Passwords use PBKDF2-HMAC-SHA256 with random salt and 200,000 iterations. Random opaque session cookies are HttpOnly and SameSite Strict with an eight-hour lifetime; only a hash of each token is stored in the database. Production enables the Secure cookie flag. Role and department checks occur server-side, including direct API requests. Disabled users lose access on the next checked request. WebSocket messages contain refresh notices only, not file data; subsequent reads enforce access.

Local origin checks protect mutations and WebSocket handshakes. Hosted deployments use HTTPS, Secure cookies and trusted origins from `ALLOWED_ORIGINS` or the Render-provided `RENDER_EXTERNAL_URL`.

## Citizen services

Public registration can create only a citizen account; role and ownership fields supplied by a client are rejected. Citizen and assisted intake always start at Submission with Normal impact and a server-generated tracking ID. Staff keep control of subsequent movements, internal analysis and officer decisions.

Clerks register walk-in applications and complaints without an email address or account. A random 144-bit receipt code is shown once and only its SHA-256 digest is stored. Tracking requires both ID and code and excludes applicant contact and description. A signed-in citizen can claim an unowned receipt; a conditional database update prevents double claims and invalidates the code.

Citizen-facing payloads are explicitly allowlisted. Stage names and entry times are derived from existing movements; internal movement notes are not returned. Only messages published through the public-update route appear in the citizen conversation. Citizen replies appear in the staff detail panel without replacing internal NLP remarks.

## AI case assistant

Open any file as a staff member and select **Generate case brief** in the **AI case assistant** panel, above the existing delay diagnosis. The Case summary tab shows an excerpt of the application/complaint, workflow context, up to three recent staff remarks, recent public correspondence, the latest officer decision and a suggested next step. The Document checks tab presents a checklist selected from keywords in the file. Implementation: `frontend/src/caseAssistant.js` and `frontend/src/components/AiShowcase.jsx`.
