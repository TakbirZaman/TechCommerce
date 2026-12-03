"""
Comparison engine tests (spec section 40):
- Same category comparison succeeds
- Different category rejected
- Specification comparison returns category-aware spec keys
- Max items (4) enforced
- /winner scoring is direction-aware (see comparison_scoring.py)

IMPORTANT: DATABASE_URL is pointed at a temp file BEFORE importing main,
so the real ./techcommerce.db is never touched.
"""
import os
import tempfile

_TEST_DIR = tempfile.mkdtemp(prefix="tc_comparison_tests_")
os.environ["DATABASE_URL"] = f"sqlite:///{os.path.join(_TEST_DIR, 'test_comparison.db')}"

from fastapi.testclient import TestClient  # noqa: E402

from core.database import Base, SessionLocal, engine  # noqa: E402
from core.models.catalog import Brand, Category  # noqa: E402
from core.models.specification import Product, ProductSpecification  # noqa: E402
from main import app  # noqa: E402

client = TestClient(app)
SESSION_HEADERS = {"X-Session-ID": "comparison-test-session-1"}


def _make_product(db, sku, name, category, brand, specs: dict, price=10000):
    product = Product(
        sku=sku, name=name, slug=sku.lower(),
        brand_id=brand.id, category_id=category.id,
        price=price, stock_quantity=10, is_active=True,
    )
    db.add(product)
    db.flush()
    for key, value in specs.items():
        db.add(ProductSpecification(product_id=product.id, spec_key=key, value=str(value)))
    db.commit()
    db.refresh(product)

    class _ProductRef:
        pass
    ref = _ProductRef()
    ref.id = product.id
    ref.category_id = product.category_id
    return ref


def setup_module(module):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        brand = Brand(name="CompareBrand", slug="comparebrand-test")
        laptop_cat = Category(name="Laptops", slug="laptops-comparetest")
        phone_cat = Category(name="Phones", slug="phones-comparetest")
        db.add_all([brand, laptop_cat, phone_cat])
        db.flush()

        module.LAPTOP_A = _make_product(db, "CMP-LT-A", "Budget Laptop", laptop_cat, brand,
                                         {"ram_gb": "8", "storage_gb": "256"}, price=50000)
        module.LAPTOP_B = _make_product(db, "CMP-LT-B", "Premium Laptop", laptop_cat, brand,
                                         {"ram_gb": "32", "storage_gb": "1000"}, price=150000)
        module.PHONE_A = _make_product(db, "CMP-PH-A", "Test Phone", phone_cat, brand,
                                        {"ram_gb": "8", "storage_gb": "128"}, price=30000)
        for i in range(3):
            setattr(module, f"LAPTOP_EXTRA_{i}", _make_product(
                db, f"CMP-LT-EX{i}", f"Extra Laptop {i}", laptop_cat, brand,
                {"ram_gb": "16", "storage_gb": "512"}, price=80000,
            ))
    finally:
        db.close()


def _reset_comparison():
    sessions = client.get("/api/v1/compare/sessions", headers=SESSION_HEADERS)
    for comp in sessions.json():
        client.delete(f"/api/v1/compare/{comp['id']}", headers=SESSION_HEADERS)


def test_add_two_products_same_category_succeeds():
    _reset_comparison()
    r1 = client.post("/api/v1/compare/add", json={"product_id": LAPTOP_A.id}, headers=SESSION_HEADERS)
    assert r1.status_code == 200, r1.text
    r2 = client.post("/api/v1/compare/add", json={"product_id": LAPTOP_B.id}, headers=SESSION_HEADERS)
    assert r2.status_code == 200, r2.text
    assert r2.json()["product_count"] == 2


def test_different_categories_get_separate_comparisons():
    """Comparisons are scoped per-category per-session — adding a product
    from a different category doesn't mix it into the same comparison, it
    starts (or reuses) a separate comparison for that category."""
    _reset_comparison()
    r1 = client.post("/api/v1/compare/add", json={"product_id": LAPTOP_A.id}, headers=SESSION_HEADERS)
    r2 = client.post("/api/v1/compare/add", json={"product_id": PHONE_A.id}, headers=SESSION_HEADERS)
    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r1.json()["id"] != r2.json()["id"]
    assert r1.json()["category_name"] != r2.json()["category_name"]


def test_duplicate_product_rejected():
    _reset_comparison()
    client.post("/api/v1/compare/add", json={"product_id": LAPTOP_A.id}, headers=SESSION_HEADERS)
    resp = client.post("/api/v1/compare/add", json={"product_id": LAPTOP_A.id}, headers=SESSION_HEADERS)
    assert resp.status_code == 409


