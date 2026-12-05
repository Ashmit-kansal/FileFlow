# User guide

## Preparation

The entry screen separates **Citizen portal** and **Staff workspace**. In local development, seeded workspace accounts use password `FileFlow@123`; these shared demo accounts are disabled in production. See [Citizen services guide](CITIZEN_SERVICES.md) for complete citizen and assisted-intake instructions.

### Citizen and assisted intake workflows

1. Sign in as a citizen (`citizen@fileflow.app`), update your profile, and submit an Application or Complaint to Revenue. Save the generated tracking number.
2. Sign in through **Staff workspace** as the Revenue clerk (`clerk@fileflow.app`). Search for that number in File register and publish a citizen-visible update. Move Submission to Verification using the movement control.
3. Sign back in as the citizen and confirm the updated stage and published message. Send a clarification and verify it in the staff detail conversation.
4. As a clerk, choose **Citizen assistance**. Register a walk-in applicant without an email/account. Download or print the receipt and keep its access code private.
5. Sign out, use **Track a receipt**, and view status using the tracking number plus code. Optionally create a new citizen account and link the receipt; the original code is then invalidated.

Run `start.ps1` from the project root and open http://127.0.0.1:8010. Initial launch seeds 30 workflow records, three departments, five users and 15 SLA rules. The database persists between restarts.

## Staff workflow sequence

1. **Clerk intake:** sign in as `clerk@fileflow.app`, choose **Register / import**, and import `data/sample-import.json`. Reimporting the same file triggers duplicate rejection.
2. **Officer diagnosis:** sign in as `officer@fileflow.app` and search for `GOV-2026-8001`. Open its detail panel to view the current stage, dwell hours, stage SLA, probable cross-department dependency, priority contributions and recommendation.
3. **Human decision:** choose Follow up or Escalate, add a rationale of at least five characters, and click **Confirm decision**. Recording an action does not automatically move or resolve the file.
4. **Resume movement:** enter a movement note and move the file to Officer Approval. Its stage clock resets, the active alert clears and the queue updates. Resolution requires another explicit officer move from Officer Approval.
5. **Live updates:** for simultaneous role sessions, use different browsers or a private browsing window because tabs in the same browser profile share the session cookie.
6. **Monitoring Authority:** sign in as `monitor@fileflow.app` to inspect cross-department backlog bars, probable-cause distribution, stage-SLA percentage, and export CSV compliance reports.
7. **Administrator:** sign in as `admin@fileflow.app` to manage user accounts, configure stage warning and maximum hours, and inspect the audit trail.

## Daily use by role

Officers search and filter their departmental queue, read the latest remark and timeline, inspect the model explanation and record an administrative decision. Clerks register files, import JSON, update remarks and move early-stage files. Monitoring staff view all departments but cannot alter workflow data. Administrators manage access and processing thresholds without acting as approving officers.

Resolved files remain visible but are read-only. Unknown remarks produce an unclassified diagnosis rather than an invented cause. A file can be breached without a confident diagnosis; SLA detection is independent of text classification.

## Troubleshooting

- **Cannot reach the page:** confirm the server terminal remains running. Open `/api/health`. If port 8010 is occupied by another application, choose a free port and set `PORT=<port>` before launching Uvicorn.
- **Installation fails:** ensure Python and Node/npm are installed and package registries are reachable.
- **Login expires:** sessions expire after eight hours. A database-backed session remains valid across app restarts until it expires or the user signs out.
- **File not visible:** officers and clerks only see their own department. Use monitoring access for all departments.
- **Import rejected:** submit a JSON array, use unique IDs, include timezone in entry timestamps, and ensure the department matches the clerk account. The batch is transactional.
- **Movement rejected:** move exactly one stage forward; only an officer may enter Officer Approval or Resolution.
- **Live connection unavailable:** check the backend is running. The UI reconnects and includes manual refresh plus a polling fallback.

## AI case assistant

As an officer or clerk, open a file and select **Generate case brief** in **AI case assistant**. View **Case summary** for the request excerpt, recent remarks, correspondence and suggested next step, or switch to **Document checks** for keyword-matched checklist items.
