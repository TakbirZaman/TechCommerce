"""
Object Storage Abstraction (spec section 7 / target stack)

Business logic must never be tightly coupled to a specific storage
provider. This module exposes a small StorageBackend protocol plus:

  - S3StorageBackend: works against AWS S3 *or* Cloudflare R2 (R2 is
    S3-API-compatible; only the endpoint URL differs — see
    S3_ENDPOINT_URL in .env.example).
  - LocalDiskStorageBackend: a development/demo fallback used when no
    S3-compatible credentials are configured, so local dev keeps
    working out of the box. This is explicitly a dev/demo adapter per
    the "no fake implementations for production business logic unless
    explicitly isolated as development/demo adapters" rule — it must
    not be used in production deployments (S3_BUCKET_NAME unset).

Callers (e.g. core/routers/admin.py's image upload endpoint, future
invoice PDF generation) should depend on `get_storage_backend()` and
the `StorageBackend` protocol only, never import boto3 or local
filesystem paths directly.
"""
from __future__ import annotations

import os
import uuid
from pathlib import Path
from typing import Protocol


class StorageBackend(Protocol):
    def upload(self, key: str, data: bytes, content_type: str) -> str:
        """Store `data` under `key`, return a publicly-servable URL."""
        ...

    def delete(self, key: str) -> None:
        """Delete the object at `key`, if it exists."""
        ...

    def url_for(self, key: str) -> str:
        """Return the public URL for an already-stored key."""
        ...


class S3StorageBackend:
    """AWS S3 or Cloudflare R2 (S3-API-compatible) backend.

    Cloudflare R2: set S3_ENDPOINT_URL to your R2 account endpoint
    (https://<account_id>.r2.cloudflarestorage.com) and S3_REGION=auto.
    AWS S3: leave S3_ENDPOINT_URL unset and set a real S3_REGION.
    """

    def __init__(self, bucket: str, endpoint_url: str | None, access_key: str,
                 secret_key: str, region: str, public_base_url: str | None = None):
        import boto3

        self.bucket = bucket
        self._client = boto3.client(
            "s3",
            endpoint_url=endpoint_url or None,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            region_name=region,
        )
        # If not given, fall back to constructing a virtual-hosted-style URL.
        # Real deployments should set a CDN/public base URL explicitly.
        self._public_base_url = public_base_url or (
            f"{endpoint_url.rstrip('/')}/{bucket}" if endpoint_url else
            f"https://{bucket}.s3.{region}.amazonaws.com"
        )

    def upload(self, key: str, data: bytes, content_type: str) -> str:
        self._client.put_object(Bucket=self.bucket, Key=key, Body=data, ContentType=content_type)
        return self.url_for(key)

    def delete(self, key: str) -> None:
        self._client.delete_object(Bucket=self.bucket, Key=key)

    def url_for(self, key: str) -> str:
        return f"{self._public_base_url}/{key}"


class LocalDiskStorageBackend:
    """Development/demo fallback — writes to the local `uploads/` directory
    served by FastAPI's StaticFiles mount. NOT for production use; only
    active when S3_BUCKET_NAME is not configured (see get_storage_backend)."""

    def __init__(self, base_dir: Path, public_prefix: str = "/uploads"):
        self.base_dir = base_dir
        self.public_prefix = public_prefix

    def upload(self, key: str, data: bytes, content_type: str) -> str:
        path = self.base_dir / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return self.url_for(key)

    def delete(self, key: str) -> None:
        path = self.base_dir / key
        if path.exists():
            path.unlink()

    def url_for(self, key: str) -> str:
        return f"{self.public_prefix}/{key}"


_backend: StorageBackend | None = None


def get_storage_backend() -> StorageBackend:
    """Return the configured storage backend, constructing it on first use.

    Selection is purely env-driven: if S3_BUCKET_NAME is set, use S3/R2;
    otherwise fall back to local disk for development.
    """
    global _backend
    if _backend is not None:
        return _backend

    bucket = os.getenv("S3_BUCKET_NAME")
    if bucket:
        _backend = S3StorageBackend(
            bucket=bucket,
            endpoint_url=os.getenv("S3_ENDPOINT_URL") or None,
            access_key=os.getenv("S3_ACCESS_KEY_ID", ""),
            secret_key=os.getenv("S3_SECRET_ACCESS_KEY", ""),
            region=os.getenv("S3_REGION", "auto"),
            public_base_url=os.getenv("S3_PUBLIC_BASE_URL") or None,
        )
    else:
        # LOCAL_UPLOAD_DIR lets tests (and alternate deployments) point
        # local-disk storage somewhere other than the real ./uploads dir,
        # so test runs never write into the actual app's upload directory.
        override_dir = os.getenv("LOCAL_UPLOAD_DIR")
        base_dir = Path(override_dir) if override_dir else Path(__file__).parent.parent.parent / "uploads"
        _backend = LocalDiskStorageBackend(base_dir=base_dir)

    return _backend


def reset_storage_backend_cache() -> None:
    """Test-only helper: clears the cached backend singleton so a test
    that changes LOCAL_UPLOAD_DIR/S3_* env vars gets a fresh backend."""
    global _backend
    _backend = None


def generate_key(prefix: str, original_filename: str, allowed_extensions: set[str], default_ext: str = "jpg") -> str:
    """Generate a random, collision-resistant storage key under `prefix/`,
    preserving the file extension when it's in the allowed set."""
    ext = original_filename.rsplit(".", 1)[-1].lower() if "." in original_filename else default_ext
    if ext not in allowed_extensions:
        ext = default_ext
    return f"{prefix}/{uuid.uuid4().hex[:16]}.{ext}"
