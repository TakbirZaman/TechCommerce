# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.3.0] — 2026-12-05 — Deploy actually starts on Render

Every Render deploy since September has failed with `update_failed`, leaving the
live store on an older build. The cause was environmental, not logical, so tests
and local runs never surfaced it. Fixed and verified against a simulation of the
live container settings.

### Fixed
- **`SyntaxError: f-string expression part cannot include a backslash`.** Three
  LIKE-escape expressions in `core/routers/admin.py` used a backslash inside an
  f-string, which only became legal in Python 3.12. The service runs
  `PYTHON_VERSION=3.11`, so `main.py` failed to import and every deploy died.
  The escaping now uses `chr()` concatenation with identical output on all
  supported versions.
- **BOM in `scripts/seed_real_catalog.py`** (U+FEFF at byte 0) removed; it is not
  valid Python source on 3.11 and would have broken seeding.
- **`No module named 'core.models.rbac'` at startup.** The service sets
  `DATABASE_URL=sqlite:///./techcommerce.db`, and SQLite resolves a relative path
  against the *process working directory* — on Render that is not the directory
  containing `main.py`, so the app imported a different (partial) package tree
  and could not create tables. `main.py` now anchors a relative SQLite URL to the
  application root and `chdir`s there before importing the app, so one
  `DATABASE_URL` works locally, in Docker and on Render.
- **Missing `JWT_SECRET_KEY`** crashed or degraded auth on boot. When it is unset
  the app now generates a persistent secret, stores it beside the app
  (`.jwt_secret`, git-ignored) and logs a warning, so tokens survive restarts.
- **`SEED_ADMIN_EMAIL` had no validation.** An address rejected by the login
  endpoint (reserved TLD such as `.test`) produced an admin nobody could sign in
  as. Seeding now validates the address and fails with a clear message.

### Changed
- Startup seeds an empty database automatically (users, brands, categories or
  products missing) instead of requiring a manual seed step, and records the
  attempt in a `.seeded` flag file so restarts on ephemeral storage do not repeat
  it.

### Verification
- Simulated the live service settings (different working directory,
  `DATABASE_URL=sqlite:///./techcommerce.db`, no `JWT_SECRET_KEY`) on a cold
  start: created the admin, 90 sourced products, 5 coupons, then served
  `/health`, login and the admin dashboard (`90 products`).
- Whole codebase parses with `feature_version=(3,11)`: **0 syntax errors**.
- `pytest -q`: **233 passed, 1 skipped**; `ruff check .` clean.

## [1.2.0] — 2026-12-04 — Storefront is buyable out of the box

Follow-up to 1.1.0 after exercising the running store end to end.

### Changed
- A fresh seed now gives each sourced product `DEMO_STOCK_PER_PRODUCT` units
  (default 10) instead of zero, so the storefront, cart and checkout work
  immediately after installation. Set `DEMO_STOCK_PER_PRODUCT=0` for a
  browse-only catalog and fill real inventory through the admin panel.
- Demo coupons are seeded again on the sourced path. Coupons are store
  configuration, not fabricated activity, and the documented checkout flow
  (`TECH10`) depends on them.
- Low-stock threshold reduced from 10 to 5. With 10 units per product the
  dashboard previously reported all 90 products as "needs restock", which is
  alarming and not actionable.

### Verification
- End-to-end against the running app: 90 products listed, product photo served
  as `image/webp`, add to cart, checkout with `TECH10` (BDT 165,000 → 148,560),
  invoice PDF generated, order tracked, admin login + dashboard (90 products,
  order and customer counts, analytics), product detail shows "In Stock
  (9 available)" after the order.
- `pytest -q`: 233 passed, 1 skipped; `ruff check .` clean.
- New tests: demo stock enabled by default, and `DEMO_STOCK_PER_PRODUCT=0`
  producing a browse-only catalog.

## [1.1.0] — 2026-12-03 — Sourced catalog

Replaces the generated demo catalog with **90 source-linked products** that have
real, verified product photographs, and fixes the reasons the live deployment
was serving an empty store.

### Added
- `data/catalog.json` — 90 products across all 15 categories, each with a
  Startech listing URL, BDT price, specs, `observed_at` timestamp and a bundled
  photograph whose SHA-256 is recorded in the snapshot.
- `uploads/products/catalog/` — 90 verified WebP product photos.
- `scripts/seed_real_catalog.py` — installs the snapshot, validates every record
  and photo hash **before** touching the database, retires seeded placeholders,
  and preserves operator prices, stock, status and replaced galleries.
- `scripts/refresh_catalog.py` — regenerates the snapshot from source.
- `tests/test_catalog_snapshot.py` — photo integrity, provenance and
  non-destructive re-seed coverage.

