"""
Employee API Routes

Operational endpoints for employee staff. Every mutating endpoint is
gated by a specific permission (see core/services/permissions.py) —
never by role alone — so backend enforcement matches spec section 4:
"Backend APIs must enforce permissions and return HTTP 403 when
unauthorized," not just hidden frontend buttons.

Employees can: view products/inventory, restock, create/manage
operational requests, view+process orders within allowed statuses.
Employees CANNOT: change prices, create discounts/offers/coupons,
create/delete products, manage users/employees/roles.
"""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from core.database import get_db
from core.models.commerce import ALLOWED_ORDER_TRANSITIONS, Order, OrderStatus
from core.models.operations import (
    ALLOWED_REQUEST_TRANSITIONS,
    OperationalRequest,
    OperationalRequestStatus,
    OperationalRequestType,
)
from core.models.specification import Product
from core.models.user import AuditLog, User
from core.services.inventory_service import restock_product
from core.services.permissions import require_permission

router = APIRouter(prefix="/api/v1/employee", tags=["employee"])


def log_audit(db: Session, request: Request, user: User, action: str, resource: str,
              resource_id: int | None = None, details: dict | None = None) -> None:
    import json
    import logging
    try:
        db.add(AuditLog(
            user_id=user.id,
            action=action,
            resource=resource,
            resource_id=resource_id,
            details=json.dumps(details, default=str) if details else None,
            ip_address=request.client.host if request.client else None,
        ))
        db.commit()
    except Exception:
        logging.getLogger(__name__).warning("audit log write failed for %s/%s", resource, action, exc_info=True)


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------
class RestockRequest(BaseModel):
    product_id: int
    quantity: int
    reason: str | None = None


class OperationalRequestCreate(BaseModel):
    request_type: OperationalRequestType
    product_id: int | None = None
    quantity: int | None = None
    reason: str | None = None


class OperationalRequestReview(BaseModel):
    status: OperationalRequestStatus
    review_notes: str | None = None


class InventoryTransactionResponse(BaseModel):
    id: int
    product_id: int
    quantity: int
    transaction_type: str
    resulting_stock: int
    reason: str | None = None
    reference: str | None = None
    created_at: str

    @staticmethod
    def from_orm_obj(txn) -> "InventoryTransactionResponse":
        return InventoryTransactionResponse(
            id=txn.id,
            product_id=txn.product_id,
            quantity=txn.quantity,
            transaction_type=txn.transaction_type.value if hasattr(txn.transaction_type, "value") else str(txn.transaction_type),
            resulting_stock=txn.resulting_stock,
            reason=txn.reason,
            reference=txn.reference,
            created_at=txn.created_at.isoformat() if txn.created_at else "",
        )


class OrderStatusUpdate(BaseModel):
    order_status: OrderStatus


class OperationalRequestResponse(BaseModel):
    id: int
    request_type: str
    status: str
    product_id: int | None = None
    quantity: int | None = None
    reason: str | None = None
    requested_by_id: int
    reviewed_by_id: int | None = None
    review_notes: str | None = None
    created_at: str

    @staticmethod
    def from_orm_obj(req) -> "OperationalRequestResponse":
        return OperationalRequestResponse(
            id=req.id,
            request_type=req.request_type.value if hasattr(req.request_type, "value") else str(req.request_type),
            status=req.status.value if hasattr(req.status, "value") else str(req.status),
            product_id=req.product_id,
            quantity=req.quantity,
            reason=req.reason,
            requested_by_id=req.requested_by_id,
            reviewed_by_id=req.reviewed_by_id,
            review_notes=req.review_notes,
            created_at=req.created_at.isoformat() if req.created_at else "",
        )


# ---------------------------------------------------------------------------
# Products / Inventory (read + restock only — no create/delete/price change)
# ---------------------------------------------------------------------------
@router.get("/products", dependencies=[Depends(require_permission("products.read"))])
def list_products(page: int = 1, page_size: int = 20, low_stock_only: bool = False,
                   db: Session = Depends(get_db)):
    query = db.query(Product)
    if low_stock_only:
        query = query.filter(Product.stock_quantity <= 10)
    total = query.count()
    products = query.offset((page - 1) * page_size).limit(page_size).all()
    return {"products": products, "total": total, "page": page, "page_size": page_size}


@router.post("/inventory/restock", response_model=InventoryTransactionResponse)
def restock(
    payload: RestockRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_permission("inventory.restock")),
):
    """Directly restock a product. Employees are authorized for this
    specific operation (spec section 8/9)."""
    try:
        txn = restock_product(db, payload.product_id, payload.quantity, user, reason=payload.reason)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    log_audit(db, request, user, "restock", "product", payload.product_id,
              {"quantity": payload.quantity, "resulting_stock": txn.resulting_stock, "reason": payload.reason})
    return InventoryTransactionResponse.from_orm_obj(txn)


