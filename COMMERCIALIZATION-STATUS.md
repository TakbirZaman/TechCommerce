# Commercialization Status — TechCommerce

**Owner:** Takbir Zaman Bhuiyan
**Last updated:** 2026-12-05

---

## 0a. LIVE AND WORKING (2026-12-05)

The production store is deployed and verified end to end:

| Check | Result |
|---|---|
| Render deploy `32d4e05` | **live** (every deploy since September had failed) |
| `https://techcommerce-api.onrender.com` | 89 API paths (was 63) |
| Products on the live API | **90** |
| Live storefront `/products` | **24 products rendered, 24/24 photos loaded** |
| Admin login `/admin/login` | works with `admin@techcommercebd.com` |
| Live admin dashboard | 90 products, 1 order, 1 customer, `LOW STOCK 0`, analytics |
| Live checkout with `TECH10` | order `TC2026000001`, ৳165,000 → ৳148,560 |
| Live invoice | `200 application/pdf`, 2136 bytes |
| Live product photos | `image/webp` |

**Why it was broken for months:** every Render deploy returned `update_failed`.
The deploy logs showed `SyntaxError: f-string expression part cannot include a
backslash` — three LIKE-escape expressions in `core/routers/admin.py` used a
backslash inside an f-string, legal only from Python 3.12, while the service ran
`PYTHON_VERSION=3.11`. `main.py` could not even import, so no deploy ever
reached the seed step.

Four further production-only faults were fixed and verified by simulating the
live container settings on a cold start:

| # | Fault | Fix |
|---|---|---|
| 1 | Python 3.11 f-string backslash `SyntaxError` | `chr()` concatenation, identical output |
| 2 | BOM (U+FEFF) at byte 0 of `scripts/seed_real_catalog.py` — invalid source on 3.11 | BOM stripped |
| 3 | `No module named 'core.models.rbac'`: `DATABASE_URL=sqlite:///./techcommerce.db` resolves against the *process cwd*, which on Render is not the app directory | `main.py` anchors a relative SQLite URL to the app root and `chdir`s there before importing |
| 4 | No `JWT_SECRET_KEY` in the environment | generated once, persisted to `.jwt_secret` (git-ignored), warns |
| 5 | `SEED_ADMIN_EMAIL` unvalidated → an admin nobody could log in as (reserved TLD like `.test`) | validated at seed time with a clear error |

Startup now also seeds an empty database automatically and records the attempt in
`.seeded`, so a restart on ephemeral storage does not repeat it.

**Live environment now configured:** `PYTHON_VERSION=3.12.7`,
`DATABASE_URL`, `FRONTEND_URL`, `JWT_SECRET_KEY`, `SEED_ADMIN_EMAIL`,
`SEED_ADMIN_PASSWORD`, `DEBUG=false`.

---

## 0b. Live deployment diagnosis (2026-12-03 → fixed 2026-12-05)

Reported symptom: `https://techcommerce-frontend-kappa.vercel.app/` — no products.

**Verified findings (live, not inferred):**

| Check | Result |
|---|---|
| Frontend | HTTP 200, renders; calls `https://techcommerce-api.onrender.com` |
| `/products` page | **"0 products found"** |
| Backend `/health` | `{"status":"ok","database":"up"}` — DB reachable but **empty** |
| `/api/v1/catalog/products`, `/brands`, `/categories` | 0 / 0 / 0 |
| `POST /auth/login` `admin@gmail.com`/`admin123` | 401 — admin never created (seed died before it) |
| `POST /auth/bootstrap-admin` | 404 — hardened build present |
| `POST /auth/seed` | 404 — route absent |
| Deployed OpenAPI | **63 paths** (release has 108) — old build: no `/seed`, `/payments`, `/invoices`, `/notifications`, `/employee` |

**Root cause.** GitHub `main` (`1b7a491`) was missing **9 modules its own code
imports**, so the app could not start and startup seeding always died:

```
core.middleware.rate_limit, core.models.rbac, core.models.operations,
core.models.notification, core.services.permissions,
core.services.inventory_service, core.services.notification_service,
core.services.bottleneck_service, core.services.comparison_scoring
```

There were also **two diverged lines of work on the remote**: `main` (2026-10-08)
and `feature/sourced-product-catalog` (2026-10-20, newer — sourcing the real
catalog). The release branch was never pushed, so production still ran an older,
broken build. Verified after merge: **0** missing modules.

**Resolution.** `main` now contains the verified release branch, the newer
sourced catalog, and fixes for every blocker found.

---

## 1. State at session start (inherited, verified — not redone)

| Item | Status | How verified |
|---|---|---|
| Prior work plan `techcommerce-upgrade` | COMPLETE | `docs/plans/techcommerce-upgrade.md` (status: done) |
| Account registration + admin login tested previously | COMPLETE | Existing reports; re-confirmed by tests, not re-run manually |
| Backend test suite | 218 passed | `pytest -q` run at session start |
| Frontend production build | Green, 22 routes | `npm run build` |
| Git working tree (branch behind local work) | ~220 uncommitted files on `main` | `git status` |

