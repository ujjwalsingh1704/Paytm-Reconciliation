import csv
import io
import json
import logging
import smtplib
import ssl
from datetime import datetime, timezone
from email.message import EmailMessage

from app.database import STORAGE, SessionLocal, set_tenant_context
from app.engine import reconcile_org
from app.import_runner import execute_import
from app.models import DataSource, Notification, Organization, ReportSchedule
from app.reporting import next_report_run, schedule_dates
from app.settings import settings
from app.worker import celery_app

logger = logging.getLogger(__name__)


def _deliver_report(path, recipients: list[str], report_id: str) -> str:
    if not recipients:
        return "no_recipients"
    if not settings.smtp_host or not settings.smtp_sender:
        return "not_configured"
    if path.stat().st_size > 10 * 1024 * 1024:
        return "too_large"
    message = EmailMessage()
    message["Subject"] = f"RupeeTrace scheduled report: {report_id}"
    message["From"] = settings.smtp_sender
    message["To"] = ", ".join(recipients)
    message.set_content("Your scheduled RupeeTrace CSV report is attached. Sign in to the workspace to review the source records.")
    message.add_attachment(path.read_bytes(), maintype="text", subtype="csv", filename=path.name)
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as client:
        client.ehlo()
        if settings.smtp_starttls:
            client.starttls(context=ssl.create_default_context())
            client.ehlo()
        if settings.smtp_username:
            client.login(settings.smtp_username, settings.smtp_password)
        client.send_message(message)
    return "sent"


@celery_app.task(name="imports.run")
def run_import(job_id: str, org_id: str, actor: str = "System", role: str = "system") -> dict:
    with SessionLocal() as db:
        set_tenant_context(db, org_id)
        job = execute_import(db, job_id, actor, role)
        return {"jobId": job.id, "status": job.status, "rowsSaved": job.rows_saved}


@celery_app.task(name="reconcile.run")
def run_reconcile(org_id: str) -> int:
    with SessionLocal() as db:
        set_tenant_context(db, org_id)
        return reconcile_org(db, org_id)


@celery_app.task(name="providers.razorpay_sync")
def run_razorpay_sync(org_id: str, source_id: str) -> dict:
    from app.credentials import decrypt_credentials
    from app.integrations.razorpay import RazorpayAPIError, sync_settlements

    with SessionLocal() as db:
        set_tenant_context(db, org_id)
        source = db.query(DataSource).filter(DataSource.org_id == org_id, DataSource.id == source_id, DataSource.provider == "razorpay").one_or_none()
        if source is None or not source.credentials_ciphertext:
            return {"status": "failed", "message": "The Razorpay connection is missing. Reconnect it and retry."}
        try:
            credentials = json.loads(decrypt_credentials(source.credentials_ciphertext))
            result = sync_settlements(db, source, credentials["keyId"], credentials["keySecret"])
            return {"status": "completed", **result}
        except (RuntimeError, RazorpayAPIError, KeyError, json.JSONDecodeError) as exc:
            source.status = "error"
            source.last_error = str(exc) if isinstance(exc, RazorpayAPIError) else "The saved Razorpay credentials are unavailable. Reconnect the account."
            db.commit()
            logger.warning("Razorpay sync failed", extra={"org_id": org_id, "source_id": source_id, "reason": source.last_error})
            return {"status": "failed", "message": source.last_error}


