# Free demo deployment

This project includes a Render Blueprint, Dockerfile, and GitHub Actions checks. The Blueprint uses only Render's Free web and PostgreSQL plans; it creates no paid disk or compute service. No cloud resources are created by this repository configuration alone.

This is a public **demo**, not a production service. Render's [free-tier limits](https://render.com/docs/free) include:

- The web service spins down after 15 minutes without traffic; waking it can take about a minute.
- Its filesystem is ephemeral. Uploaded documents disappear on restarts, spin-downs, and redeploys. The API reports a missing upload as `410 Gone`.
- Free PostgreSQL is limited to 1 GB, expires 30 days after creation, and has no backups. After expiry it becomes inaccessible; Render deletes it after a further 14-day grace period unless upgraded.
- Included build and bandwidth quotas are limited. Review Render's usage and spend controls before deployment to avoid charges from overages.

Do not use this deployment for real citizen or government records.

## Set up the demo

1. Create a **private** GitHub repository and push this project. Do not commit `.env`, database files, uploaded documents, or credentials.
2. The included GitHub workflow runs backend tests and the frontend build on pushes and pull requests.
3. In Render, create a Blueprint instance from the repository. Confirm that both the web service and database are set to **Free** before creating them.
4. Provide `ADMIN_EMAIL` and a unique `ADMIN_PASSWORD` of at least 12 characters in Render's environment-variable setup. These are not stored in the repository. `SEED_DEMO_USERS=false` disables shared demo logins; the configured administrator is the only active seeded account.
5. After deployment, open the generated HTTPS URL, sign in with that admin, and create separate staff and citizen accounts with unique credentials.
6. Configure GitHub branch protection so the `backend` and `frontend` CI jobs must pass before changes can be merged to the deployment branch. Render's `checksPass` auto-deploy setting deploys after linked CI checks pass.

## Live updates and code changes

FileFlow uses the database for application records and authenticated WebSockets for refresh notifications. Within the database's 30-day lifetime, app restarts and code redeploys do not erase those records. A successful push/merge to the deployment branch triggers Render to build and deploy the latest code automatically.

The app and its WebSocket broadcaster currently run as one process/instance. Keep the free service at its default single instance; multi-instance updates need shared event distribution and a shared scheduler.

## Synthetic data and migration

The first empty database is seeded with 30 fictional workflow records. They are demo examples, not official records. Production configuration disables the shared sample accounts and creates the configured administrator.

The application creates missing tables and applies a small additive migration at startup. It does not provide a general SQLite-to-PostgreSQL data migration tool. Do not point the public demo at an existing local database without planning and verifying a migration and backup.

## Verify the demo

- `https://<your-app>/api/health` returns `{"status":"ok","mode":"production"}`.
- The login session cookie is Secure and HttpOnly.
- A second browser sees refreshes after a staff mutation.
- After uploading a document, its contents are available until the free web service restarts or spins down; after that, the API reports the missing upload.
- Render shows the latest commit as deployed after CI checks pass.
