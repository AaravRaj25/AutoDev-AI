"""Celery application instance for async workflow execution."""
from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "autodev_ai",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=60 * 30,  # 30 minutes hard limit for a full workflow run
    task_soft_time_limit=60 * 25,
    worker_prefetch_multiplier=1,
)
