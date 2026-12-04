# Feature List — TechCommerce v1.0.0

Status legend: **Shipped** = verified working in this release. **Config** =
works once you supply credentials/settings. **Provision** = shipped, requires
your own external account.

---

## 1. Storefront

| Feature | Status | Notes |
|---|---|---|
| Home page with featured categories and products | Shipped | `/` |
| Product listing with filters and sorting | Shipped | `/products` — category, brand, price range, sort |
| Product detail page | Shipped | `/products/[slug]` — specs, images, reviews, stock |
| Pagination | Shipped | server-side `page` / `page_size` (max 100) |
| Autocomplete | Shipped | `/api/v1/catalog/autocomplete`, rate-limited, LIKE-escaped |
| Keyword search | Shipped | escaped ILIKE, does not break on `%` / `_` input |
| **AI natural-language search** | Shipped | local parser, no external API key, no per-query cost |
| Product reviews and ratings | Shipped | star ratings stored per product |
| Out-of-stock handling | Shipped | card badge + disabled add-to-cart |
| Responsive layout and motion design | Shipped | framer-motion, respects `prefers-reduced-motion` |

### AI search detail
Extracts from a sentence: BDT budget (with `k`/lakh shorthand), use case
(gaming, editing, programming, office), category intent, brand aliases, and
specs (RAM, storage, GPU, refresh rate) with unit-aware text fallback. Returns a
parsed interpretation plus scored results, and relaxes filters rather than
returning zero results. Covered by 63 parser/database tests.

---

## 2. Smart tools

| Feature | Status | Notes |
|---|---|---|
| AI Advisor recommendations | Shipped | `/api/v1/advisor/recommend` — only real DB products |
| Product comparison | Shipped | 2–4 products, spec table, price row, winner |
| Comparison analysis API | Shipped | `/api/v1/compare/winner`, session-based comparison store |
| PC Builder | Shipped | `/pc-builder` — components, compatibility, power, bottleneck |
| Compatibility API | Shipped | `/api/v1/pc-builder/check-compatibility` |
| Trending / similar products | Shipped | `/api/v1/advisor/trending`, `/advisor/similar/{id}` |

---

## 3. Catalog engine

| Feature | Status | Notes |
|---|---|---|
| Per-category specification templates | Shipped | 15 categories |
| Typed spec values + numeric backfill | Shipped | enables numeric filtering |
| Brand and category management | Shipped | admin CRUD |
| Sourced catalog snapshot | Shipped | 90 source-linked products, 90 verified photos, hash-checked, idempotent |
| Retailer scraper (Bangladesh) | Provision | `scripts/scrape_bd.py`, needs `requirements-optional.txt`; respects rate limits |
| Product importers | Provision | `scripts/import_products.py`, `scripts/import_icecat.py` (Icecat needs an API key) |
| Image uploads | Shipped | 5 MB cap, streamed, MIME + magic-byte validated |

---

## 4. Commerce

| Feature | Status | Notes |
|---|---|---|
| Session cart | Shipped | cookie session + `X-Session-ID` fallback |
| Cart quantity update / remove | Shipped | stock-aware validation |
| Guest checkout | Shipped | no account required |
| Registered-customer checkout | Shipped | details prefill from profile |
| Coupons | Shipped | percent or flat, min order, max cap, usage limit, start/expiry |
| Delivery zones | Shipped | city/area charge + estimated days |
| Order numbers | Shipped | `TC<year><sequence>`, concurrency-safe |
| Order tracking | Shipped | order number + email |
| Order status transitions | Shipped | invalid transitions rejected |
| Inventory reservation | Shipped | reserved vs available stock |
| Restock requests | Shipped | employee creates, admin reviews |
| PDF invoices | Shipped | generate + download per order |
| Notifications | Shipped | in-app rows on order events |
| Email delivery of notifications | Provision | wire your SMTP/transactional-email provider |

---

## 5. Payments

