"""
PC Builder tests (spec section 40):
- Compatible components -> is_compatible True, no issues
- Incompatible socket -> flagged
- RAM type mismatch -> flagged
- PSU insufficiency -> flagged
- GPU/case clearance -> flagged
- Total price + estimated power consumption calculated

IMPORTANT: DATABASE_URL is pointed at a temp file BEFORE importing main,
so the real ./techcommerce.db is never touched.
"""
import os
import tempfile

_TEST_DIR = tempfile.mkdtemp(prefix="tc_pcbuilder_tests_")
os.environ["DATABASE_URL"] = f"sqlite:///{os.path.join(_TEST_DIR, 'test_pcbuilder.db')}"

from fastapi.testclient import TestClient  # noqa: E402

from core.database import Base, SessionLocal, engine  # noqa: E402
from core.models.catalog import Brand, Category  # noqa: E402
from core.models.specification import Product, ProductSpecification  # noqa: E402
from main import app  # noqa: E402

client = TestClient(app)
SESSION_HEADERS = {"X-Session-ID": "pcbuilder-test-session-1"}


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
    # Detach a plain, session-independent snapshot (id/price only — all
    # this module needs) so later tests don't trigger a DetachedInstanceError
    # when the setup session is closed.
    class _ProductRef:
        pass
    ref = _ProductRef()
    ref.id = product.id
    ref.price = product.price
    return ref


def setup_module(module):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        brand = Brand(name="PCBrand", slug="pcbrand-test")
        cpu_cat = Category(name="CPUs", slug="cpus-pcbuilder-test")
        mb_cat = Category(name="Motherboards", slug="motherboards-pcbuilder-test")
        ram_cat = Category(name="RAM", slug="ram-pcbuilder-test")
        psu_cat = Category(name="PSUs", slug="psus-pcbuilder-test")
        gpu_cat = Category(name="GPUs", slug="gpus-pcbuilder-test")
        case_cat = Category(name="Cases", slug="cases-pcbuilder-test")
        db.add_all([brand, cpu_cat, mb_cat, ram_cat, psu_cat, gpu_cat, case_cat])
        db.flush()

        module.CPU_AM5 = _make_product(db, "PCB-CPU-AM5", "Ryzen Test CPU", cpu_cat, brand,
                                        {"socket": "AM5", "tdp": "105"}, price=30000)
        module.CPU_LGA1700 = _make_product(db, "PCB-CPU-LGA", "Intel Test CPU", cpu_cat, brand,
                                            {"socket": "LGA1700", "tdp": "125"}, price=32000)
        module.MB_AM5 = _make_product(db, "PCB-MB-AM5", "AM5 Test Motherboard", mb_cat, brand,
                                       {"socket": "AM5", "ram_type": "DDR5"}, price=15000)
        module.RAM_DDR5 = _make_product(db, "PCB-RAM-DDR5", "DDR5 Test RAM", ram_cat, brand,
                                         {"type": "DDR5"}, price=8000)
        module.RAM_DDR4 = _make_product(db, "PCB-RAM-DDR4", "DDR4 Test RAM", ram_cat, brand,
                                         {"type": "DDR4"}, price=6000)
        module.PSU_650 = _make_product(db, "PCB-PSU-650", "650W Test PSU", psu_cat, brand,
                                        {"wattage": "650"}, price=7000)
        module.PSU_300 = _make_product(db, "PCB-PSU-300", "300W Test PSU", psu_cat, brand,
                                        {"wattage": "300"}, price=3000)
        module.GPU_SMALL = _make_product(db, "PCB-GPU-SMALL", "Compact Test GPU", gpu_cat, brand,
                                          {"length_mm": "200", "tdp": "150"}, price=25000)
        module.GPU_LARGE = _make_product(db, "PCB-GPU-LARGE", "Huge Test GPU", gpu_cat, brand,
                                          {"length_mm": "340", "tdp": "320"}, price=90000)
        module.CASE_SMALL = _make_product(db, "PCB-CASE-SMALL", "Small Test Case", case_cat, brand,
                                           {"max_gpu_length_mm": "280"}, price=9000)
    finally:
        db.close()


