"""
AI Product Advisor tests (spec section 40 + 21/22):
- Requirement extraction (budget, category, use case, budget range)
- Product retrieval (only real DB products returned — never hallucinated)
- Ranking (better-specced/better-fit products score higher)
- No nonexistent products (recommendations always reference real product IDs)

IMPORTANT: DATABASE_URL is pointed at a temp file BEFORE importing main,
so the real ./techcommerce.db is never touched.
"""
import os
import tempfile

_TEST_DIR = tempfile.mkdtemp(prefix="tc_advisor_tests_")
os.environ["DATABASE_URL"] = f"sqlite:///{os.path.join(_TEST_DIR, 'test_advisor.db')}"

from fastapi.testclient import TestClient  # noqa: E402

from core.database import Base, SessionLocal, engine  # noqa: E402
from core.models.catalog import Brand, Category  # noqa: E402
from core.models.specification import Product, ProductSpecification  # noqa: E402
from core.routers.advisor import extract_requirements  # noqa: E402
from main import app  # noqa: E402

client = TestClient(app)


def _make_product(db, sku, name, category, brand, specs: dict, price):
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
    ref.name = product.name
    ref.price = product.price
    return ref


def setup_module(module):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        brand = Brand(name="AdvisorBrand", slug="advisorbrand-test")
        laptop_cat = Category(name="Laptops", slug="laptops-advisortest")
        db.add_all([brand, laptop_cat])
        db.flush()

        module.CHEAP_WEAK = _make_product(
            db, "ADV-CHEAP", "Budget Laptop", laptop_cat, brand,
            {"ram_gb": "4GB", "storage_gb": "128GB", "cpu": "Intel i3-1115G4"},
            price=35000,
        )
        module.MID_PROGRAMMING = _make_product(
            db, "ADV-MID", "Programmer Laptop", laptop_cat, brand,
            {"ram_gb": "16GB", "storage_gb": "512GB", "cpu": "AMD Ryzen 5 5600H"},
            price=85000,
        )
        module.PREMIUM_GAMING = _make_product(
            db, "ADV-PREMIUM", "Gaming Laptop", laptop_cat, brand,
            {"ram_gb": "32GB", "storage_gb": "1TB", "cpu": "Intel i9-13900H", "gpu": "RTX 4070"},
            price=250000,
        )
        module.OUT_OF_BUDGET = _make_product(
            db, "ADV-EXPENSIVE", "Ultra Premium Laptop", laptop_cat, brand,
            {"ram_gb": "64GB", "storage_gb": "2TB", "cpu": "Intel i9-14900HX"},
            price=500000,
        )
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Requirement extraction (pure function, no DB/HTTP needed)
# ---------------------------------------------------------------------------
def test_extract_budget_under_k_shorthand():
    req = extract_requirements("Suggest me a laptop under 100k for programming")
    assert req.budget_max == 100000
    assert req.category == "laptop"
    assert req.use_case == "programming"


def test_extract_budget_plain_number():
    req = extract_requirements("phone under 40000 with a good camera")
    assert req.budget_max == 40000
    assert req.category == "phone"


def test_extract_budget_range():
    req = extract_requirements("build me a gaming pc between 100k and 150k")
    assert req.budget_min == 100000
    assert req.budget_max == 150000
    assert req.use_case == "gaming"


def test_extract_use_case_gaming():
    req = extract_requirements("which GPU should I buy for 1440p gaming?")
    assert req.category == "gpu"
    assert req.use_case == "gaming"


def test_extract_no_budget_present():
    req = extract_requirements("best laptop for students")
    assert req.budget_max is None
    assert req.use_case == "student"


def test_extract_unrecognized_category_returns_none():
    req = extract_requirements("what should I eat for lunch")
    assert req.category is None
    assert req.budget_max is None


# ---------------------------------------------------------------------------
# Product retrieval + ranking (full HTTP round-trip against real DB rows)
# ---------------------------------------------------------------------------
def test_recommend_only_returns_real_database_products():
    """Every recommended product ID must correspond to a real seeded
    product — the advisor must never invent products (spec section 21)."""
    resp = client.post("/api/v1/advisor/recommend", json={"query": "laptop under 300000"})
    assert resp.status_code == 200
    body = resp.json()
    known_ids = {CHEAP_WEAK.id, MID_PROGRAMMING.id, PREMIUM_GAMING.id, OUT_OF_BUDGET.id}
    for rec in body["recommendations"]:
        assert rec["id"] in known_ids
        # Every field must trace back to values we actually seeded
        assert rec["name"] in {CHEAP_WEAK.name, MID_PROGRAMMING.name, PREMIUM_GAMING.name, OUT_OF_BUDGET.name}


def test_recommend_respects_budget_max():
    resp = client.post("/api/v1/advisor/recommend", json={"query": "laptop under 90000"})
    body = resp.json()
    assert body["extracted_requirements"]["budget_max"] == 90000
    returned_ids = {r["id"] for r in body["recommendations"]}
    # OUT_OF_BUDGET (500000) and PREMIUM_GAMING (250000) are far outside the
    # 10%-tolerance budget ceiling and should not appear.
    assert OUT_OF_BUDGET.id not in returned_ids
    assert PREMIUM_GAMING.id not in returned_ids


def test_recommend_ranks_better_fit_higher_for_programming():
    """For a programming query with a generous budget, the 16GB RAM
    programming-oriented laptop should outrank the 4GB budget laptop."""
    resp = client.post("/api/v1/advisor/recommend", json={"query": "laptop under 300000 for programming"})
    body = resp.json()
    scores = {r["id"]: r["score"] for r in body["recommendations"]}
    assert MID_PROGRAMMING.id in scores
    assert CHEAP_WEAK.id in scores
    assert scores[MID_PROGRAMMING.id] > scores[CHEAP_WEAK.id]


def test_recommend_no_matches_returns_empty_not_fabricated():
    """A budget far below any real product's price should return an empty,
    honest result rather than a fabricated product."""
    resp = client.post("/api/v1/advisor/recommend", json={"query": "laptop under 5000"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["recommendations"] == []
    assert "no products found" in body["message"].lower()


def test_recommend_reasons_and_tradeoffs_are_present():
    resp = client.post("/api/v1/advisor/recommend", json={"query": "laptop under 300000"})
    body = resp.json()
    assert len(body["recommendations"]) > 0
    for rec in body["recommendations"]:
        assert isinstance(rec["reasons"], list)
        assert isinstance(rec["tradeoffs"], list)
        assert isinstance(rec["specs"], dict)


def test_recommend_total_candidates_matches_reality():
    """total_candidates should reflect how many real products matched the
    filter, not be arbitrarily inflated."""
    resp = client.post("/api/v1/advisor/recommend", json={"query": "laptop"})
    body = resp.json()
    assert body["total_candidates"] == 4  # all 4 seeded laptops, no budget filter
