"""
Instance Celery — broker Redis pour les tasks async (audit pipeline).
"""

from celery import Celery

from app.config import settings

celery = Celery(
    "regatta",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
)

celery.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_soft_time_limit=300,
    task_time_limit=360,
)

# Auto-discover tasks dans app/workers/
celery.autodiscover_tasks(["app.workers"])