def test_max_four_items_enforced():
    _reset_comparison()
    ids = [LAPTOP_A.id, LAPTOP_B.id, LAPTOP_EXTRA_0.id, LAPTOP_EXTRA_1.id]
    for pid in ids:
        resp = client.post("/api/v1/compare/add", json={"product_id": pid}, headers=SESSION_HEADERS)
        assert resp.status_code == 200
    # 5th product should be rejected
    resp = client.post("/api/v1/compare/add", json={"product_id": LAPTOP_EXTRA_2.id}, headers=SESSION_HEADERS)
    assert resp.status_code == 400
    assert "maximum" in resp.json()["detail"].lower()


def test_comparison_detail_returns_category_aware_specs():
    _reset_comparison()
    add1 = client.post("/api/v1/compare/add", json={"product_id": LAPTOP_A.id}, headers=SESSION_HEADERS)
    comparison_id = add1.json()["id"]
    client.post("/api/v1/compare/add", json={"product_id": LAPTOP_B.id}, headers=SESSION_HEADERS)

    resp = client.get(f"/api/v1/compare/{comparison_id}", headers=SESSION_HEADERS)
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["products"]) == 2
    for product in body["products"]:
        assert "ram_gb" in product["specs"]
        assert "storage_gb" in product["specs"]


def test_winner_endpoint_prefers_better_specced_product():
    """LAPTOP_B has much better specs (32GB/1TB vs 8GB/256GB) at a higher
    price — the direction-aware scorer should still weigh it favorably on
    spec_score even though price_score favors LAPTOP_A."""
    _reset_comparison()
    add1 = client.post("/api/v1/compare/add", json={"product_id": LAPTOP_A.id}, headers=SESSION_HEADERS)
    comparison_id = add1.json()["id"]
    client.post("/api/v1/compare/add", json={"product_id": LAPTOP_B.id}, headers=SESSION_HEADERS)

    resp = client.get(f"/api/v1/compare/{comparison_id}/winner", headers=SESSION_HEADERS)
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["rankings"]) == 2

    laptop_b_entry = next(r for r in body["rankings"] if r["product_id"] == LAPTOP_B.id)
    laptop_a_entry = next(r for r in body["rankings"] if r["product_id"] == LAPTOP_A.id)
    # Spec score specifically (not overall, since price pulls the other way)
    # must favor the better-specced product.
    assert laptop_b_entry["spec_score"] > laptop_a_entry["spec_score"]
    # All scores must be finite and bounded — regression guard against the
    # old unbounded 1/price formula that could blow up for cheap products.
    for entry in body["rankings"]:
        assert 0.0 <= entry["price_score"] <= 1.0
        assert 0.0 <= entry["spec_score"] <= 1.0


def test_winner_requires_at_least_two_products():
    _reset_comparison()
    add1 = client.post("/api/v1/compare/add", json={"product_id": LAPTOP_A.id}, headers=SESSION_HEADERS)
    comparison_id = add1.json()["id"]
    resp = client.get(f"/api/v1/compare/{comparison_id}/winner", headers=SESSION_HEADERS)
    assert resp.status_code == 400


def test_remove_last_product_deletes_comparison():
    """Regression test: removing the only remaining product used to call a
    nonexistent Result.count() method and crash. Also verifies the
    comparison itself is cleaned up once empty."""
    _reset_comparison()
    add1 = client.post("/api/v1/compare/add", json={"product_id": LAPTOP_A.id}, headers=SESSION_HEADERS)
    comparison_id = add1.json()["id"]

    resp = client.delete(f"/api/v1/compare/{comparison_id}/products/{LAPTOP_A.id}", headers=SESSION_HEADERS)
    assert resp.status_code == 200, resp.text

    # Comparison should now be gone (empty comparisons are cleaned up)
    detail = client.get(f"/api/v1/compare/{comparison_id}", headers=SESSION_HEADERS)
    assert detail.status_code == 404


def test_remove_one_of_two_products_keeps_comparison():
    _reset_comparison()
    add1 = client.post("/api/v1/compare/add", json={"product_id": LAPTOP_A.id}, headers=SESSION_HEADERS)
    comparison_id = add1.json()["id"]
    client.post("/api/v1/compare/add", json={"product_id": LAPTOP_B.id}, headers=SESSION_HEADERS)

    resp = client.delete(f"/api/v1/compare/{comparison_id}/products/{LAPTOP_A.id}", headers=SESSION_HEADERS)
    assert resp.status_code == 200

    detail = client.get(f"/api/v1/compare/{comparison_id}", headers=SESSION_HEADERS)
    assert detail.status_code == 200
    assert len(detail.json()["products"]) == 1