@celery_app.task(name="reports.run_due")
def run_due_reports() -> int:
    """Generate due CSV snapshots and send configured email attachments."""
    from app.route_support import _filter_report_range, _report_rows
    from app.routers.reports import _safe_export_cell

    with SessionLocal() as db:
        org_ids = [row[0] for row in db.query(Organization.id).all()]
    now = datetime.now(timezone.utc)
    generated = 0
    for org_id in org_ids:
        with SessionLocal() as db:
            set_tenant_context(db, org_id)
            schedules = (
                db.query(ReportSchedule)
                .filter(ReportSchedule.org_id == org_id, ReportSchedule.active.is_(True), ReportSchedule.next_run_at <= now)
                .order_by(ReportSchedule.next_run_at.asc())
                .limit(20)
                .with_for_update(skip_locked=True)
                .all()
            )
            for schedule in schedules:
                try:
                    start, end = schedule_dates(schedule.date_range, now)
                    rows = _filter_report_range(_report_rows(db, org_id, schedule.report_id), start, end)
                    buffer = io.StringIO(newline="")
                    if rows:
                        writer = csv.DictWriter(buffer, fieldnames=list(rows[0].keys()))
                        writer.writeheader()
                        writer.writerows({key: _safe_export_cell(value) for key, value in row.items()} for row in rows)
                    filename = f"{org_id}_{schedule.id}_{now.strftime('%Y%m%dT%H%M%SZ')}.csv"
                    target = STORAGE / filename
                    target.write_text(buffer.getvalue(), encoding="utf-8-sig")
                    schedule.last_export_path = str(target.resolve())
                    schedule.last_status = "completed"
                    try:
                        schedule.last_delivery_status = _deliver_report(target, json.loads(schedule.recipients or "[]"), schedule.report_id)
                    except Exception:
                        logger.exception("Scheduled report email delivery failed", extra={"org_id": org_id, "schedule_id": schedule.id})
                        schedule.last_delivery_status = "failed"
                    db.add(Notification(
                        org_id=org_id,
                        kind="report",
                        title="Scheduled report is ready",
                        body=f"Your {schedule.report_id} report is ready to download. Email delivery: {schedule.last_delivery_status.replace('_', ' ')}.",
                        href="/app/reports",
                    ))
                    schedule.last_run_at = now
                    schedule.next_run_at = next_report_run(schedule.cadence, now)
                    db.commit()
                    generated += 1
                except Exception:
                    db.rollback()
                    logger.exception("Scheduled report generation failed", extra={"org_id": org_id, "schedule_id": schedule.id})
                    failed = db.query(ReportSchedule).filter(ReportSchedule.org_id == org_id, ReportSchedule.id == schedule.id).one_or_none()
                    if failed:
                        failed.last_status = "failed"
                        failed.last_run_at = now
                        failed.next_run_at = next_report_run(failed.cadence, now)
                        db.commit()
    return generated


@celery_app.task(name="providers.sync_connected")
def sync_connected_providers() -> int:
    """Queue read-only syncs for connected Razorpay sources."""
    with SessionLocal() as db:
        sources = db.query(DataSource).filter(DataSource.provider == "razorpay", DataSource.status == "connected").all()
        queued = 0
        for src in sources:
            if src.credentials_ciphertext:
                run_razorpay_sync.delay(src.org_id, src.id)
                queued += 1
        return queued


@celery_app.task(name="recovery.check_deadlines")
def check_recovery_deadlines() -> int:
    """Create workspace notifications for open recovery cases due within 3 days."""
    from datetime import date, timedelta
    from app.models import RecoveryCase

    cutoff = date.today() + timedelta(days=3)
    with SessionLocal() as db:
        org_ids = [row[0] for row in db.query(Organization.id).all()]
    created = 0
    for org_id in org_ids:
        with SessionLocal() as db:
            set_tenant_context(db, org_id)
            due_cases = (
                db.query(RecoveryCase)
                .filter(
                    RecoveryCase.org_id == org_id,
                    RecoveryCase.deadline <= cutoff,
                    RecoveryCase.status.in_(("found", "ready_for_review", "approved", "awaiting_response")),
                )
                .all()
            )
            for case in due_cases:
                title = f"Recovery deadline approaching: {case.case_code}"
                exists = db.query(Notification).filter(Notification.org_id == org_id, Notification.title == title).first()
                if exists is None:
                    db.add(
                        Notification(
                            org_id=org_id,
                            kind="deadline",
                            title=title,
                            body=f"{case.counterparty} case {case.case_code} is due on {case.deadline.isoformat()}.",
                            href="/app/recovery",
                        )
                    )
                    created += 1
            db.commit()
    return created