### Changed
- A default `python -m scripts.seed` now installs **only** the sourced catalog.
  Generated placeholder products, reviews and sample orders are opt-in via
  `SEED_GENERATED_PRODUCTS=1`. This means a default install contains no invented
  products, prices, stock, reviews or orders.
- Products are seeded with `stock_quantity=0` (a retailer listing does not
  establish warehouse stock) — set real inventory before taking orders.

### Fixed
- **`main` could not start.** Nine modules the committed code imports were never
  committed: `core.middleware.rate_limit`, `core.models.rbac`,
  `core.models.operations`, `core.models.notification`, `core.services.permissions`,
  `core.services.inventory_service`, `core.services.notification_service`,
  `core.services.bottleneck_service`, `core.services.comparison_scoring`. The
  deployed API (`techcommerce-api.onrender.com`) was an older build whose startup
  seed died on the missing modules, leaving the catalog empty. This release
  carries all 30 imported `core` modules (verified: 0 missing).
- `seed_real_catalog.py` read snapshot JSON with the platform default encoding,
  raising `UnicodeDecodeError` on Windows. Now `encoding="utf-8"`.
- `seed_real_catalog.py` imported `scripts.scrape_bd`, which requires `httpx` and
  `beautifulsoup4`; a normal install therefore failed to seed at all with
  "beautifulsoup4 is required". `slugify`/`deterministic_sku` are now local with
  identical output (asserted by the snapshot test).
- WebP and SVG files were served as `text/plain` on Windows (no system MIME
  mapping), so browsers refused to render product photos. `image/webp`,
  `image/svg+xml` and `image/avif` are now registered at startup.

### Verification
- `pytest -q`: **231 passed, 1 skipped**; `ruff check .` clean.
- Clean install (empty DB, only `requirements.txt`): seed installs 90 products
  with 90 photos, 0 reviews, 0 orders.
- Live: products list returns 90, `/uploads/...webp` serves `image/webp`,
  AI search returns results.

## [1.0.0] — 2026-12-03 — Commercial release

First packaged, commercially distributable release. Verified with a clean
Python 3.12 install from `requirements.txt`: seed from an empty database,
serve the API, and complete a guest checkout with a coupon, an invoice and
order tracking.

### Fixed
- **Checkout crashed with HTTP 500 whenever a coupon was applied.** SQLite
  returns naive `datetime` values while validation compared them against
  `datetime.now(UTC)`, raising `TypeError: can't compare offset-naive and
  offset-aware datetimes`. Stored timestamps are now normalized to UTC before
  comparison (`_as_utc` in `core/routers/commerce.py`). Coupon expiry, start
  window, usage limit, minimum order and discount caps are covered by
  `tests/test_coupons.py` (8 tests).
- **500 responses leaked internals.** Every unhandled exception returned the
  exception text and a traceback to the caller (file paths, SQL, library
  versions). Responses are now `{"detail": "Internal server error"}`; details
  appear only when `DEBUG=true` and full tracebacks always go to the server
  log (`core/services/error_reporting.py`).
- **`POST /api/v1/auth/bootstrap-admin` was an unauthenticated backdoor** that
  created/promoted `admin@gmail.com` with the public password `admin123`. It
  now requires `BOOTSTRAP_TOKEN`, is disabled (404) when unset, only acts while
  no admin exists, and uses `SEED_ADMIN_*` credentials.
- Lint gate: 98 ruff violations (CI red) resolved; `ruff check .` is clean.
- README corrections: seeded coupons (`TECH10`, `WELCOME500`, `GAMING15`,
  `FREESHIP`, `FESTIVE20`), seed module path (`python -m scripts.seed`), and
  catalog size stated per seed configuration.

### Changed
- `requirements.txt` trimmed to what the app, Docker image and Celery worker
  actually need; ML/scraper/S3 extras moved to `requirements-optional.txt`.
  `celery`, `redis` and `reportlab` stay in the runtime set because
  `docker-compose.yml` and the advertised PDF invoices require them.
- Demo admin credentials are configurable via `SEED_ADMIN_EMAIL` /
  `SEED_ADMIN_PASSWORD`, with a startup warning while the demo password is in
  use. Admin bootstrap promotion honours `ADMIN_BOOTSTRAP_EMAIL`.
- `main.py`: removed the deprecated `on_event("startup")` handler and the
  per-request "does the products table exist" probe. Both duplicated the
  lifespan init and added a schema check to every request.
- `render.yaml`: documents `SEED_ADMIN_*` and sets `DEBUG=false`.
- `tests/test_train_ranker.py` skips cleanly when the optional ML packages are
  not installed.

