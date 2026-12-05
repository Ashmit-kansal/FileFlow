# API reference

Base URL: `http://127.0.0.1:8010` (or the configured `PORT`). Interactive OpenAPI: `/docs`. JSON schema: `/openapi.json`. Except login and health, REST endpoints require the HttpOnly session cookie issued by login. Logout invalidates the cookie token. Requests use JSON with `Content-Type: application/json`.

## Endpoint register

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | /api/health | Public | Server status |
| POST | /api/auth/login | Public | Email/password authentication |
| POST | /api/auth/logout | Any | Invalidate current session |
| GET | /api/auth/me | Signed in | Current account |
| GET | /api/config | Signed in | Stages and departments |
| GET | /api/files | Signed in, scoped | Priority-ranked file snapshots |
| GET | /api/files/{id} | Signed in, scoped | File diagnosis, movements, remarks, actions |
| POST | /api/files | Clerk/admin | Validate, ingest and analyse one file |
| POST | /api/import | Clerk/admin | Atomic JSON array import, 1–500 records |
| POST | /api/files/{id}/remarks | Clerk/officer, scoped | Record remark and reanalyse |
| POST | /api/files/{id}/move | Clerk/officer, scoped | Move to next stage; approval stages officer-only |
| POST | /api/files/{id}/actions | Officer, scoped | Record signed-in officer decision |
| GET | /api/alerts | Signed in, scoped | Active alerts |
| GET | /api/admin/slas | Admin | Read SLA rules |
| PUT | /api/admin/slas/{id} | Admin | Update thresholds and reanalyse affected files |
| GET | /api/admin/users | Admin | Read safe user fields without password hashes |
| POST | /api/admin/users | Admin | Create account |
| PATCH | /api/admin/users/{id} | Admin | Toggle account activation; cannot disable self |
| GET | /api/audit | Admin/monitor | Latest 200 audit entries |
| GET | /api/reports.csv | Monitor/officer | Scoped CSV snapshot |
| WebSocket | /ws/alerts | Signed in | Connected and refresh events |

## Request examples

Login:

```json
{"email":"officer@fileflow.app","password":"FileFlow@123"}
```

File ingestion (also an element of the import array):

```json
{
  "id":"GOV-2026-8001",
  "title":"Land clearance request",
  "department_id":1,
  "stage":"Department Review",
  "entered_at":"2026-11-01T09:00:00+05:30",
  "impact":"High",
  "remark":"Awaiting clearance from Finance department"
}
```

Stage is one of Submission, Verification, Department Review, Officer Approval, Resolution. Impact is Normal, High or Critical. Timestamp must include timezone and cannot be future. File ID pattern is `GOV-YYYY-NNNN` with 4–8 digits in the final segment. Title length is 3–160, remark maximum 2,000 characters. Imports fail completely if any row is invalid or duplicated.

Officer decision:

```json
{"action":"Escalate","note":"Please review the pending inter-department clearance."}
```

Allowed actions: Follow up, Request information, Review, Escalate, Dismiss recommendation. Decision notes require at least 5 characters. These records are internal; they do not send email or approve files.

Movement:

```json
{"stage":"Officer Approval","note":"Department review completed by the authorised officer."}
```

The stage must immediately follow the current stage. Notes require at least 3 characters. Entry timestamps are server-generated; prior open movement intervals receive an exit timestamp. Moving into or out of Officer Approval requires an officer.

Remark: `{"text":"Applicant submitted the required certificate."}`

SLA update: `{"max_hours":120,"warning_hours":96}`. Both positive, maximum at most 8,760 hours; warning must be strictly less than maximum.

User creation: `{"name":"Staff Member","email":"staff@example.test","password":"StaffPass123!","role":"clerk","department_id":2}`. Minimum password length 8. Role must be officer, clerk, monitor, admin or citizen.

## Response conventions

Successful creations return 201. Other successful operations return 200. Mutation confirmations use `{"ok":true}` or a created object. Errors use FastAPI's `detail` property; validation errors contain a structured list. The frontend translates validation locations/messages into readable feedback.

- 401: missing/expired session or invalid credentials.
- 403: denied role, department or origin.
- 404: missing file or configuration item.
- 409: duplicate file/email or attempted edit to resolved file.
- 422: malformed schema, invalid time, SLA limits or workflow transition.

## Live events

The browser opens `/ws/alerts` with its same-origin session cookie. Initial event: `{"type":"connected"}`. Mutation and periodic events: `{"type":"refresh","timestamp":"..."}`. The browser then fetches authorised records, so event payloads do not leak cross-department data. The UI sends a heartbeat every 20 seconds, reconnects after 5 seconds, and also polls every 60 seconds. Server analysis runs every 30 seconds.

## Citizen and assisted-service routes

Citizens receive 403 from internal `/api/files`, `/api/alerts`, `/api/audit`, administration and report routes. The public configuration endpoint remains available to signed-in citizens for department selection.

| Method | Path | Access | Purpose |
|---|---|---|---|
| POST | /api/auth/citizen-register | Public | Create citizen-only account; extra role/ownership fields rejected |
| GET | /api/citizen/profile | Citizen | Read own profile |
| PUT | /api/citizen/profile | Citizen | Update name, phone and locality |
| GET | /api/citizen/submissions | Citizen | Own submissions with safe public projection |
| GET | /api/citizen/submissions/{file_id} | Owning citizen | One owned submission; other ownership returns 404 |
| POST | /api/citizen/submissions | Citizen | Create Application or Complaint in staff workflow |
| POST | /api/citizen/submissions/{file_id}/messages | Owning citizen | Add clarification to active submission |
| POST | /api/staff/assisted-submissions | Clerk, own department | Register walk-in applicant without account and issue receipt |
| POST | /api/staff/submissions/{file_id}/updates | Clerk/officer, own department | Publish an explicitly citizen-visible update |
| POST | /api/track | Public with valid receipt | Return safe status without applicant contact/details |
| POST | /api/citizen/claim | Citizen with valid unowned receipt | Attach to own account and invalidate receipt code |

Citizen registration accepts `name`, `email`, `password`, optional `phone` and `locality`. Profile update accepts `name`, optional `phone` and `locality`. Citizen schemas trim whitespace and reject extra fields.

Submission example:

```json
{"kind":"Complaint","title":"Road maintenance request","description":"The main road requires surface repair and drainage inspection.","department_id":1}
```

For assisted intake, add `applicant_name` and optional `phone`. Never send `citizen_id`, `stage`, `impact` or other server-owned fields. Initial stage is Submission, impact is Normal and the tracking ID is generated by the server. Successful creation returns 201 and the public submission. Assisted creation additionally returns `access_code` once; its raw value is not stored.

Tracking/claim payload: `{"file_id":"GOV-2026-12345678","access_code":"the-private-code-on-the-receipt"}`. Invalid pairs return a generic 404. The claim is conditional on no existing owner and disables further code-based lookup. Public messages accept `{"text":"Please clarify the location."}` with 3–2,000 characters.

Staff file detail includes `submission` or null. Staff file lists include `submission_kind` and `submission_channel`. Citizen responses never include internal remarks, AI analysis, officer decisions, ownership IDs or receipt hashes.
