"""
Payments API Routes (spec section 16)

Flow:
  1. Checkout (core/routers/commerce.py) creates an Order with
     payment_status=UNPAID and no Payment row yet.
  2. POST /api/v1/payments/initiate/{order_number} calls the configured
     gateway adapter (core/services/payment_providers.py) to start a
     payment and creates a Payment row (status=INITIATED). Returns the
     redirect_url for the frontend to send the customer to.
  3. The gateway redirects the customer back to
     POST /api/v1/payments/callback/{gateway}, which does NOT trust the
     callback payload's claimed status — it calls verify_payment() to
     query the gateway's own API server-side, and only then updates
     Payment/Order status. This is the authoritative confirmation path.
  4. Idempotency: verify_payment() is safe to call multiple times (e.g.
     duplicate callback delivery); the order is only transitioned to
     PAID once, guarded by payment_status still being INITIATED/PENDING.
"""
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.database import get_db
from core.models.commerce import InventoryTransactionType, Order, OrderStatus, Payment, PaymentMethod, PaymentStatus
from core.models.specification import Product
from core.services.inventory_service import record_inventory_transaction
from core.services.payment_providers import (
    PaymentConfigurationError,
    PaymentVerificationError,
    get_payment_provider,
)

router = APIRouter(prefix="/api/v1/payments", tags=["payments"])


class PaymentInitiationResponse(BaseModel):
    order_number: str
    provider_transaction_id: str
    redirect_url: str | None
    payment_status: str


class PaymentCallbackResponse(BaseModel):
    order_number: str
    payment_status: str
    order_status: str
    verified: bool


def _get_order_or_404(db: Session, order_number: str) -> Order:
    order = db.execute(select(Order).where(Order.order_number == order_number)).scalar_one_or_none()
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    return order


@router.post("/initiate/{order_number}", response_model=PaymentInitiationResponse)
def initiate_payment(order_number: str, request: Request, db: Session = Depends(get_db)):
    """Start a payment for an existing (UNPAID) order with the gateway
    matching its selected payment_method."""
    order = _get_order_or_404(db, order_number)

    if order.payment_status == PaymentStatus.PAID:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Order is already paid")

    # Idempotency: if a payment was already initiated for this order and
    # is still awaiting confirmation, re-use it rather than creating a
    # second, orphaned gateway transaction.
    existing = db.execute(select(Payment).where(Payment.order_id == order.id)).scalar_one_or_none()
    if existing and existing.status in (PaymentStatus.INITIATED, PaymentStatus.PENDING) and existing.transaction_id:
        return PaymentInitiationResponse(
            order_number=order.order_number,
            provider_transaction_id=existing.transaction_id,
            redirect_url=None,  # caller should re-derive/store the redirect URL themselves if needed
            payment_status=existing.status.value,
        )

    try:
        provider = get_payment_provider(order.payment_method.value)
        callback_url = f"{request.base_url}api/v1/payments/callback/{order.payment_method.value}"
        result = provider.initiate_payment(
            order_number=order.order_number,
            amount=float(order.total_amount),
            currency="BDT",
            callback_url=callback_url,
            customer_phone=order.guest_phone,
        )
    except PaymentConfigurationError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))

    if existing:
        payment = existing
        payment.transaction_id = result.provider_transaction_id
        payment.status = PaymentStatus.INITIATED
        payment.gateway_response = str(result.raw_response)
    else:
        payment = Payment(
            order_id=order.id,
            gateway=order.payment_method,
            transaction_id=result.provider_transaction_id,
            amount=order.total_amount,
            currency="BDT",
            status=PaymentStatus.INITIATED,
            gateway_response=str(result.raw_response),
        )
        db.add(payment)

    order.payment_status = PaymentStatus.PENDING
    if order.order_status == OrderStatus.PENDING:
        order.order_status = OrderStatus.PAYMENT_PENDING

    db.commit()

    return PaymentInitiationResponse(
        order_number=order.order_number,
        provider_transaction_id=result.provider_transaction_id,
        redirect_url=result.redirect_url,
        payment_status=payment.status.value,
    )


