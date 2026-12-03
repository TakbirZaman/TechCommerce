"""
Maintenance tasks — currently just a healthcheck/ping task to validate the
Celery + Redis wiring end-to-end in Docker Compose. Real background jobs
(invoice PDF generation, order/shipping notifications, low-stock alerts,
search index refresh) are a later implementation phase — see
docs/activeContext.md for current status before assuming any of those
are implemented.
"""
from core.celery_app import celery_app


@celery_app.task(name="core.tasks.maintenance.ping")
def ping() -> str:
    return "pong"