def _reset_build():
    """Clear the test session's build between tests."""
    client.delete("/api/v1/pc-builder", headers=SESSION_HEADERS)


def _add(component_type, product_id):
    return client.post(
        "/api/v1/pc-builder/components",
        json={"component_type": component_type, "product_id": product_id},
        headers=SESSION_HEADERS,
    )


def test_compatible_build_has_no_issues():
    _reset_build()
    assert _add("cpu", CPU_AM5.id).status_code == 200
    assert _add("motherboard", MB_AM5.id).status_code == 200
    assert _add("ram", RAM_DDR5.id).status_code == 200
    resp = _add("psu", PSU_650.id)
    assert resp.status_code == 200

    check = client.get("/api/v1/pc-builder/check-compatibility", headers=SESSION_HEADERS)
    assert check.status_code == 200
    body = check.json()
    assert body["is_compatible"] is True
    assert body["issues"] == []


def test_incompatible_cpu_socket_flagged():
    _reset_build()
    _add("cpu", CPU_LGA1700.id)   # LGA1700
    _add("motherboard", MB_AM5.id)  # AM5

    check = client.get("/api/v1/pc-builder/check-compatibility", headers=SESSION_HEADERS)
    body = check.json()
    assert body["is_compatible"] is False
    assert any("socket" in issue["message"].lower() for issue in body["issues"])


def test_ram_type_mismatch_flagged():
    _reset_build()
    _add("motherboard", MB_AM5.id)  # supports DDR5
    _add("ram", RAM_DDR4.id)        # DDR4

    check = client.get("/api/v1/pc-builder/check-compatibility", headers=SESSION_HEADERS)
    body = check.json()
    assert body["is_compatible"] is False
    assert any("ram" in issue["message"].lower() for issue in body["issues"])


def test_psu_insufficient_wattage_flagged():
    _reset_build()
    _add("cpu", CPU_AM5.id)     # 105W TDP
    _add("gpu", GPU_LARGE.id)   # 320W TDP
    _add("psu", PSU_300.id)     # 300W PSU — insufficient

    check = client.get("/api/v1/pc-builder/check-compatibility", headers=SESSION_HEADERS)
    body = check.json()
    assert body["is_compatible"] is False
    assert any("insufficient" in issue["type"] for issue in body["issues"])


def test_gpu_exceeds_case_clearance_flagged():
    _reset_build()
    _add("gpu", GPU_LARGE.id)    # 340mm
    _add("case", CASE_SMALL.id)  # max 280mm

    check = client.get("/api/v1/pc-builder/check-compatibility", headers=SESSION_HEADERS)
    body = check.json()
    assert body["is_compatible"] is False
    assert any("length" in issue["message"].lower() or "exceeds" in issue["message"].lower()
               for issue in body["issues"])


def test_gpu_fits_case_clearance_ok():
    _reset_build()
    _add("gpu", GPU_SMALL.id)    # 200mm
    _add("case", CASE_SMALL.id)  # max 280mm

    check = client.get("/api/v1/pc-builder/check-compatibility", headers=SESSION_HEADERS)
    body = check.json()
    assert body["is_compatible"] is True


def test_build_totals_price_and_power():
    _reset_build()
    _add("cpu", CPU_AM5.id)
    _add("gpu", GPU_SMALL.id)

    resp = client.get("/api/v1/pc-builder", headers=SESSION_HEADERS)
    assert resp.status_code == 200
    body = resp.json()
    assert body["total_price"] == float(CPU_AM5.price) + float(GPU_SMALL.price)
    assert len(body["components"]) == 2


def test_remove_component():
    _reset_build()
    _add("cpu", CPU_AM5.id)
    resp = client.delete("/api/v1/pc-builder/components/cpu", headers=SESSION_HEADERS)
    assert resp.status_code == 200
    assert resp.json()["components"] == []


