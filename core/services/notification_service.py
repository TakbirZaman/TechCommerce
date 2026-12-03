"""
Notification service — creates in-app notifications and logs email intent.
No real email provider is claimed; Celery task can send via SMTP when configured
(see .env.example EMAIL_* vars). All notifications are persisted so frontend can poll.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from core.models.commerce import Order
from core.models.notification import Notification


def create_notification(
    db: Session,
    *,
    user_id: int | None = None,
    guest_email: str | None = None,
    type: str,
    title: str,
    message: str,
) -> Notification:
    n = Notification(
        user_id=user_id,
        guest_email=guest_email,
        type=type,
        title=title,
        message=message,
    )
    db.add(n)
    db.commit()
    db.refresh(n)
    return n

def notify_order_created(order: Order, db: Session) -> Notification:
    return create_notification(
        db,
        guest_email=order.guest_email,
        type="order_created",
        title=f"Order {order.order_number} received",
        message=f"Your order {order.order_number} for ৳{float(order.total_amount):,.0f} is pending payment.",
    )

def notify_order_paid(order: Order, db: Session) -> Notification:
    return create_notification(
        db,
        guest_email=order.guest_email,
        type="order_paid",
        title=f"Payment confirmed for {order.order_number}",
        message=f"Payment of ৳{float(order.total_amount):,.0f} confirmed. Your order is being processed.",
    )

def notify_order_shipped(order: Order, db: Session) -> Notification:
    return create_notification(
        db,
        guest_email=order.guest_email,
        type="order_shipped",
        title=f"Order {order.order_number} shipped",
        message=f"Your order {order.order_number} has been shipped to {order.shipping_city}.",
    )

def notify_low_stock(product_name: str, sku: str, stock: int, db: Session) -> None:
    # Admin-facing notification; stored without user target, admin UI polls all unread low_stock types
    create_notification(
        db,
        type="low_stock",
        title=f"Low stock: {product_name}",
        message=f"SKU {sku} has only {stock} units left.",
    )
