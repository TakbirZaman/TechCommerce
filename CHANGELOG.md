# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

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
