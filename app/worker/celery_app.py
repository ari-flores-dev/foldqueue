"""Celery app: Redis is the broker that carries tasks from the API to the workers."""

from celery import Celery

from app.config import settings

celery_app = Celery("foldqueue", broker=settings.redis_url, include=["app.worker.tasks"])
# Acknowledge a task only after it finishes, so a worker that crashes mid-job
# doesn't silently lose it
celery_app.conf.task_acks_late = True
