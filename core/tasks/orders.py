"""
Order background tasks — invoice PDF, notifications, low-stock alerts.
"""
from core.celery_app import celery_app
from core.database import SessionLocal


@celery_app.task(name="core.tasks.orders.generate_invoice")
def generate_invoice(order_number: str) -> str:
    from core.services.invoice_service import generate_invoice_pdf
    db = SessionLocal()
    try:
        url = generate_invoice_pdf(order_number, db)
        return url
    finally:
        db.close()

@celery_app.task(name="core.tasks.orders.send_order_notification")
def send_order_notification(order_number: str, event: str = "order_paid") -> str:
    from sqlalchemy import select

    from core.models.commerce import Order
    from core.services.notification_service import notify_order_created, notify_order_paid, notify_order_shipped
    db = SessionLocal()
    try:
        order = db.execute(select(Order).where(Order.order_number == order_number)).unique().scalar_one_or_none()
        if not order:
            return f"Order {order_number} not found"
        if event == "order_created":
            notify_order_created(order, db)
        elif event == "order_paid":
            notify_order_paid(order, db)
        elif event == "order_shipped":
            notify_order_shipped(order, db)
        return "ok"
    finally:
        db.close()