# ---------------------------------------------------------------------------
# Operational Requests
# ---------------------------------------------------------------------------
@router.post("/requests", dependencies=[Depends(require_permission("operations.create"))], response_model=OperationalRequestResponse)
def create_request(
    payload: OperationalRequestCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_permission("operations.create")),
):
    req = OperationalRequest(
        request_type=payload.request_type,
        product_id=payload.product_id,
        quantity=payload.quantity,
        reason=payload.reason,
        requested_by_id=user.id,
        status=OperationalRequestStatus.PENDING,
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    log_audit(db, request, user, "create", "operational_request", req.id,
              {"request_type": payload.request_type.value, "product_id": payload.product_id})
    return OperationalRequestResponse.from_orm_obj(req)


@router.get("/requests", dependencies=[Depends(require_permission("operations.read"))])
def list_requests(
    page: int = 1, page_size: int = 20, status_filter: OperationalRequestStatus | None = None,
    mine_only: bool = False,
    db: Session = Depends(get_db),
    user: User = Depends(require_permission("operations.read")),
):
    query = db.query(OperationalRequest).options(
        joinedload(OperationalRequest.product), joinedload(OperationalRequest.requested_by)
    )
    if status_filter:
        query = query.filter(OperationalRequest.status == status_filter)
    if mine_only:
        query = query.filter(OperationalRequest.requested_by_id == user.id)
    total = query.count()
    requests_ = query.order_by(OperationalRequest.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {
        "requests": [OperationalRequestResponse.from_orm_obj(r) for r in requests_],
        "total": total, "page": page, "page_size": page_size,
    }


@router.put("/requests/{request_id}/cancel", response_model=OperationalRequestResponse)
def cancel_request(
    request_id: int,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_permission("operations.create")),
):
    """Requesters can cancel their own still-pending request (soft transition,
    not deletion — spec section 9: prefer soft deletion for operational records)."""
    req = db.get(OperationalRequest, request_id)
    if req is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Request not found")
    if req.requested_by_id != user.id and not user.is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your request")
    if OperationalRequestStatus.CANCELLED not in ALLOWED_REQUEST_TRANSITIONS.get(req.status, set()):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                             detail=f"Cannot cancel a request in status {req.status.value}")
    req.status = OperationalRequestStatus.CANCELLED
    db.commit()
    log_audit(db, request, user, "cancel", "operational_request", req.id, {})
    return OperationalRequestResponse.from_orm_obj(req)


# ---------------------------------------------------------------------------
# Orders (read + allowed status transitions only)
# ---------------------------------------------------------------------------
@router.get("/orders", dependencies=[Depends(require_permission("orders.read"))])
def list_orders(page: int = 1, page_size: int = 20, order_status: str | None = None,
                 db: Session = Depends(get_db)):
    query = db.query(Order)
    if order_status:
        query = query.filter(Order.order_status == order_status)
    total = query.count()
    orders = query.options(joinedload(Order.items)).order_by(Order.created_at.desc()) \
        .offset((page - 1) * page_size).limit(page_size).all()
    return {"orders": orders, "total": total, "page": page, "page_size": page_size}


@router.get("/orders/{order_id}", dependencies=[Depends(require_permission("orders.read"))])
def get_order(order_id: int, db: Session = Depends(get_db)):
    order = db.execute(
        select(Order).options(joinedload(Order.items)).where(Order.id == order_id)
    ).unique().scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    return order


@router.put("/orders/{order_id}/status")
def update_order_status(
    order_id: int,
    payload: OrderStatusUpdate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_permission("orders.update_status")),
):
    """Employees may progress orders through the normal fulfillment
    lifecycle (e.g. PAID -> PROCESSING -> PACKED -> SHIPPED), but not
    into refund/cancellation states requiring admin judgment."""
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")

    current_status = OrderStatus(order.order_status)
    new_status = payload.order_status

    if new_status not in ALLOWED_ORDER_TRANSITIONS.get(current_status, set()):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                             detail=f"Cannot transition from {current_status.value} to {new_status.value}")

    # Employees are restricted from cancellation/refund states — those
    # require admin judgment (financial impact).
    if not user.is_admin and new_status in (OrderStatus.CANCELLED, OrderStatus.REFUNDED, OrderStatus.REFUND_REQUESTED):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                             detail="Employees cannot cancel or refund orders; escalate to an admin")

    order.order_status = new_status
    db.commit()
    log_audit(db, request, user, "update", "order_status", order.id,
              {"order_number": order.order_number, "from": current_status.value, "to": new_status.value})
    return order
