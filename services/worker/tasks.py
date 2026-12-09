from datetime import UTC, datetime

from sqlalchemy import delete

from precedent.db import make_engine, session_factory
from precedent.ingestion.bulk import discover
from precedent.models import BriefAudit, IngestionJob
from services.worker.celery_app import celery_app


@celery_app.task(bind=True, autoretry_for=(OSError, TimeoutError), retry_backoff=True,
                 retry_jitter=True, max_retries=5, acks_late=True)
def inspect_snapshot(self, job_id: str, snapshot: str = "2026-06-30") -> dict:
    factory = session_factory(make_engine())
    with factory.begin() as session:
        job = session.get(IngestionJob, job_id)
        if job is None:
            return {"status": "missing", "job_id": job_id}
        job.status = "running"
        job.progress = {"stage": "metadata_discovery", "percent": 5}
    try:
        metadata = discover(snapshot)
    except Exception as exc:
        with factory.begin() as session:
            job = session.get(IngestionJob, job_id)
            if job:
                job.status = "failed"
                job.error = str(exc)
        raise
    with factory.begin() as session:
        job = session.get(IngestionJob, job_id)
        if job:
            job.status = "completed"
            job.progress = {"stage": "metadata_verified", "percent": 100, **metadata}
            job.updated_at = datetime.now(UTC)
    return {"status": "completed", "job_id": job_id, "metadata": metadata}


@celery_app.task(acks_late=True)
def purge_expired_audits() -> dict:
    factory = session_factory(make_engine())
    with factory.begin() as session:
        result = session.execute(delete(BriefAudit).where(BriefAudit.expires_at <= datetime.now(UTC)))
        return {"deleted_audits": getattr(result, "rowcount", 0) or 0,
                "completed_at": datetime.now(UTC).isoformat()}