@router.post("/callback/{gateway}", response_model=PaymentCallbackResponse)
def payment_callback(
    gateway: str,
    payload: dict,
    db: Session = Depends(get_db),
):
    """Gateway calls this after the customer completes (or abandons)
    payment. The callback payload's claimed status is NEVER trusted
    directly — verify_payment() re-queries the gateway's own API to get
    the authoritative result before touching Payment/Order state.
    """
    try:
        PaymentMethod(gateway.lower())
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unknown gateway: {gateway}")

    provider_transaction_id = (
        payload.get("paymentID")  # bKash
        or payload.get("paymentReferenceId")  # Nagad
        or payload.get("tran_id")  # SSLCommerz
        or payload.get("provider_transaction_id")
    )
    if not provider_transaction_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing provider transaction reference")

    payment = db.execute(
        select(Payment).where(Payment.transaction_id == provider_transaction_id)
    ).scalar_one_or_none()
    if payment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No matching payment found")

    order = db.get(Order, payment.order_id)

    # Idempotency guard: if this payment is already resolved (PAID or
    # FAILED), don't re-process a duplicate/replayed callback — just
    # report the current state.
    if payment.status in (PaymentStatus.PAID, PaymentStatus.FAILED):
        return PaymentCallbackResponse(
            order_number=order.order_number,
            payment_status=payment.status.value,
            order_status=order.order_status.value,
            verified=payment.status == PaymentStatus.PAID,
        )

    try:
        provider = get_payment_provider(gateway)
        result = provider.verify_payment(provider_transaction_id)
    except (PaymentConfigurationError, PaymentVerificationError) as e:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(e))

    payment.gateway_response = str(result.raw_response)

    if result.success:
        # Server-side amount check — don't trust a gateway that reports
        # success but for a different amount than we expect.
        if abs(result.amount - float(order.total_amount)) > 0.01:
            payment.status = PaymentStatus.FAILED
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Payment amount mismatch: expected {order.total_amount}, gateway reported {result.amount}",
            )
        payment.status = PaymentStatus.PAID
        payment.paid_at = datetime.now(UTC)
        order.payment_status = PaymentStatus.PAID
        if order.order_status in (OrderStatus.PENDING, OrderStatus.PAYMENT_PENDING):
            order.order_status = OrderStatus.PAID
        # Finalize inventory: reservation becomes sale (stock already decremented at checkout,
        # just clear reserved_stock and record SALE ledger entry)
        for item in order.items:
            try:
                prod = db.get(Product, item.product_id)
                if prod and prod.reserved_stock >= item.quantity:
                    prod.reserved_stock -= item.quantity
                record_inventory_transaction(
                    db, item.product_id, 0, InventoryTransactionType.SALE,
                    reason=f"Sale finalized for order {order.order_number}",
                    reference=order.order_number, commit=False,
                )
            except Exception:
                pass  # don't fail payment on audit error
        # Trigger invoice + notification asynchronously (best-effort)
        try:
            from core.services.invoice_service import generate_invoice_pdf
            from core.services.notification_service import notify_order_paid
            generate_invoice_pdf(order.order_number, db)
            notify_order_paid(order, db)
        except Exception:
            pass
    else:
        payment.status = PaymentStatus.FAILED
        order.payment_status = PaymentStatus.FAILED
        # Release reserved stock on failure (ledger RELEASE + restore stock)
        for item in order.items:
            try:
                record_inventory_transaction(
                    db, item.product_id, item.quantity, InventoryTransactionType.RELEASE,
                    reason=f"Payment failed — release reservation for order {order.order_number}",
                    reference=order.order_number, commit=False,
                )
                prod = db.get(Product, item.product_id)
                if prod and prod.reserved_stock >= item.quantity:
                    prod.reserved_stock -= item.quantity
            except Exception:
                pass

    db.commit()

    return PaymentCallbackResponse(
        order_number=order.order_number,
        payment_status=payment.status.value,
        order_status=order.order_status.value,
        verified=result.success,
    )


@router.get("/status/{order_number}", response_model=PaymentCallbackResponse)
def get_payment_status(order_number: str, db: Session = Depends(get_db)):
    """Poll the current payment/order status for an order (used by the
    frontend after redirecting back from the gateway, before/instead of
    relying solely on the server-to-server callback)."""
    order = _get_order_or_404(db, order_number)
    payment = db.execute(select(Payment).where(Payment.order_id == order.id)).scalar_one_or_none()
    return PaymentCallbackResponse(
        order_number=order.order_number,
        payment_status=(payment.status.value if payment else order.payment_status.value),
        order_status=order.order_status.value,
        verified=bool(payment and payment.status == PaymentStatus.PAID),
    )