| Feature | Status | Notes |
|---|---|---|
| Cash on delivery | Shipped | no credentials needed |
| SSLCommerz adapter | Provision | store id + password; sandbox/live switch |
| bKash adapter | Provision | app key/secret, username, password; sandbox/live switch |
| Nagad adapter | Provision | merchant id + private key; sandbox/live switch |
| Server-side verification | Shipped | callback data is never trusted |
| Sandbox-first default | Shipped | `PAYMENT_SANDBOX_MODE=true` |
| Clear failure on unconfigured gateway | Shipped | HTTP 400 with an actionable message |
| Idempotent payment records | Shipped | duplicate callbacks do not double-charge |

---

## 6. Authentication and access control

| Feature | Status | Notes |
|---|---|---|
| Registration | Shipped | email + password, bcrypt hashed |
| Login / logout | Shipped | JWT access + refresh tokens |
| Refresh tokens | Shipped | revocable, stored hashed |
| Forgot / reset password | Config | token issued; email delivery needs your provider; token never returned by the API |
| Role model | Shipped | admin / employee / customer |
| RBAC permissions catalogue | Shipped | synced on startup |
| Admin endpoint protection | Shipped | JWT signature + expiry + role, router-level |
| Audit logging | Shipped | every admin mutation |
| Employee endpoints | Shipped | order queue, stock, requests |
| Admin bootstrap recovery | Shipped | requires `BOOTSTRAP_TOKEN`, first-boot only |
| Configurable admin credentials | Shipped | `SEED_ADMIN_EMAIL` / `SEED_ADMIN_PASSWORD` |

---

## 7. Admin panel

| Feature | Status | Notes |
|---|---|---|
| Dashboard with charts | Shipped | 30-day revenue, orders by status, top products |
| Low-stock alerts | Shipped | configurable threshold in query |
| Recent orders | Shipped | dashboard widget |
| Product CRUD | Shipped | with specs and images |
| Order management | Shipped | filter, search, status transitions |
| Coupons | Shipped | full CRUD with constraints |
| Delivery zones | Shipped | full CRUD |
| Customers | Shipped | list, activate/deactivate, password reset |
| Staff / roles | Shipped | assign roles and permissions |
| Operational requests | Shipped | employee → admin review |
| Analytics API | Shipped | `GET /api/v1/admin/analytics` |

---

## 8. Platform and operations

| Feature | Status | Notes |
|---|---|---|
| FastAPI app with lifespan init | Shipped | single init path |
| SQLAlchemy 2.0 models + Alembic | Shipped | initial migration stamped automatically |
| SQLite default | Shipped | zero-config |
| PostgreSQL support | Shipped | `DATABASE_URL` + `--profile postgres` |
| SQLite ↔ Postgres converters | Shipped | both directions |
| Docker Compose stack | Shipped | API, frontend, Redis, Celery worker + beat, nginx |
| Render blueprint | Shipped | `render.yaml` |
| Celery background jobs | Shipped | invoice/notification tasks |
| Health endpoint | Shipped | degrades instead of crashing |
| Sentry integration | Config | set `SENTRY_DSN` |
| Structured access logs | Shipped | method, path, status, duration |
| Safe error responses | Shipped | no tracebacks unless `DEBUG=true` |
| Rate limiting | Shipped | auth + search, per process |
| CORS allow-list | Shipped | explicit origins + Vercel regex |
| External object storage (S3/R2) | Provision | storage abstraction shipped, credentials needed |
| Automated tests | Shipped | 229 passing, 1 skipped |
| Lint gate | Shipped | `ruff check .` clean |

---

## Deliberately **not** included

Listed so buyers do not expect them:

- Multi-tenant / SaaS isolation
- Marketplace with multiple independent sellers
- Native mobile apps
- Subscription billing / recurring payments
- Automated email marketing
- Elasticsearch / external search service (search is database-backed)
- External LLM dependency (AI search/advisor run locally, no API keys)

---

## Roadmap candidates (not built, listed for transparency)

1. SMTP adapter for password-reset and order emails
2. Redis-backed rate limiting for multi-instance deployments
3. S3/R2 CDN wiring for product images
4. Saved addresses and wishlists for accounts
5. Refund/return workflow
6. Product feed import (Google Merchant / Facebook Catalog)