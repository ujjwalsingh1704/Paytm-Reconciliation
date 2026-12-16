"""Runs an import in either the API process or a Celery worker."""

import logging

from sqlalchemy.orm import Session

from app.engine import reconcile_org, recompute_order_expectation
from app.models import AuditLog, ImportJob, Order, SourceFile
from app.pipeline import process_import

logger = logging.getLogger(__name__)


def execute_import(db: Session, job_id: str, actor: str = "System", role: str = "system") -> ImportJob:
    job = db.get(ImportJob, job_id)
    if job is None:
        raise LookupError(f"Import job {job_id} does not exist.")
    stored = db.get(SourceFile, job.file_id) if job.file_id else None
    if stored is None:
        job.status = "failed"
        job.message = "The uploaded file record is missing. Upload the file again."
        db.commit()
        return job
    job.status = "processing"
    db.commit()
    try:
        process_import(db, job, stored)
        for order in db.query(Order).filter(Order.org_id == job.org_id, Order.expected_net_paise == 0).all():
            recompute_order_expectation(db, order)
        db.commit()
        reconcile_org(db, job.org_id)
    except Exception:
        db.rollback()
        logger.exception("Import %s failed", job_id)
        job = db.get(ImportJob, job_id)
        job.status = "failed"
        job.message = "We could not process this file. Check the columns and format, then upload it again."
        db.commit()
        return job
    job = db.get(ImportJob, job_id)
    if job.status in {"queued", "processing"}:
        job.status = "completed"
    db.add(AuditLog(org_id=job.org_id, actor=actor, role=role, action="CSV_INGESTED", summary=job.message or "File processed.", reference=job.id))
    db.commit()
    return job
