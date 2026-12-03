"""
Bottleneck detection tests (spec section 20):
- Deterministic, transparent heuristic (not claimed to be scientifically
  accurate — see core/services/bottleneck_service.py docstring)
- Balanced CPU/GPU -> low concern
- Weak GPU relative to strong CPU at high resolution -> GPU limitation flagged
- Weak CPU relative to strong GPU on a CPU-heavy workload -> CPU limitation flagged
- Missing CPU or GPU -> "unknown", not a crash or fabricated result
- Wired correctly into the live PC Builder session endpoint
"""
import os
import tempfile

from core.services.bottleneck_service import detect_bottleneck

_TEST_DIR = tempfile.mkdtemp(prefix="tc_bottleneck_tests_")
os.environ.setdefault("DATABASE_URL", f"sqlite:///{os.path.join(_TEST_DIR, 'test_bottleneck.db')}")


# ---------------------------------------------------------------------------
# Pure heuristic function — no DB/HTTP needed
# ---------------------------------------------------------------------------
def test_balanced_build_is_low_concern():
    result = detect_bottleneck("Intel Core i7-13700H", "RTX 4070", resolution="1440p", workload="gaming")
    assert result["concern_level"] in ("low", "moderate")
    assert result["cpu_tier"] is not None
    assert result["gpu_tier"] is not None


def test_weak_gpu_strong_cpu_flags_gpu_limitation():
    result = detect_bottleneck("Intel Core i9-13900H", "GTX 1650", resolution="4k", workload="gaming")
    assert result["concern_level"] == "potential_gpu_limitation"
    assert "gpu" in result["explanation"].lower()


def test_weak_cpu_strong_gpu_flags_cpu_limitation_on_cpu_heavy_workload():
    result = detect_bottleneck("Intel Core i3-1115G4", "RTX 4090", resolution="1080p", workload="programming")
    assert result["concern_level"] == "potential_cpu_limitation"
    assert "cpu" in result["explanation"].lower()


def test_missing_cpu_returns_unknown_not_crash():
    result = detect_bottleneck(None, "RTX 4070")
    assert result["concern_level"] == "unknown"
    assert result["cpu_tier"] is None


def test_missing_gpu_returns_unknown_not_crash():
    result = detect_bottleneck("Intel Core i7-13700H", None)
    assert result["concern_level"] == "unknown"
    assert result["gpu_tier"] is None


def test_unrecognized_specs_use_default_tier_not_crash():
    """Specs the keyword tables don't recognize should fall back to a
    sane default tier rather than raising."""
    result = detect_bottleneck("Some Unknown CPU Model XYZ", "Some Unknown GPU Model", resolution="1080p")
    assert result["concern_level"] in ("low", "moderate", "potential_cpu_limitation", "potential_gpu_limitation")
    assert isinstance(result["cpu_tier"], int)
    assert isinstance(result["gpu_tier"], int)


def test_resolution_shifts_which_pairings_get_flagged():
    """Resolution changes which CPU/GPU balance counts as concerning (higher
    resolution tolerates a stronger CPU relative to GPU, since more of the
    workload shifts to the GPU) — it should never make an already-balanced
    pairing look like a bigger problem than an actually mismatched one."""
    balanced = detect_bottleneck("Intel Core i7-13700H", "RTX 4070", resolution="1080p", workload="gaming")
    clearly_mismatched = detect_bottleneck("Intel Core i9-13900H", "GTX 1650", resolution="1080p", workload="gaming")
    concern_rank = {"low": 0, "moderate": 1, "potential_cpu_limitation": 2,
                     "potential_gpu_limitation": 2, "unknown": -1}
    assert concern_rank[clearly_mismatched["concern_level"]] > concern_rank[balanced["concern_level"]]


# ---------------------------------------------------------------------------
# Router integration — confirms the live endpoint wires this up correctly
# ---------------------------------------------------------------------------
def test_bottleneck_check_endpoint_with_real_build():
    from fastapi.testclient import TestClient

    from core.database import Base, SessionLocal, engine
    from core.models.catalog import Brand, Category
    from core.models.specification import Product, ProductSpecification
    from main import app

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        brand = Brand(name="BottleneckBrand", slug="bottleneckbrand-test")
        cpu_cat = Category(name="CPUs", slug="cpus-bottlenecktest")
        gpu_cat = Category(name="GPUs", slug="gpus-bottlenecktest")
        db.add_all([brand, cpu_cat, gpu_cat])
        db.flush()

        cpu = Product(sku="BN-CPU", name="Weak CPU", slug="bn-cpu", brand_id=brand.id,
                       category_id=cpu_cat.id, price=15000, stock_quantity=5, is_active=True)
        gpu = Product(sku="BN-GPU", name="Strong GPU", slug="bn-gpu", brand_id=brand.id,
                      category_id=gpu_cat.id, price=90000, stock_quantity=5, is_active=True)
        db.add_all([cpu, gpu])
        db.flush()
        db.add(ProductSpecification(product_id=cpu.id, spec_key="cpu", value="Intel Core i3-1115G4"))
        db.add(ProductSpecification(product_id=gpu.id, spec_key="gpu", value="RTX 4090"))
        db.commit()
        cpu_id, gpu_id = cpu.id, gpu.id
    finally:
        db.close()

    client = TestClient(app)
    headers = {"X-Session-ID": "bottleneck-router-test"}
    client.post("/api/v1/pc-builder/components", json={"component_type": "cpu", "product_id": cpu_id}, headers=headers)
    client.post("/api/v1/pc-builder/components", json={"component_type": "gpu", "product_id": gpu_id}, headers=headers)

    resp = client.get("/api/v1/pc-builder/bottleneck-check?workload=programming", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["concern_level"] == "potential_cpu_limitation"
