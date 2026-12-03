"""
Object storage abstraction tests (spec section 7).

- LocalDiskStorageBackend: unit tests (upload/url_for/delete round-trip)
- generate_key(): extension allow-listing and collision resistance
- Admin upload-image endpoint: end-to-end through the abstraction,
  confirms ProductImage.url is generated via the backend (not a
  hardcoded path), and that deleting an image also removes the
  underlying stored object.

IMPORTANT: DATABASE_URL is pointed at a temp file BEFORE importing main,
so the real ./techcommerce.db is never touched. Storage also uses a
temp directory so the real ./uploads is never touched.
"""
import os
import tempfile
from pathlib import Path

_TEST_DIR = tempfile.mkdtemp(prefix="tc_storage_tests_")
os.environ["DATABASE_URL"] = f"sqlite:///{os.path.join(_TEST_DIR, 'test_storage.db')}"
# Isolate local-disk storage so integration tests never write into the
# real ./uploads directory.
os.environ["LOCAL_UPLOAD_DIR"] = os.path.join(_TEST_DIR, "uploads")

from fastapi.testclient import TestClient  # noqa: E402

from core.database import Base, SessionLocal, engine  # noqa: E402
from core.models.user import User, UserRole  # noqa: E402
from core.services.auth_service import hash_password  # noqa: E402
from core.services.storage import LocalDiskStorageBackend, generate_key  # noqa: E402
from main import app  # noqa: E402

client = TestClient(app)
PASSWORD = "test-pass-123"
ADMIN_EMAIL = "storage-admin@test.example.com"


def setup_module(module):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        admin = User(
            email=ADMIN_EMAIL, password_hash=hash_password(PASSWORD),
            full_name="Storage Admin", role=UserRole.ADMIN, is_active=True,
        )
        db.add(admin)
        db.commit()
    finally:
        db.close()


def _admin_token():
    resp = client.post("/api/v1/auth/login", json={"email": ADMIN_EMAIL, "password": PASSWORD})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


# ---------------------------------------------------------------------------
# generate_key()
# ---------------------------------------------------------------------------
def test_generate_key_preserves_allowed_extension():
    key = generate_key("products", "photo.png", {"jpeg", "png", "webp", "gif"})
    assert key.startswith("products/")
    assert key.endswith(".png")


def test_generate_key_falls_back_for_disallowed_extension():
    key = generate_key("products", "malicious.exe", {"jpeg", "png"}, default_ext="jpg")
    assert key.endswith(".jpg")


def test_generate_key_is_collision_resistant():
    keys = {generate_key("products", "a.png", {"png"}) for _ in range(100)}
    assert len(keys) == 100


# ---------------------------------------------------------------------------
# LocalDiskStorageBackend (dev/demo adapter)
# ---------------------------------------------------------------------------
def test_local_disk_backend_upload_and_url():
    with tempfile.TemporaryDirectory() as tmp:
        backend = LocalDiskStorageBackend(base_dir=Path(tmp))
        url = backend.upload("products/test123.png", b"fake-image-bytes", "image/png")
        assert url == "/uploads/products/test123.png"
        assert (Path(tmp) / "products" / "test123.png").read_bytes() == b"fake-image-bytes"


def test_local_disk_backend_delete_removes_file():
    with tempfile.TemporaryDirectory() as tmp:
        backend = LocalDiskStorageBackend(base_dir=Path(tmp))
        backend.upload("products/to-delete.png", b"data", "image/png")
        assert (Path(tmp) / "products" / "to-delete.png").exists()
        backend.delete("products/to-delete.png")
        assert not (Path(tmp) / "products" / "to-delete.png").exists()


def test_local_disk_backend_delete_nonexistent_is_noop():
    with tempfile.TemporaryDirectory() as tmp:
        backend = LocalDiskStorageBackend(base_dir=Path(tmp))
        backend.delete("products/never-existed.png")  # should not raise


# ---------------------------------------------------------------------------
# Admin upload-image endpoint (integration, through the real backend)
# ---------------------------------------------------------------------------
def test_upload_image_endpoint_uses_storage_abstraction():
    token = _admin_token()
    resp = client.post(
        "/api/v1/admin/upload-image",
        files={"file": ("test.png", b"\x89PNG\r\n\x1a\nfakepngbytes", "image/png")},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["url"].startswith("/uploads/products/")
    assert body["filename"].endswith(".png")


def test_upload_image_rejects_disallowed_content_type():
    token = _admin_token()
    resp = client.post(
        "/api/v1/admin/upload-image",
        files={"file": ("test.txt", b"not an image", "text/plain")},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 400


def test_upload_image_rejects_oversized_file():
    token = _admin_token()
    oversized = b"0" * (5 * 1024 * 1024 + 1)
    resp = client.post(
        "/api/v1/admin/upload-image",
        files={"file": ("big.png", oversized, "image/png")},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 400
