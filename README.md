# RupeeTrace

RupeeTrace is a financial reconciliation product in active development. The public site includes home, product, how-it-works, pricing, security, about, and contact pages; the testimonials section is deliberately waiting for customer-approved quotes. The app includes onboarding, organization settings, reconciliation, file imports, match review, refunds, recovery, reports, notifications, and an assistant interface. Live provider integrations and production hardening are still in progress.

## Run the backend locally

1. Copy `.env.example` to `.env` and replace the database passwords, app-role password, and `JWT_SECRET` with private values. Keep `SEED_DEMO=false` outside local development.
2. Start the services with `docker compose up --build`.
3. Open the app at <http://localhost:3000>, API documentation at <http://localhost:8000/docs>, and readiness endpoint at <http://localhost:8000/api/v1/health/ready>.

The API and worker share the `uploads` volume. A restricted PostgreSQL app role is created at startup; migrations use the separate admin connection. With `ASYNC_IMPORTS=true`, uploads return a queued job while the worker parses and reconciles the file. Set `ASYNC_IMPORTS=false` to process imports inline for a small local setup. Compose runs with development cookie settings by default, and binds PostgreSQL and Redis host ports to localhost only. Production startup also requires PostgreSQL and separate migration URLs, strong database-role passwords, reachable Redis, SMTP, HTTPS `PUBLIC_APP_URL` and `CORS_ORIGINS`, secure JWT and disabled demo/dev settings; the API refuses to start when these are missing.

CSV and Excel uploads open a column review step where users choose orders, settlements/remittances, or bank transactions. Required fields must be mapped; optional fields can be left out. The preview uses a few sample rows, and the selected file type and mapping are stored with that import job. Settlement rows sharing a payout reference aggregate into one batch, and an optional order-number mapping links existing orders. Bank statement rows are held out of totals until a reviewer confirms and links them. PDF uploads still use the low-confidence bank-credit review flow.

To run the customer interface outside Compose, install its dependencies from `frontend/`, then run `npm run dev`. Before release, run `npm run typecheck` and `npm run build`. The frontend expects the API at `http://127.0.0.1:8000` (the configured Next.js rewrite).

## Database migrations

Run Alembic from `backend/` with `MIGRATION_DATABASE_URL` set to a schema-owning database account (or use `DATABASE_URL` for a small local setup):

```powershell
alembic upgrade head
```

For an existing development database created before Alembic adoption, stamp the baseline first (`alembic stamp head`) before running `alembic upgrade head`. Pre-commit hooks are configured in `.pre-commit-config.yaml` (`pre-commit install`).

The initial revision creates any missing tables so existing installations can adopt the migration baseline. Later revisions add report schedules, PostgreSQL row-level security, account-token expiry, persisted import column mappings, and the import file type. Future schema changes should be committed as new revisions. Compose applies migrations before starting the API.

## Current boundaries

- The API seeds demo records only when both `SEED_DEMO=true` and `APP_ENV=development`; production deployments should keep seeding disabled.
- MFA uses TOTP enrollment and a separate verification step.
- Redis rate limiting fails open if Redis is unreachable; production monitoring should alert on Redis failures.
- API request logs are JSON and include a request ID, method, path, status, and duration without logging request bodies or credentials.
- Sentry error and performance monitoring activates when `SENTRY_DSN` is configured; default PII collection is disabled.
- Weekly and monthly report schedules generate date-filtered CSV snapshots in the workspace. Optional recipient email uses configured SMTP and attaches CSVs up to 10 MB; without SMTP, the in-app export still works.
- The public contact form records enquiries and can email a configured `CONTACT_RECIPIENT`. Team invites use a one-time 24-hour password setup link. Configure SMTP to deliver account and contact notifications outside development.
- The first migration is a schema baseline, not a complete upgrade history for prior releases.
- API endpoints are organized into domain modules under `backend/app/routers/`; shared request models and helpers live in `backend/app/route_support.py`.
- Provider cards currently represent manual/file workflows. OAuth/API synchronization and outbound dispute submission are not active integrations.
- PostgreSQL row-level security uses transaction-local tenant context. Production must connect the application with the restricted app role; migrations use the separate admin role. CI includes a PostgreSQL test for tenant reads and writes.
- Live Shopify, Razorpay, Cashfree, Shiprocket, and Delhivery sync still needs provider credentials and OAuth/API configuration. Connect/sync endpoints return an explicit not-configured response rather than pretending a live connection succeeded.
- Object storage, backups, full RBAC review, and a production security review remain deployment-readiness work.