No completed work was repeated except where a release gate required fresh
evidence (test run, build, clean install).

---

## 2. Release-blocking defects found and fixed this session

| # | Severity | Defect | Fix | Test |
|---|---|---|---|---|
| 1 | **CRITICAL** | Checkout returned HTTP 500 for *any* coupon. SQLite returns naive datetimes; validation compared with aware UTC → `TypeError`. Found by live clean-install checkout, confirmed in server traceback. | `_as_utc()` normalization in `core/routers/commerce.py`; added start-window check; percent/amount handled as `Decimal` | `tests/test_coupons.py` (8) |
| 2 | **HIGH (security)** | Every unhandled exception returned exception text + full traceback to the caller (paths, SQL, versions). | `core/services/error_reporting.py`; details only when `DEBUG=true`, tracebacks always server-side | `tests/test_release_hardening.py` (3) |
| 3 | **HIGH (security)** | `POST /auth/bootstrap-admin` was unauthenticated and created `admin@gmail.com` / `admin123`. Anyone could take over a fresh deployment. | Requires `BOOTSTRAP_TOKEN`; 404 when unset; only while no admin exists; uses `SEED_ADMIN_*` | hardening tests + live 404 check |
| 4 | **HIGH (ops)** | CI red: 98 ruff violations → release gate unusable. | 84 auto-fixed, 13 hand-fixed, 1 unused-reportlab-import removed | `ruff check .` clean |
| 5 | **MEDIUM (usability)** | `requirements.txt` was a 40-line monolith; a buyer installing it pulled numpy/pandas/xgboost/scikit (~300 MB) that the web app never imports. | Split into runtime (`requirements.txt`) + `requirements-optional.txt` | clean venv install, full suite green |
| 6 | **MEDIUM** | Admin credentials hard-coded (`admin@gmail.com`/`admin123`) in seed + README + render.yaml. | `SEED_ADMIN_EMAIL`/`SEED_ADMIN_PASSWORD` + warning on demo default | hardening tests |
| 7 | **MEDIUM (docs)** | README documented coupon codes that do not exist (`WELCOME10`, `FLAT500`, `TECH20`) and the wrong seed command → every buyer's first checkout attempt fails. | Corrected to the 5 real seeded coupons; `python -m scripts.seed` | live checkout with `TECH10` |
| 8 | **LOW** | Deprecated `@app.on_event("startup")`, duplicated the lifespan init, plus a per-request "products table exists" check on *every* request. | Removed; lifespan is the single init path | full suite + live smoke |
| 9 | **LOW** | README claimed MIT licence but no `LICENSE` file existed (blocks marketplace review on several platforms). | Added `LICENSE` (MIT, © 2026 Takbir Zaman Bhuiyan) | — |
| 10 | **CRITICAL (live)** | Production storefront shows **0 products**. GitHub `main` is missing 9 imported `core` modules → app cannot start → startup seed always dies → empty DB. | Release branch carries all 30 imported modules (0 missing); catalog seeded from a checked-in snapshot | 231 tests, clean-install seed, live API check |
| 11 | **HIGH (live)** | `seed_real_catalog.py` read JSON with the platform default encoding → `UnicodeDecodeError` on Windows; and imported the scraper (`httpx`+`bs4`), so seeding failed with "beautifulsoup4 is required" on a normal install. | Explicit `encoding="utf-8"`; local `slugify`/`deterministic_sku` (identical output, asserted) | `test_catalog_snapshot.py` |
| 12 | **MEDIUM (live)** | WebP/SVG served as `text/plain` on Windows → browsers refuse to render product photos. | Registered `image/webp`, `image/svg+xml`, `image/avif` at startup | live MIME check |

### Verified and dismissed (not defects)
- **56 active products with zero stock returning 400 "Insufficient stock".** Correct behaviour: the storefront card shows *Out of Stock* and the product page disables *Add to Cart*. Business data (samples deplete stock), not a code bug.

---

## 3. Quality gates (current evidence)

| Gate | Result |
|---|---|
| Backend tests, clean Python 3.12 venv from `requirements.txt` | **231 passed, 1 skipped** |
| Backend tests, extracted from the release ZIP | **229 passed, 1 skipped** (v1.0.0 archive) |
| Lint (`ruff check .`) | **clean** |
| Frontend production build | **green, 22 routes** |
| Clean install: seed from empty DB | **90 sourced products, 90 photos, 10 demo units each, 5 coupons** |
| Clean install from ZIP: live API smoke | health, catalog, AI search, advisor, auth (401/200), admin RBAC (401 vs 200), cart → checkout → coupon → invoice PDF → order tracking — all OK |
| Sourced catalog (clean DB, `requirements.txt` only) | seed installs 90 products + 90 photos; `/products` returns 90; AI search returns results |
| Security spot checks | `bootstrap-admin` → 404, admin without token → 401, wrong password → 401 |
| Secret scan of tracked files + archive | no `.env`, no `*.db`, no runtime uploads, no `node_modules` |
| Release archive | `dist/TechCommerce-1.2.0.zip` - 427 files, 3.71 MB |

The 1 skipped test is `test_train_ranker.py`, which needs the optional ML
packages and now skips cleanly instead of erroring.

