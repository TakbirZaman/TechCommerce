# TechCommerce

A full-stack e-commerce platform built with **FastAPI + Next.js** featuring AI-powered product recommendations, PC Builder with compatibility checking, and a product comparison engine.

---

## Features

### Storefront
- **Product Catalog** — 90 source-linked products across 15 categories with verified product photos, specs and BDT prices (the scraper and importers can extend it)
- **Search & Autocomplete** — Instant search with escaped ILIKE, rate-limited, magic-byte validated uploads
- **AI Search** — Natural-language parser (`/api/v1/catalog/ai-search`) with graceful filter relaxation
- **Product Reviews** — Star ratings and verified reviews
- **Guest Checkout** — Buy without creating an account

### Smart Tools
- **AI Advisor** — Plain-English recommendations (`/api/v1/advisor/recommend`) with only real DB products
- **Comparison Engine** — Side-by-side specs, price, winner scoring
- **PC Builder** — Component compatibility, power estimation, bottleneck detection

### Admin Panel (`/admin`)
- **Dashboard + Analytics** — Revenue by day, orders by status, top products, low-stock
- **Products** — CRUD with streamed, magic-byte image upload, audit logging, escaped search
- **Orders** — Filterable, status transitions validated, pagination
- **Coupons / Customers / Delivery Zones / RBAC / Operational Requests**

### Commerce
- **Session-based Cart** — Cookie `session_id` with `httponly` + `secure` in prod, `X-Session-ID` header fallback
- **Coupon System** — Percentage/flat with expiry and usage limits
- **Payments** — bKash / Nagad / SSLCommerz adapters with server-side verification (never trust callback)
- **Invoices & Notifications** — PDF + async notifications on order events

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.12, FastAPI (lifespan), SQLAlchemy 2.0, Pydantic v2 (ConfigDict), Alembic |
| Database | SQLite (default, ships with `techcommerce.db`) — Postgres opt-in via `--profile postgres` |
| Frontend | Next.js 15, React 19, TypeScript, Tailwind, standalone output |
| Auth | JWT via `python-jose` (HS256, fail-fast if `JWT_SECRET_KEY` missing) + bcrypt (mandatory) |
| Jobs | Celery + Redis |
| Infra | Docker Compose (redis, backend, celery, frontend, nginx; postgres behind `postgres` profile), Cloudflare/OpenNext |
| Observability | Sentry (optional via `SENTRY_DSN`), structured audit logs |

---

## Prerequisites

- Python 3.12+, Node.js 20+, Docker (optional), Git

---

## Quick Start

### 1. Clone
```bash
git clone https://github.com/TakbirZaman/TechCommerce.git
cd TechCommerce
```

### 2. Configure env
```bash
cp .env.example .env
# Edit .env — set JWT_SECRET_KEY (openssl rand -hex 32)
# For SQLite (default) nothing else is needed — the app creates ./techcommerce.db automatically.
# For Postgres: set DATABASE_URL=postgresql+psycopg://... and run with --profile postgres

# Optional: set your own first admin instead of the demo account
# SEED_ADMIN_EMAIL=owner@yourstore.com
# SEED_ADMIN_PASSWORD=<a strong password>
```

### 3a. Docker (SQLite default, recommended)
```bash
docker compose up --build
# Frontend http://localhost:3000, Backend http://localhost:8000/docs
# Data persisted in Docker volume `sqlite_data` at /app/data/techcommerce.db

# With Postgres instead:
# docker compose --profile postgres up --build
# (set DATABASE_URL in .env to the postgres URL)
```

### 3b. Local dev (without Docker — SQLite, no Postgres needed)
```bash
pip install -r requirements.txt
python -m scripts.seed        # creates ./techcommerce.db with the 90-product sourced catalog
python -m uvicorn main:app --host 0.0.0.0 --port 8000
# New terminal:
cd frontend && npm install && npm run dev
```

> `requirements.txt` covers everything the web app, Docker image and Celery
> worker need. The ML modules (`ml/`) and the catalog scraper need extra
> packages: `pip install -r requirements-optional.txt`.

### 3c. Migrating an existing Postgres dump to SQLite
```bash
# If you have a Postgres dump (techcommerce_postgres.sql):
python scripts/convert_postgres_to_sqlite.py --from-dump techcommerce_postgres.sql --to-db techcommerce.db --force
# Or from a live Postgres:
# DATABASE_URL=postgresql+psycopg://... python scripts/convert_postgres_to_sqlite.py --from-live --force

# Reverse (SQLite -> Postgres, for prod migration):
python scripts/convert_sqlite_to_postgres.py   # techcommerce.db -> techcommerce_postgres.sql
```

| Page | URL |
|------|-----|
| Storefront | http://localhost:3000 |
| Admin | http://localhost:3000/admin |
| Swagger | http://localhost:8000/docs |
| Health | http://localhost:8000/health |

---

## Login Credentials (seeded)

| Account | Email | Password |
|---------|-------|----------|
| Admin | `admin@gmail.com` | `admin123` |

These are the **demo defaults** used only when `SEED_ADMIN_EMAIL` /
`SEED_ADMIN_PASSWORD` are not set. Change them in `.env` before any production
deploy — the seed prints a warning while the demo password is in use. Guest
checkout works without login.

