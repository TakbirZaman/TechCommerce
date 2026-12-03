"""
Celery Application

Broker/backend: Redis (see docker-compose.yml). Task modules are
registered explicitly in `include` below — add new task modules there
as they're implemented (spec section 37: email, invoice generation,
order notifications, inventory alerts, search indexing, etc.)

This is intentionally a thin skeleton for now: only a healthcheck task
is implemented. Do not treat additional tasks as "already done" just
because this scaffold exists — see docs/activeContext.md for what's
actually wired up.
"""
import os

from celery import Celery

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

celery_app = Celery(
    "techcommerce",
    broker=REDIS_URL,
    backend=REDIS_URL,
    include=[
        "core.tasks.maintenance",
        "core.tasks.orders",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    worker_prefetch_multiplier=1,
)
