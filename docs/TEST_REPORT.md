# Validation report

Environment: Windows, Python 3.13, Node 22.17.1.

## Automated backend tests

Command: `.venv\Scripts\python -m pytest backend/tests -q`

All 18 backend integration tests run against an isolated temporary SQLite database and cover:

| Test area | Verified outcome |
|---|---|
| Authentication | Anonymous access and wrong password rejected; logout invalidates session |
| Department scoping | Officer only sees own department; direct cross-department read rejected |
| Role permissions | Clerk cannot decide; officer cannot administer; monitor cannot ingest |
| Complete pipeline | Ingestion creates breach and probable missing-information diagnosis |
| WebSocket | Authenticated connection receives refresh after ingestion and citizen submission |
| Officer action | Decision stored and included in detail and audit history |
| Movement and alerts | Valid movement resets stage time and clears active alert |
| Validation | Malformed ID, future and timezone-less timestamps rejected |
| Import consistency | Duplicate batch rolls back entirely; duplicate file rejected |
| Workflow authority | Stage skips rejected; approval and resolution require officer |
| Administrator | Invalid SLA rejected; valid update and account deactivation work |
| Reporting | Monitoring role can retrieve CSV |
| NLP | Four cause examples, empty remark and unknown text produce expected labels |
| Citizen services | Registration, profile, ownership isolation, assisted intake, receipt tracking and claim, public/private projection, and read-only resolution |

## Reproducible model evaluation

Command: `.venv\Scripts\python -m backend.evaluate`

Results are written to `docs/evaluation.json`, including individual expected and predicted labels.

| Metric | Observed result | Scope |
|---|---|---|
| Delay classification accuracy | 10/10, 100% | Ten holdout examples across all four classes plus unclassified |
| Stage status accuracy | 9/9, 100% | Nine dwell durations against configured SLA |
| False alert rate | 0/4, 0% | Four on-track examples |
| Priority monotonicity | Passed | Increasing dwell, fixed impact and stage |
