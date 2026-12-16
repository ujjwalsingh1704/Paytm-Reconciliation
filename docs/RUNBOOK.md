# RupeeTrace Production Operations Runbook

## 1. Environment & Secrets Checklist
- Set `APP_ENV=production`, `AUTO_CREATE_SCHEMA=false`, `SEED_DEMO=false`, `EXPOSE_DEV_TOKENS=false`.
- Configure distinct PostgreSQL users:
  - `MIGRATION_DATABASE_URL`: schema-owning admin account used only during `alembic upgrade head`.
  - `DATABASE_URL`: restricted `rupeetrace_app` role subject to PostgreSQL Row-Level Security (`FORCE ROW LEVEL SECURITY`).
- Generate private secrets (`JWT_SECRET` >= 32 chars, `CREDENTIAL_ENCRYPTION_KEY` Fernet 32-byte base64 key).
- Verify `/api/v1/health/ready` checks both PostgreSQL and Redis connectivity.

## 2. Database Migrations & Rollback Drill
1. Before deploying a release, take a PostgreSQL snapshot / `pg_dump --format=custom`.
2. Run migrations from `backend/`:
   ```bash
   MIGRATION_DATABASE_URL=... alembic upgrade head
   ```
3. To roll back a schema revision:
   ```bash
   MIGRATION_DATABASE_URL=... alembic downgrade -1
   ```
4. Re-deploy previous container image digest and verify `/api/v1/health/ready` returns `200 OK`.

## 3. Backup & Restore Verification
- Schedule automated daily PostgreSQL backups (AWS RDS automated snapshots + WAL archiving) and S3 object versioning for `STORAGE_DIR`/uploaded source files.
- Monthly drill: restore snapshot into a staging DB, run `alembic current` and `pytest tests/test_postgres_rls.py`, confirm tenant isolation and row counts match.

## 4. Monitoring & Alerts
- Configure `SENTRY_DSN` with default PII scrubbing enabled.
- Alert on:
  - HTTP `5xx` rate > 1% or `/api/v1/health/ready` failure.
  - Celery worker queue depth (`imports.run`, `providers.razorpay_sync`, `reports.run_due`) or task failure events.
  - Redis rate-limiter connection errors.
