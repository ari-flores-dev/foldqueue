"""Background tasks. Each one opens its own database session and calls a service."""

from app.db import SessionLocal
from app.services import jobs
from app.worker.celery_app import celery_app


@celery_app.task(name="run_prediction")
def run_prediction(job_id: int) -> None:
    with SessionLocal() as db:
        jobs.run_prediction_job(db, job_id)
