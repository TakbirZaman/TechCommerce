"""
TechCommerce - Main FastAPI Application

Architecture:
- Layer 1: Core Platform (Auth, RBAC)
- Layer 2: Product Catalog (Specification Engine)
- Layer 3: Commerce (Cart, Orders, Payments)
- Layer 4: Smart Features (Comparison, PC Builder, AI Advisor)
"""
import os
from pathlib import Path

# ---------------------------------------------------------------------------
# Deployment bootstrap - must run before any project import.
#
# A relative SQLite URL (sqlite:///./techcommerce.db) is resolved against the
# process working directory, which on a hosted container is not the directory
# holding main.py. Anchor it to the app root so one DATABASE_URL works locally,
# in Docker and on Render. core.database builds its engine at import time, so
# this has to happen first.
# ---------------------------------------------------------------------------
_APP_ROOT = Path(__file__).resolve().parent
_seed_db_flag = Path(os.environ.get("SEED_DB_FLAG", _APP_ROOT / ".seeded"))
if os.environ.get("DATABASE_URL", "").strip() in {"", "sqlite:///./techcommerce.db"}:
    os.environ["DATABASE_URL"] = f"sqlite:///{(_APP_ROOT / 'techcommerce.db').as_posix()}"
try:
    os.chdir(_APP_ROOT)
except OSError:
    pass

import logging  # noqa: E402
import mimetypes as _mimetypes  # noqa: E402
import time  # noqa: E402
from contextlib import asynccontextmanager  # noqa: E402

from fastapi import (  # noqa: E402
    FastAPI,
    Request,
)
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from core.database import init_db  # noqa: E402
from core.routers import admin, advisor, auth, catalog, commerce, comparison, pc_builder  # noqa: E402

# Optional routers (employee/payments etc. added later) — don't crash if import fails
try:
    from core.routers import employee as _employee_router  # type: ignore
except Exception:
    _employee_router = None
try:
    from core.routers import payments as _payments_router  # type: ignore
except Exception:
    _payments_router = None
try:
    from core.routers import invoices as _invoices_router  # type: ignore
except Exception:
    _invoices_router = None
try:
    from core.routers import notifications as _notifications_router  # type: ignore
except Exception:
    _notifications_router = None

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
_logger = logging.getLogger("techcommerce.access")

@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        init_db()
    except Exception as e:
        _logger.warning("init_db failed: %s", e)
    try:
        import os as _os

        if not _os.environ.get("JWT_SECRET_KEY", "").strip():
            # Never run a deployment that signs tokens with a blank/default secret.
            # A persistent secret is generated once and stored beside the app.
            import secrets as _secrets

            _secret_file = _APP_ROOT / ".jwt_secret"
            if _secret_file.exists():
                _os.environ["JWT_SECRET_KEY"] = _secret_file.read_text().strip()
            else:
                _generated = _secrets.token_hex(32)
                _secret_file.write_text(_generated)
                _os.environ["JWT_SECRET_KEY"] = _generated
            _logger.warning(
                "JWT_SECRET_KEY was not set - generated one and stored it at %s. "
                "Set JWT_SECRET_KEY in the environment for production.",
                _secret_file,
            )

        from core.database import SessionLocal
        from core.services.permissions import sync_rbac_catalog
        db_rbac = SessionLocal()
        try:
            sync_rbac_catalog(db_rbac)
        finally:
            db_rbac.close()
    except Exception:
        pass
    try:
        from core.database import SessionLocal as _SessionLocal
        from core.models.catalog import Brand, Category
        from core.models.user import User
        db = _SessionLocal()
        try:
            user_count = db.query(User).count()
            brand_count = db.query(Brand).count()
            cat_count = db.query(Category).count()
            product_count = 0
            try:
                from core.models.specification import Product as _Product

                product_count = db.query(_Product).count()
            except Exception:
                pass
            # Seed only an empty database. A flag file records that a seed has been
            # attempted so a restart on ephemeral storage does not re-seed, and so a
            # missing admin (e.g. SEED_ADMIN_* unset) cannot trigger repeated work.
            needs_seed = (user_count == 0 or brand_count == 0 or cat_count == 0 or product_count == 0)
            if needs_seed and not _seed_db_flag.exists():
                _logger.info(
                    "Database empty (users=%s brands=%s cats=%s products=%s) - seeding",
                    user_count, brand_count, cat_count, product_count,
                )
                from scripts.seed import seed
                seed()
                try:
                    _seed_db_flag.write_text("seeded\n")
                except Exception:
                    pass
        finally:
            db.close()
    except Exception as e:
        _logger.warning("auto-seed failed: %s", e)
    yield

