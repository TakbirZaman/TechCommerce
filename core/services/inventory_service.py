"""
Inventory Service

Stock changes always go through record_inventory_transaction() so there's
an auditable ledger (spec section 8) instead of ad-hoc overwrites of
Product.stock_quantity. Uses SELECT ... FOR UPDATE (a no-op on SQLite,
enforced on Postgres) to guard against concurrent stock changes.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.models.commerce import InventoryTransaction, InventoryTransactionType
from core.models.specification import Product
from core.models.user import User


class InsufficientStockError(Exception):
    pass


def record_inventory_transaction(
    db: Session,
    product_id: int,
    quantity: int,
    transaction_type: InventoryTransactionType,
    performed_by: User | None = None,
    reason: str | None = None,
    reference: str | None = None,
    commit: bool = True,
) -> InventoryTransaction:
    """Apply a signed stock delta to a product and record the transaction.

    `quantity` is a signed delta: positive for RESTOCK/RETURN/RELEASE,
    negative for SALE/DAMAGE/RESERVATION (convention enforced by callers).
    Raises InsufficientStockError if the resulting stock would go negative.
    """
    # Lock the product row to prevent lost updates from concurrent transactions.
    product = db.execute(
        select(Product).where(Product.id == product_id).with_for_update()
    ).scalar_one_or_none()
    if product is None:
        raise ValueError(f"Product {product_id} not found")

    new_stock = product.stock_quantity + quantity
    if new_stock < 0:
        raise InsufficientStockError(
            f"Insufficient stock for product {product_id}: "
            f"current={product.stock_quantity}, requested_delta={quantity}"
        )

    product.stock_quantity = new_stock

    txn = InventoryTransaction(
        product_id=product_id,
        quantity=quantity,
        transaction_type=transaction_type,
        resulting_stock=new_stock,
        performed_by_id=performed_by.id if performed_by else None,
        reason=reason,
        reference=reference,
    )
    db.add(txn)

    if commit:
        db.commit()
        db.refresh(txn)

    return txn


def restock_product(
    db: Session,
    product_id: int,
    quantity: int,
    performed_by: User,
    reason: str | None = None,
    reference: str | None = None,
) -> InventoryTransaction:
    if quantity <= 0:
        raise ValueError("Restock quantity must be positive")
    return record_inventory_transaction(
        db, product_id, quantity, InventoryTransactionType.RESTOCK,
        performed_by=performed_by, reason=reason, reference=reference,
    )


def adjust_stock(
    db: Session,
    product_id: int,
    delta: int,
    performed_by: User,
    reason: str | None = None,
) -> InventoryTransaction:
    """Manual correction (delta may be positive or negative)."""
    return record_inventory_transaction(
        db, product_id, delta, InventoryTransactionType.ADJUSTMENT,
        performed_by=performed_by, reason=reason,
    )