### Added
- `LICENSE` (MIT), matching the licence already declared in the README.
- `requirements-optional.txt`.
- `tests/test_release_hardening.py` (9 tests) — error-body safety, configurable
  admin bootstrap, seed-from-environment.
- `tests/test_coupons.py` (8 tests).

### Verification
- `pytest -q`: **229 passed, 1 skipped** in a clean Python 3.12 venv built from
  `requirements.txt`.
- `ruff check .`: clean.
- `npm run build` (frontend): 22 routes.
- Clean install: seed → 1,089 products, 3,021 reviews, 5 coupons, 48 sample
  orders; API smoke test green (health, catalog, AI search, advisor, auth,
  admin RBAC, cart → checkout → coupon → invoice → tracking).

## [Unreleased]

### Added
- Real-world catalog at scale: `scripts/seed_catalog.py` data-driven generator (15 categories, spec templates for all 15, ~1,100 real-model products with BDT prices/specs/stock, 2,944 reviews, 5 coupons, 52 valid sample orders, deterministic + idempotent) wired into `scripts/seed.py`.
- `scripts/scrape_bd.py`: polite scraper for Bangladeshi retailers — Startech (HTML), Ryans (HTML), MC Solution (WooCommerce Store API); per-host rate limiting, disk cache, 429/503 backoff, price sanity bounds; 3,109 real products imported (sumashtech skipped: Nuxt SPA + robots.txt; computermania skipped: Cloudflare 403).
- `scripts/backfill_numeric_specs.py`: unit-aware `numeric_value` backfill from spec text (1,633 rows).
- AI search: `core/services/ai_search.py` local natural-language parser (BDT budget shorthand, use-cases, category intent, brand aliases, spec keywords with unit-family text fallback) + `GET /api/v1/catalog/ai-search` (scored results + parsed interpretation + graceful filter relaxation).
- Admin analytics API `GET /api/v1/admin/analytics` (30-day zero-filled revenue series, orders by status, top products, low stock, recent orders) + audit logging on all 22 admin mutation sites.
- Frontend: rebuilt admin dashboard (recharts area/donut charts, animated stat tiles, low-stock + recent-orders tables); AI-first `/search` with interpretation chips, % match badges, stale-response guard, silent fallback to normal search.
- Motion system: framer-motion v13, reusable primitives (`components/motion/`), animated hero, staggered grid reveals, scroll-triggered sections, glass navbar, cart transitions; `prefers-reduced-motion` respected throughout.
- Tests: `tests/test_admin_security.py` (16), `tests/test_ai_search.py` (55), `tests/test_ai_search_db.py` (8) — suite now 153 passing.

### Changed
- Admin API: real JWT signature+expiry+role verification (`get_current_admin_user`) enforced router-level on every `/api/v1/admin` endpoint (was a no-op Bearer-prefix stub); 401/403 semantics.
- Product images for generated catalog: 15 category SVG placeholders; scraped products reference source image URLs.
- Brand data hygiene: scraper name-prefix brands remapped (iPhone→Apple, ROG→ASUS, Legion→Lenovo, …), case-duplicate brands merged, deterministic stock spread for scraped items.
- `render.yaml`: `JWT_SECRET_KEY` now generated at deploy; local dev logs a warning when the default secret is used.

### Fixed
- Dev environment: Next.js rewrites proxy failed intermittently (`path-to-regexp` treats the `:8000` port in the rewrite destination as a route param → 500s under browser-level parallelism). Browser now calls the API directly (`NEXT_PUBLIC_API_URL` in committed `frontend/.env.development`); images resolve via new `assetUrl()` helper across all pages.
- Admin panel: `/admin/login` was wrapped by the admin layout's auth guard → infinite `/admin/login` redirect loop (login form could never render). Guard now exempts the login page and renders it without admin chrome.
- Products listing: passes proper filter object to the API (`page`/`page_size` included — a string was being char-indexed by `Object.entries`) and gained working Previous/Next pagination (was: only first 24 products, no way forward).
- `scripts/scrape_bd.py` `unique_slug` infinite loop (fallback checked the wrong variable).
- `POST /api/v1/admin/users` no longer returns `password_hash`/`reset_token` (safe field whitelist).
- 2 orphaned `order_items` FK violations repaired; all 4,217 slugs/SKUs unique; `PRAGMA foreign_key_check` clean.
- AI-search spec-key coverage (`ram`, `ssd`, `gpu_graphics`, `refresh_rate_hz`, …) so scraped products are reachable by spec queries; garbage queries return 0 results (frontend falls back) instead of showing unrelated products.
- Search score badge normalization (per-result-set %), stale-response race, UTC day-shift in analytics chart labels, `router.push` instead of full-page reload.
