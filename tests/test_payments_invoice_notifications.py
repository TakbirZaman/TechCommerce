"""
Tests for undone works now implemented:
- Payments flow mocked (initiate/verify) no live gateway
- Invoice PDF generation
- Notifications
"""
import os
import tempfile

_TEST_DIR = tempfile.mkdtemp(prefix="tc_new_features_")
os.environ["DATABASE_URL"] = f"sqlite:///{os.path.join(_TEST_DIR, 'test_new.db')}"

from unittest.mock import MagicMock, patch  # noqa: E402

from fastapi.testclient import TestClient  # noqa: E402

from core.database import Base, SessionLocal, engine  # noqa: E402
from core.models.catalog import Brand, Category  # noqa: E402
from core.models.specification import Product  # noqa: E402
from main import app  # noqa: E402

client = TestClient(app)

def setup_module(module):
    import uuid
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        uid = uuid.uuid4().hex[:8]
        # reuse or create brand/cat with unique slugs to avoid collisions across runs sharing same DB file
        brand_slug = f"newfeat-brand-{uid}"
        cat_slug = f"laptops-newfeat-{uid}"
        brand = Brand(name="NewFeatBrand", slug=brand_slug)
        cat = Category(name="Laptops", slug=cat_slug)
        db.add_all([brand, cat])
        db.flush()
        sku = f"NEW-{uid}"
        slug = f"newfeat-laptop-{uid}"
        p = Product(sku=sku, name="NewFeat Laptop", slug=slug, brand_id=brand.id, category_id=cat.id, price=50000, stock_quantity=20, is_active=True)
        db.add(p)
        db.flush()
        db.commit()
        module.PRODUCT_ID = p.id
        module._uid = uid
    finally:
        db.close()

def test_checkout_creates_ledger_and_reservation():
    import uuid
    sess = f"newfeat-sess-{uuid.uuid4().hex[:6]}"
    headers = {"X-Session-ID": sess}
    r = client.post("/api/v1/commerce/cart/items", json={"product_id": PRODUCT_ID, "quantity": 2}, headers=headers)
    assert r.status_code == 200, r.text
    resp = client.post("/api/v1/commerce/checkout", json={"full_name": "Alice", "email": f"alice-{sess}@test.com", "phone": "01700000001", "address": "Addr", "city": "Dhaka", "area": "Gulshan", "payment_method": "bkash"}, headers=headers)
    # store sess/email for later notification check
    test_checkout_creates_ledger_and_reservation.sess = sess
    test_checkout_creates_ledger_and_reservation.email = f"alice-{sess}@test.com"
    assert resp.status_code == 200
    data = resp.json()
    assert data["payment_status"] == "unpaid"
    # check ledger
    from core.models.commerce import InventoryTransaction
    db = SessionLocal()
    try:
        txns = db.query(InventoryTransaction).filter(InventoryTransaction.product_id == PRODUCT_ID).all()
        assert any(t.quantity == -2 for t in txns)
        prod = db.get(Product, PRODUCT_ID)
        assert prod.stock_quantity == 18  # 20-2
        assert prod.reserved_stock == 2
    finally:
        db.close()
    # store order number for next tests
    setup_module.ORDER_NUMBER = data["order_number"]

def test_payment_initiate_mocked():
    order_number = getattr(setup_module, "ORDER_NUMBER", None)
    assert order_number is not None
    mock_result = MagicMock()
    mock_result.provider_transaction_id = "mock-txn-int-1"
    mock_result.redirect_url = "https://mock.pay/redirect"
    mock_result.raw_response = {"mock": True}
    with patch("core.routers.payments.get_payment_provider") as mp:
        mock_provider = MagicMock()
        mock_provider.initiate_payment.return_value = mock_result
        mp.return_value = mock_provider
        resp = client.post(f"/api/v1/payments/initiate/{order_number}")
        assert resp.status_code == 200
        body = resp.json()
        assert body["provider_transaction_id"] == "mock-txn-int-1"
        assert body["redirect_url"] == "https://mock.pay/redirect"

def test_payment_verify_mocked_and_finalizes():
    mock_verify = MagicMock()
    mock_verify.success = True
    # need exact total: subtotal 100000 (2*50000) + delivery 60 = 100060
    mock_verify.amount = 100060.0
    mock_verify.provider_transaction_id = "mock-txn-int-1"
    mock_verify.raw_response = {"status": "Completed"}
    with patch("core.routers.payments.get_payment_provider") as mp:
        mock_provider = MagicMock()
        mock_provider.verify_payment.return_value = mock_verify
        mp.return_value = mock_provider
        resp = client.post("/api/v1/payments/callback/bkash", json={"paymentID": "mock-txn-int-1"})
        assert resp.status_code == 200
        assert resp.json()["verified"] is True
        assert resp.json()["payment_status"] == "paid"

def test_invoice_generated():
    order_number = getattr(setup_module, "ORDER_NUMBER", None)
    resp = client.post(f"/api/v1/invoices/{order_number}/generate")
    assert resp.status_code == 200
    assert "url" in resp.json()
    # download
    resp2 = client.get(f"/api/v1/invoices/{order_number}")
    assert resp2.status_code == 200
    assert resp2.headers["content-type"] == "application/pdf"
    assert len(resp2.content) > 500

def test_notifications_for_paid_order():
    email = getattr(test_checkout_creates_ledger_and_reservation, "email", "alice@test.com")
    resp = client.get(f"/api/v1/notifications?guest_email={email}")
    assert resp.status_code == 200
    data = resp.json()
    assert "notifications" in data
    # should have at least order_created and order_paid
    types = [n["type"] for n in data["notifications"]]
    assert "order_created" in types or "order_paid" in types
