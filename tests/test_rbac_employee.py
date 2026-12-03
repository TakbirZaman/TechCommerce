"""
RBAC / Employee role tests.

Verifies (spec section 40):
- Customer -> forbidden admin/employee endpoints (403/401)
- Employee -> forbidden price/discount/product-create/user-management endpoints (403)
- Employee -> allowed inventory restock, order status update within scope (200)
- Admin -> allowed everything employees can do, plus review requests
- Inventory restock creates an auditable InventoryTransaction row (ledger, not overwrite)
- Employees cannot cancel/refund orders (reserved for admin)
- Operational request lifecycle: create -> admin approve -> stock applied

IMPORTANT: DATABASE_URL is pointed at a temp file BEFORE importing main,
so the real ./techcommerce.db is never touched.
"""
import os
import tempfile

_TEST_DIR = tempfile.mkdtemp(prefix="tc_rbac_tests_")
os.environ["DATABASE_URL"] = f"sqlite:///{os.path.join(_TEST_DIR, 'test_rbac.db')}"

from fastapi.testclient import TestClient  # noqa: E402

from core.database import Base, SessionLocal, engine  # noqa: E402
from core.models.catalog import Brand, Category  # noqa: E402
from core.models.commerce import InventoryTransaction, OrderStatus  # noqa: E402
from core.models.specification import Product  # noqa: E402
from core.models.user import User, UserRole  # noqa: E402
from core.services.auth_service import hash_password  # noqa: E402
from core.services.permissions import sync_rbac_catalog  # noqa: E402
from main import app  # noqa: E402

CUSTOMER_EMAIL = "rbac-customer@test.example.com"
EMPLOYEE_EMAIL = "rbac-employee@test.example.com"
ADMIN_EMAIL = "rbac-admin@test.example.com"
PASSWORD = "test-pass-123"


