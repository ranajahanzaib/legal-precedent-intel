from celery import Celery
from celery.schedules import crontab

from precedent.settings import settings

broker = settings.redis_url or "redis://redis:6379/0"
celery_app = Celery("precedent", broker=broker, backend=broker,
                    include=["services.worker.tasks"])
celery_app.conf.update(
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    task_track_started=True,
    broker_connection_retry_on_startup=True,
    task_routes={"services.worker.tasks.*": {"queue": "precedent"}},
    beat_schedule={
        "purge-expired-brief-audits-daily": {
            "task": "services.worker.tasks.purge_expired_audits",
            "schedule": crontab(hour=3, minute=20),
        }
    },
)