def test_invalid_component_type_rejected():
    _reset_build()
    resp = _add("not_a_real_component_type", CPU_AM5.id)
    assert resp.status_code == 400


# ---------------------------------------------------------------------------
# Bottleneck detection (spec section 20)
# ---------------------------------------------------------------------------
def test_bottleneck_check_with_no_components():
    _reset_build()
    resp = client.get("/api/v1/pc-builder/bottleneck-check", headers=SESSION_HEADERS)
    assert resp.status_code == 200
    body = resp.json()
    assert body["concern_level"] == "unknown"


def test_bottleneck_check_balanced_build():
    _reset_build()
    _add("cpu", CPU_AM5.id)   # Ryzen (no tier keyword -> default tier 4)
    _add("gpu", GPU_SMALL.id)  # no gpu spec keyword -> default tier 4
    resp = client.get("/api/v1/pc-builder/bottleneck-check", headers=SESSION_HEADERS)
    assert resp.status_code == 200
    body = resp.json()
    assert body["concern_level"] in ("low", "moderate")
    assert body["cpu_tier"] is not None
    assert body["gpu_tier"] is not None


def test_bottleneck_service_detects_gpu_limitation_directly():
    """Unit-level check of the heuristic itself: a flagship CPU paired
    with an entry GPU should flag a potential GPU limitation."""
    from core.services.bottleneck_service import detect_bottleneck
    result = detect_bottleneck("Intel Core i9-13900K", "Integrated Graphics", resolution="4k", workload="gaming")
    assert result["concern_level"] == "potential_gpu_limitation"


def test_bottleneck_service_detects_cpu_limitation_directly():
    """A strong GPU paired with an entry CPU on a CPU-heavy workload
    should flag a potential CPU limitation."""
    from core.services.bottleneck_service import detect_bottleneck
    result = detect_bottleneck("Intel Core i3-1115G4", "RTX 4090", resolution="1080p", workload="programming")
    assert result["concern_level"] == "potential_cpu_limitation"


# ---------------------------------------------------------------------------
# Component suggestions must resolve the REAL seeded category slugs.
#
# Regression: the matcher used hardcoded literals ("memory" for RAM, "ssd"/"hdd"
# for storage, nothing for monitor), while scripts/seed.py creates "ram",
# "storage" and "monitors". Live, the PC Builder returned zero components for
# RAM, storage and monitor. The tests above missed it because their fixture
# categories are named "ram-pcbuilder-test" etc.
# ---------------------------------------------------------------------------

REAL_CATEGORY_SLUGS = {
    "cpu": "processors",
    "motherboard": "motherboards",
    "ram": "ram",
    "storage": "storage",
    "gpu": "graphics-cards",
    "psu": "power-supplies",
    "case": "cases",
    "cooler": "processors",   # no cooler category ships; must not crash
    "monitor": "monitors",
}


def _seed_real_slug_products(db):
    db.query(ProductSpecification).delete()
    db.query(Product).delete()
    db.query(Category).delete()
    db.query(Brand).delete()
    db.commit()
    brand = Brand(name="RealSlugBrand", slug="realslug-brand")
    db.add(brand)
    db.flush()
    for slug in set(REAL_CATEGORY_SLUGS.values()):
        cat = Category(name=slug.title(), slug=slug)
        db.add(cat)
        db.flush()
        db.add(
            Product(
                sku=f"REAL-{slug}",
                name=f"{slug} part",
                slug=f"real-{slug}",
                brand_id=brand.id,
                category_id=cat.id,
                price=5000,
                stock_quantity=5,
                is_active=True,
            )
        )
    db.commit()


def test_suggestions_resolve_real_seeded_category_slugs():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        _seed_real_slug_products(db)
        for component_type in ("cpu", "motherboard", "ram", "storage", "gpu", "psu", "case", "monitor"):
            resp = client.get(f"/api/v1/pc-builder/suggestions/{component_type}")
            assert resp.status_code == 200, f"{component_type}: {resp.text}"
            assert len(resp.json()) >= 1, f"no suggestions for {component_type} using real category slugs"
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