def _make_user(db, email, role, is_active=True):
    user = User(
        email=email,
        password_hash=hash_password(PASSWORD),
        full_name=f"{role.value} user",
        role=role,
        is_active=is_active,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _login(client, email):
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def _auth_headers(token):
    return {"Authorization": f"Bearer {token}"}


def setup_module(module):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        sync_rbac_catalog(db)

        _make_user(db, CUSTOMER_EMAIL, UserRole.CUSTOMER)
        _make_user(db, EMPLOYEE_EMAIL, UserRole.EMPLOYEE)
        _make_user(db, ADMIN_EMAIL, UserRole.ADMIN)

        brand = Brand(name="TestBrand", slug="testbrand-rbac")
        category = Category(name="Laptops", slug="laptops-rbac")
        db.add_all([brand, category])
        db.flush()

        product = Product(
            sku="RBAC-SKU-1",
            name="RBAC Test Laptop",
            slug="rbac-test-laptop",
            brand_id=brand.id,
            category_id=category.id,
            price=1000,
            stock_quantity=20,
            is_active=True,
        )
        db.add(product)
        db.commit()
        module.PRODUCT_ID = product.id
    finally:
        db.close()


client = TestClient(app)


# ---------------------------------------------------------------------------
# Customer: forbidden everywhere in employee/admin space
# ---------------------------------------------------------------------------
def test_customer_forbidden_from_employee_endpoints():
    token = _login(client, CUSTOMER_EMAIL)
    resp = client.get("/api/v1/employee/products", headers=_auth_headers(token))
    assert resp.status_code == 403


def test_customer_forbidden_from_admin_endpoints():
    token = _login(client, CUSTOMER_EMAIL)
    resp = client.get("/api/v1/admin/dashboard", headers=_auth_headers(token))
    assert resp.status_code == 403


def test_unauthenticated_forbidden_from_employee_endpoints():
    resp = client.get("/api/v1/employee/products")
    assert resp.status_code == 401


# ---------------------------------------------------------------------------
# Employee: allowed inventory restock, forbidden price/discount/product mgmt
# ---------------------------------------------------------------------------
def test_employee_allowed_inventory_restock():
    token = _login(client, EMPLOYEE_EMAIL)
    resp = client.post(
        "/api/v1/employee/inventory/restock",
        json={"product_id": PRODUCT_ID, "quantity": 15, "reason": "supplier delivery"},
        headers=_auth_headers(token),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["resulting_stock"] == 35  # 20 + 15
    assert body["transaction_type"] == "restock"

    # Ledger row exists (not a raw overwrite)
    db = SessionLocal()
    try:
        txns = db.query(InventoryTransaction).filter(InventoryTransaction.product_id == PRODUCT_ID).all()
        assert any(t.quantity == 15 for t in txns)
        product = db.get(Product, PRODUCT_ID)
        assert product.stock_quantity == 35
    finally:
        db.close()


def test_employee_forbidden_from_price_update():
    """Employees must not be able to change product prices (admin-only router)."""
    token = _login(client, EMPLOYEE_EMAIL)
    resp = client.put(
        f"/api/v1/admin/products/{PRODUCT_ID}",
        json={"price": 1},
        headers=_auth_headers(token),
    )
    assert resp.status_code == 403


def test_employee_forbidden_from_discount_creation():
    token = _login(client, EMPLOYEE_EMAIL)
    resp = client.post(
        "/api/v1/admin/coupons",
        json={"code": "HACKED10", "discount_type": "percentage", "discount_value": 10},
        headers=_auth_headers(token),
    )
    assert resp.status_code == 403


def test_employee_forbidden_from_product_create():
    token = _login(client, EMPLOYEE_EMAIL)
    resp = client.post(
        "/api/v1/admin/products",
        json={"sku": "SHOULD-FAIL", "name": "x", "slug": "x", "brand_id": 1, "category_id": 1, "price": 1},
        headers=_auth_headers(token),
    )
    assert resp.status_code == 403


def test_employee_forbidden_from_user_management():
    token = _login(client, EMPLOYEE_EMAIL)
    resp = client.get("/api/v1/admin/users", headers=_auth_headers(token))
    assert resp.status_code == 403


def test_employee_forbidden_from_employee_creation():
    """Only admins may create employee/admin accounts."""
    token = _login(client, EMPLOYEE_EMAIL)
    resp = client.post(
        "/api/v1/admin/users",
        json={"email": "new-employee@test.example.com", "password": "x", "full_name": "x", "role": "employee"},
        headers=_auth_headers(token),
    )
    assert resp.status_code == 403


def test_employee_forbidden_from_cancelling_orders():
    token = _login(client, EMPLOYEE_EMAIL)
    # Order doesn't need to exist for the permission/role check to fire first
    # on a nonexistent id — but to test the *role* restriction specifically,
    # we need a real order in a cancellable state.
    db = SessionLocal()
    try:
        from core.models.commerce import Order
        order = Order(
            order_number="RBAC-ORD-1",
            guest_email="x@example.com",
            guest_name="X",
            guest_phone="01700000002",
            subtotal=100, total_amount=100,
            payment_method="bkash",
            shipping_address="123 Test St",
            shipping_city="Dhaka",
            shipping_area="Gulshan",
            order_status=OrderStatus.PENDING,
        )
        db.add(order)
        db.commit()
        db.refresh(order)
        order_id = order.id
    finally:
        db.close()

    resp = client.put(
        f"/api/v1/employee/orders/{order_id}/status",
        json={"order_status": "cancelled"},
        headers=_auth_headers(token),
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# Admin: allowed everything
# ---------------------------------------------------------------------------
def test_admin_allowed_price_update():
    token = _login(client, ADMIN_EMAIL)
    resp = client.put(
        f"/api/v1/admin/products/{PRODUCT_ID}",
        json={"price": 999},
        headers=_auth_headers(token),
    )
    assert resp.status_code == 200, resp.text


def test_admin_allowed_employee_endpoints_too():
    token = _login(client, ADMIN_EMAIL)
    resp = client.get("/api/v1/employee/products", headers=_auth_headers(token))
    assert resp.status_code == 200


# ---------------------------------------------------------------------------
# Operational request lifecycle
# ---------------------------------------------------------------------------
def test_operational_request_lifecycle_restock_approval():
    emp_token = _login(client, EMPLOYEE_EMAIL)
    admin_token = _login(client, ADMIN_EMAIL)

    db = SessionLocal()
    try:
        stock_before = db.get(Product, PRODUCT_ID).stock_quantity
    finally:
        db.close()

    create_resp = client.post(
        "/api/v1/employee/requests",
        json={"request_type": "restock", "product_id": PRODUCT_ID, "quantity": 5, "reason": "low stock"},
        headers=_auth_headers(emp_token),
    )
    assert create_resp.status_code == 200, create_resp.text
    request_id = create_resp.json()["id"]
    assert create_resp.json()["status"] == "pending"

    # Employee cannot review their own request (no operations.review permission)
    self_review_resp = client.put(
        f"/api/v1/admin/operational-requests/{request_id}/review",
        json={"status": "approved"},
        headers=_auth_headers(emp_token),
    )
    assert self_review_resp.status_code == 403

    approve_resp = client.put(
        f"/api/v1/admin/operational-requests/{request_id}/review",
        json={"status": "approved", "review_notes": "looks good"},
        headers=_auth_headers(admin_token),
    )
    assert approve_resp.status_code == 200, approve_resp.text
    assert approve_resp.json()["status"] == "completed"  # auto-completed once stock applied

    db = SessionLocal()
    try:
        stock_after = db.get(Product, PRODUCT_ID).stock_quantity
        assert stock_after == stock_before + 5
    finally:
        db.close()


def test_employee_can_cancel_own_pending_request():
    emp_token = _login(client, EMPLOYEE_EMAIL)
    create_resp = client.post(
        "/api/v1/employee/requests",
        json={"request_type": "restock", "product_id": PRODUCT_ID, "quantity": 3, "reason": "test cancel"},
        headers=_auth_headers(emp_token),
    )
    request_id = create_resp.json()["id"]

    cancel_resp = client.put(
        f"/api/v1/employee/requests/{request_id}/cancel",
        headers=_auth_headers(emp_token),
    )
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["status"] == "cancelled"


# ---------------------------------------------------------------------------
# Permission resolution sanity check
# ---------------------------------------------------------------------------
def test_role_permission_catalog_matches_spec_expectations():
    from core.services.permissions import get_user_permissions

    db = SessionLocal()
    try:
        employee = db.query(User).filter(User.email == EMPLOYEE_EMAIL).first()
        perms = get_user_permissions(db, employee)
        assert "inventory.restock" in perms
        assert "orders.update_status" in perms
        assert "pricing.update" not in perms
        assert "discounts.create" not in perms
        assert "products.create" not in perms
        assert "employees.manage" not in perms
        assert "roles.manage" not in perms
    finally:
        db.close()