Admin recovery on a hosted instance: set `BOOTSTRAP_TOKEN` plus
`SEED_ADMIN_EMAIL`/`SEED_ADMIN_PASSWORD`, then call
`POST /api/v1/auth/bootstrap-admin` with an `X-Bootstrap-Token` header. It only
works while the database has no admin, and is disabled (404) when
`BOOTSTRAP_TOKEN` is unset.

---

## Project Structure

```
TechCommerce/
├── main.py                  # FastAPI app (lifespan) + CORS (allow_origin_regex for *.vercel.app) + Sentry
├── core/
│   ├── database.py          # Engine (pool_pre_ping) + SessionLocal + Base
│   ├── celery_app.py        # Celery beat/worker
│   ├── middleware/rate_limit.py
│   ├── models/              # catalog, specification, commerce, user, rbac, operations, advisor, comparison, pc_builder, notification
│   ├── routers/             # auth, catalog, commerce, comparison, pc_builder, advisor, admin, employee, payments, invoices, notifications
│   ├── services/            # token_service (jose), auth_service (bcrypt), payments, inventory, etc.
│   └── tasks/               # celery tasks
├── alembic/                 # Migrations (single initial 64079eff7df2)
├── frontend/                # Next.js 15 (output: standalone) + open-next Cloudflare
│   └── src/lib/api.ts       # Auth + cart + catalog + admin + payments client
├── nginx/nginx.conf
├── docker-compose.yml + Dockerfile
├── requirements.txt        # runtime (app + docker + celery)
├── requirements-optional.txt  # ML modules, S3 storage, scraper
└── scripts/seed.py         # python -m scripts.seed
```

---

## API Endpoints (selected)

**Public:** `GET /api/v1/catalog/products`, `GET /products/{slug}`, `GET /search`, `GET /autocomplete`, `GET /ai-search`, `POST /commerce/cart/items`, `POST /commerce/checkout`, `POST /advisor/recommend`, `GET /health`

**Auth:** `POST /auth/register`, `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`, `POST /auth/forgot-password` (no token leak), `POST /auth/reset-password`

**Admin (JWT + role):** `GET /admin/analytics`, CRUD `brands/categories/products/coupons/delivery-zones`, `POST /admin/upload-image` (streamed 5MB, magic-byte), `GET /admin/orders`, `PUT /orders/{id}/status`

**Commerce extras:** `GET /invoices/{order_number}`, `POST /invoices/{order_number}/generate` (PDF), `POST /payments/initiate/{order_number}`, `POST /payments/callback/{gateway}`, `GET /notifications`

Full interactive reference: `http://localhost:8000/docs`

---

## Coupons (seeded)

Seeded demo coupons (`scripts/seed_catalog.py` → `COUPONS`):

| Code | Discount | Min Order | Cap |
|------|----------|-----------|-----|
| `TECH10` | 10% | ৳0 | — |
| `WELCOME500` | ৳500 off | ৳5,000 | — |
| `GAMING15` | 15% | ৳2,000 | ৳3,000 |
| `FREESHIP` | ৳120 off | ৳1,500 | — |
| `FESTIVE20` | 20% | ৳10,000 | ৳5,000 |

Coupon validation checks the active flag, start/end window, usage limit, minimum
order and maximum discount. Expired/not-yet-active/inactive codes are rejected
with HTTP 400 — they never reach order creation.

---

## Security Notes

- `JWT_SECRET_KEY` required in production (`docker-compose.yml: JWT_SECRET_KEY:?`); `python-jose` verifies signature + exp, no hard-coded fallback.
- `bcrypt` mandatory — SHA256 fallback removed.
- `forgot-password` always returns same message, never leaks reset token.
- Admin credentials are configurable (`SEED_ADMIN_EMAIL` / `SEED_ADMIN_PASSWORD`); the seeded demo password is flagged at seed time.
- `POST /api/v1/auth/bootstrap-admin` requires `BOOTSTRAP_TOKEN`, works only while no admin exists, and returns 404 when the token is unset.
- 500 responses return `{"detail": "Internal server error"}`; exception text/tracebacks are only included when `DEBUG=true`. Full tracebacks always go to the server log.
- Uploads: streamed, 5MB cap, MIME + magic-byte validated, canonical extension from detected MIME.
- CORS: explicit origins + `allow_origin_regex=https://.*\.vercel\.app`, no wildcard literal.
- Cookies: `httponly` + `samesite=lax` + `secure` in prod.
- LIKE filters escape `%`/`_`/`\` (prevents wildcard DoS).
- Payments default to sandbox (`PAYMENT_SANDBOX_MODE=true`); a gateway with no credentials configured returns a clear 400 instead of failing mid-transaction.

---

## Troubleshooting

```bash
# Port in use (Windows)
netstat -ano | findstr :8000
taskkill /PID <PID> /F

# Reset SQLite DB (SQLite is the default — no Postgres needed)
del techcommerce.db
python -m scripts.seed
# Or via Docker (SQLite volume):
docker compose down -v && docker compose up --build
# Postgres volume (if using postgres profile):
docker compose --profile postgres down -v
```

---

## License

MIT
