import os

from celery import Celery

from app.observability import configure_sentry
from app.settings import settings

configure_sentry(settings)

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
celery_app = Celery("rupeetrace", broker=REDIS_URL, backend=REDIS_URL, include=["app.tasks"])
celery_app.conf.update(
    task_serializer="json", accept_content=["json"], result_serializer="json",
    task_track_started=True, task_acks_late=True, worker_prefetch_multiplier=1,
    task_soft_time_limit=840, task_time_limit=900, timezone="UTC", enable_utc=True,
    beat_schedule={
        "generate-due-reports": {"task": "reports.run_due", "schedule": 60.0},
        "sync-connected-providers": {"task": "providers.sync_connected", "schedule": 3600.0},
        "check-recovery-deadlines": {"task": "recovery.check_deadlines", "schedule": 21600.0},
    },
)
