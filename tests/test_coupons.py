"""Regression tests for coupon validation at checkout.

Bug found during clean-install verification (release/v1.0.0-commercial):
applying any active coupon returned HTTP 500 because SQLite returns naive
datetimes while the code compared them with `datetime.now(UTC)`
(`TypeError: can't compare offset-naive and offset-aware datetimes`).
"""
import os
import tempfile
from datetime import UTC, datetime, timedelta
from decimal import Decimal

_TEST_DIR = tempfile.mkdtemp(prefix="tc_coupons_")
os.environ["DATABASE_URL"] = f"sqlite:///{os.path.join(_TEST_DIR, 'test_coupons.db')}"

import pytest  # noqa: E402
from fastapi import HTTPException  # noqa: E402

# Import every model module so Base.metadata is complete before create_all
# (Coupon's FKs reference catalog tables registered elsewhere).
import core.models.catalog  # noqa: E402,F401
import core.models.commerce  # noqa: E402,F401
import core.models.specification  # noqa: E402,F401
import core.models.user  # noqa: E402,F401
from core.database import Base, SessionLocal, engine  # noqa: E402
from core.models.commerce import Coupon  # noqa: E402
from core.routers.commerce import validate_coupon  # noqa: E402


@pytest.fixture()
def db():
    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


def _coupon(db, **kwargs):
    defaults = dict(
        code="TECH10",
        description="test",
        discount_percent=10.0,
        discount_amount=0.0,
        min_order_amount=0.0,
        is_active=True,
        starts_at=datetime.now(UTC) - timedelta(days=1),
        expires_at=datetime.now(UTC) + timedelta(days=30),
    )
    defaults.update(kwargs)
    coupon = Coupon(**defaults)
    db.add(coupon)
    db.commit()
    return coupon


def test_active_coupon_returns_discount(db):
    """Naive datetime from SQLite must not raise when compared to UTC now."""
    _coupon(db)
    assert validate_coupon(db, "tech10", Decimal("10000.00")) == Decimal("1000.00")


def test_expired_coupon_rejected_not_500(db):
    _coupon(db, expires_at=datetime.now(UTC) - timedelta(days=2))
    with pytest.raises(HTTPException) as exc:
        validate_coupon(db, "TECH10", Decimal("10000.00"))
    assert exc.value.status_code == 400
    assert "expired" in exc.value.detail.lower()


def test_future_coupon_rejected(db):
    _coupon(db, starts_at=datetime.now(UTC) + timedelta(days=3))
    with pytest.raises(HTTPException) as exc:
        validate_coupon(db, "TECH10", Decimal("10000.00"))
    assert exc.value.status_code == 400
    assert "not active yet" in exc.value.detail.lower()


def test_flat_amount_coupon_and_min_order(db):
    _coupon(db, code="WELCOME500", discount_percent=0.0, discount_amount=500.0, min_order_amount=5000.0)
    assert validate_coupon(db, "WELCOME500", Decimal("6000.00")) == Decimal("500.0")
    with pytest.raises(HTTPException) as exc:
        validate_coupon(db, "WELCOME500", Decimal("1000.00"))
    assert "minimum order" in exc.value.detail.lower()


def test_max_discount_cap(db):
    _coupon(db, code="FESTIVE20", discount_percent=20.0, max_discount_amount=5000.0)
    # 20% of 100,000 = 20,000 -> capped at 5,000
    assert validate_coupon(db, "FESTIVE20", Decimal("100000.00")) == Decimal("5000.0")


def test_discount_never_exceeds_subtotal(db):
    _coupon(db, code="BIG", discount_percent=0.0, discount_amount=9000.0)
    assert validate_coupon(db, "BIG", Decimal("1000.00")) == Decimal("1000.00")


def test_unknown_and_inactive_coupon_rejected(db):
    with pytest.raises(HTTPException):
        validate_coupon(db, "NOPE", Decimal("1000.00"))
    _coupon(db, is_active=False)
    with pytest.raises(HTTPException):
        validate_coupon(db, "TECH10", Decimal("1000.00"))


def test_usage_limit_enforced(db):
    _coupon(db, usage_limit=5, used_count=5)
    with pytest.raises(HTTPException) as exc:
        validate_coupon(db, "TECH10", Decimal("1000.00"))
    assert "usage limit" in exc.value.detail.lower()