app = FastAPI(
    title="TechCommerce",
    description="E-commerce platform with AI-powered product recommendations",
    version="1.0.0",
    lifespan=lifespan,
)

FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:3000")

_CORS_ORIGINS = list({
    FRONTEND_URL,
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "https://techcommerce-frontend.techcommerce-frontend.workers.dev",
})
_extra = os.getenv("CORS_EXTRA_ORIGINS", "")
if _extra:
    for o in _extra.split(","):
        o = o.strip()
        if o:
            _CORS_ORIGINS.append(o)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_CORS_ORIGINS,
    allow_origin_regex=r"https://.*\.(vercel\.app|workers\.dev)",
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Session-ID", "X-Request-ID"],
    expose_headers=["X-Request-ID"],
)

@app.middleware("http")
async def add_logging(request: Request, call_next):
    start = time.time()
    try:
        response = await call_next(request)
    except Exception as exc:
        _logger.exception("unhandled %s %s", request.method, request.url.path)
        # Never leak tracebacks/internal paths to clients in production: return the
        # exception text only when debug is explicitly enabled.
        from core.services.error_reporting import safe_500_body
        return JSONResponse(status_code=500, content=safe_500_body(exc))
    dur = (time.time() - start) * 1000
    _logger.info("%s %s %s %.1fms", request.method, request.url.path, response.status_code, dur)
    return response

# Include routers
app.include_router(auth.router)
app.include_router(catalog.router)
app.include_router(commerce.router)
app.include_router(comparison.router)
app.include_router(pc_builder.router)
app.include_router(advisor.router)
app.include_router(admin.router)
if _employee_router is not None:
    app.include_router(_employee_router.router)
if _payments_router is not None:
    app.include_router(_payments_router.router)
if _invoices_router is not None:
    app.include_router(_invoices_router.router)
if _notifications_router is not None:
    app.include_router(_notifications_router.router)

# Serve uploaded files.
# Register the image types explicitly: Windows installations have no .webp
# mapping in the system MIME database, so StaticFiles would serve WebP product
# photos as text/plain and browsers would refuse to render them.
_mimetypes.add_type("image/webp", ".webp")
_mimetypes.add_type("image/svg+xml", ".svg")
_mimetypes.add_type("image/avif", ".avif")

uploads_dir = Path(__file__).parent / "uploads"
uploads_dir.mkdir(exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(uploads_dir)), name="uploads")





@app.get("/")
def root():
    eps = {
        "auth": "/api/v1/auth",
        "catalog": "/api/v1/catalog",
        "commerce": "/api/v1/commerce",
        "compare": "/api/v1/compare",
        "pc-builder": "/api/v1/pc-builder",
        "advisor": "/api/v1/advisor",
        "admin": "/api/v1/admin",
    }
    if _employee_router is not None:
        eps["employee"] = "/api/v1/employee"
    if _payments_router is not None:
        eps["payments"] = "/api/v1/payments"
    if _invoices_router is not None:
        eps["invoices"] = "/api/v1/invoices"
    if _notifications_router is not None:
        eps["notifications"] = "/api/v1/notifications"
    return {
        "name": "TechCommerce",
        "version": "1.0.0",
        "docs": "/docs",
        "endpoints": eps,
    }


@app.get("/health")
def health():
    try:
        from sqlalchemy import text as _text

        from core.database import engine as _engine
        with _engine.connect() as _conn:
            _conn.execute(_text("SELECT 1"))
        return {"status": "ok", "database": "up"}
    except Exception as e:
        _logger.warning("health DB check failed: %s", e)
        return JSONResponse(status_code=200, content={"status": "degraded", "database": "down", "detail": str(e)[:200]})