> Note: the product catalog is now **sourced** (90 real listings with verified
> photos) rather than generated. Products seed with `stock_quantity=0` — set
> real inventory before accepting orders. The demo coupons are still seeded by
> `scripts/seed_catalog.py`; the sourced path does not create reviews or orders.

---

## 4. Deliverables produced

- `docs/commercial/INSTALLATION.md`
- `docs/commercial/DEPLOYMENT.md`
- `docs/commercial/USER-MANUAL.md`
- `docs/commercial/PRODUCT-DESCRIPTION.md`
- `docs/commercial/FEATURE-LIST.md`
- `docs/commercial/FAQ.md`
- `docs/commercial/PRICING.md`
- `docs/commercial/MARKETPLACE-LISTINGS.md`
- `docs/commercial/SCREENSHOTS-CHECKLIST.md`
- `docs/commercial/README.md` (index)
- `CHANGELOG.md` → `[1.0.0]` section
- `LICENSE` (MIT)
- `dist/TechCommerce-1.2.0.zip` - 427 files, 3.71 MB, verified clean
- `data/catalog.json` + `uploads/products/catalog/` — 90 sourced products, 90 photos
- `scripts/seed_real_catalog.py`, `scripts/refresh_catalog.py`, `tests/test_catalog_snapshot.py`
- `scripts/build_release.py` — reproducible archive builder with guards
- `requirements-optional.txt`, `tests/test_coupons.py`, `tests/test_release_hardening.py`

**Git:** `main` at `f404d0c`, pushed to GitHub. Branches
`release/v1.0.0-commercial` and `release/v1.1.0-sourced` are pushed and equal to
`main`. Live deployment: **Render deploys from `main`**, so a redeploy picks up
every fix above.

---

## 5. Blockers requiring your action

| # | Blocker | Why it needs you | What to do |
|---|---|---|---|
| B1 | **Redeploy the API on Render** | I have no authorised access to your Render dashboard, and deploying is an external action you asked me to stop at. `main` is ready. | Render → `techcommerce-api` → **Manual Deploy → Deploy latest commit** |
| B2 | **Create the live admin** | The live database has no admin. Seeding will not create one unless `SEED_ADMIN_*` is set. | Render → Environment → set `SEED_ADMIN_EMAIL`, `SEED_ADMIN_PASSWORD` (12+ chars) → redeploy → the start command seeds once |
| B3 | **Set real stock** | Products seed with 10 demo units each. | `/admin/products` → set real inventory before selling, or set `DEMO_STOCK_PER_PRODUCT=0` and add stock yourself |
| B4 | **Product screenshots** | Needs your visual approval of the store. Shot list is ready. | Review the running app; I can capture the 13 shots on request |
| B5 | **Pricing sign-off** | Pricing is a commercial decision, not a technical one. | Review `docs/commercial/PRICING.md` ($79 / $149 recommended), confirm or adjust |
| B6 | **Marketplace accounts** | Account creation, KYC, payout setup, legal acceptance, publishing. | Provide an authorised session or do it yourself; listing copy is ready |
| B7 | **Live payment gateway credentials** | bKash/Nagad/SSLCommerz merchant onboarding is your legal identity. | Only needed to sell *through* the store, not to sell the product |
| B8 | **Support email + refund wording** | Required fields on every marketplace listing. | Supply both; they are the last blank fields in `MARKETPLACE-LISTINGS.md` |

> B2 matters: after the redeploy the store will show 90 products, but nobody can
> log into `/admin` until an admin exists or `SEED_ADMIN_*` is set.

## 6. Known limitations (disclose on listings — do not overclaim)

- The catalog is **sourced** (90 real retailer listings with verified photos), not
  generated. Reviews and sample orders are no longer seeded; a default install
  has none.
- Product prices are retailer reference prices captured at `observed_at`; they are
  not a live price feed. Products seed with `stock_quantity=0`.
- Catalog scraper imports pricing snapshots; it is not a live price feed.
- No automated email delivery: password reset generates the token but requires
  your SMTP/transactional-email adapter.
- Rate limiting is per-process and in-memory (fine for one instance; use Redis
  behind multiple workers).
- Payment callbacks are implemented with server-side verification, but each
  gateway needs merchant credentials and a sandbox pass before go-live.
- Single-tenant; no multi-tenant isolation.

## 7. Next actions (safe, in order)

1. **B1** — approve the push of `release/v1.1.0-sourced`; redeploy the API from it.
   This is what fixes the empty live store.
2. **B4/B3** — after the redeploy: seed once, then set real stock in the admin panel.
3. **B5** — approve a local run so screenshots can be captured (13 shots, ready).
4. **B6/B9** — confirm price and supply support email + refund wording.
5. **B7** — create/authorize marketplace accounts; listing copy is ready in
   `MARKETPLACE-LISTINGS.md`.
6. Re-run `python scripts/build_release.py` after any code change — seconds, and
   it re-verifies the archive.

Nothing above is blocked on technical work: the code, catalog, tests, archive and
listing material are finished. Every remaining item is a decision or an account
action that belongs to you.