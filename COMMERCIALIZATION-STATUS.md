# Commercialization Status — TechCommerce

**Owner:** Takbir Zaman Bhuiyan
**Branch:** `release/v1.0.0-commercial` (local, not pushed)
**Last updated:** 2026-12-03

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

### Verified and dismissed (not defects)
- **56 active products with zero stock returning 400 "Insufficient stock".** Correct behaviour: the storefront card shows *Out of Stock* and the product page disables *Add to Cart*. Business data (samples deplete stock), not a code bug.

---

## 3. Quality gates (current evidence)

| Gate | Result |
|---|---|
| Backend tests, clean Python 3.12 venv from `requirements.txt` | **229 passed, 1 skipped** |
| Backend tests, extracted from the release ZIP | **229 passed, 1 skipped** |
| Lint (`ruff check .`) | **clean** |
| Frontend production build | **green, 22 routes** |
| Clean install: seed from empty DB | **1,089 products, 3,021 reviews, 5 coupons, 48 orders** |
| Clean install from ZIP: live API smoke | health, catalog, AI search, advisor, auth (401/200), admin RBAC (401 vs 200), cart → checkout → coupon → invoice PDF → order tracking — all OK |
| Security spot checks (from ZIP) | `bootstrap-admin` → 404, admin without token → 401, wrong password → 401 |
| Secret scan of tracked files + archive | no `.env`, no `*.db`, no uploads, no `node_modules` |
| Release archive | `dist/TechCommerce-1.0.0.zip` — 332 files, 2.28 MB |

The 1 skipped test is `test_train_ranker.py`, which needs the optional ML
packages and now skips cleanly instead of erroring.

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
- `dist/TechCommerce-1.0.0.zip` — 332 files, 2.28 MB, verified clean
- `scripts/build_release.py` — reproducible archive builder with guards
- `requirements-optional.txt`, `tests/test_coupons.py`, `tests/test_release_hardening.py`

**Git:** commits `0aa35bf`, `f99d94d`, `5e409fe` on `release/v1.0.0-commercial`
(not pushed). 303 files changed vs `main`.

---

## 5. Blockers requiring your action

| # | Blocker | Why it needs you | What to do |
|---|---|---|---|
| B1 | **Push the release branch** | I never push without approval. | `git push -u origin release/v1.0.0-commercial` (or ask me to prepare the exact command) |
| B2 | **Merge decision** | The release branch carries 303 changed files (includes previously uncommitted platform work). Merging needs your call. | `git diff main..release/v1.0.0-commercial --stat`, then merge |
| B3 | **Product screenshots** | Needs a running stack + your visual approval. Shot list is ready. | Approve a local run; I capture with a headless browser |
| B4 | **Pricing sign-off** | Pricing is a commercial decision, not a technical one. | Review `docs/commercial/PRICING.md` ($79 / $149 recommended), confirm or adjust |
| B5 | **Marketplace accounts** | Account creation, KYC, payout setup, legal acceptance, publishing. | I will not create accounts, accept agreements, or publish. Provide an authorized session or do it yourself |
| B6 | **Live payment gateway credentials** | bKash/Nagad/SSLCommerz merchant onboarding is your legal identity. | Only needed to sell *through* the store, not to sell the product |
| B7 | **Demo catalogue content** | Seeded products/reviews are synthetic samples. | Confirm you are selling the *platform*, not the sample catalogue |
| B8 | **Support email + refund wording** | Required fields on every marketplace listing. | Supply both; they are the last blank fields in `MARKETPLACE-LISTINGS.md` |

## 6. Known limitations (disclose on listings — do not overclaim)

- Reviews, orders and customer accounts in the seed are **synthetic demo data**.
- Catalog scraper imports pricing snapshots; it is not a live price feed.
- No automated email delivery: password reset generates the token but requires
  your SMTP/transactional-email adapter.
- Rate limiting is per-process and in-memory (fine for one instance; use Redis
  behind multiple workers).
- Payment callbacks are implemented with server-side verification, but each
  gateway needs merchant credentials and a sandbox pass before go-live.
- Frontend ships with a single demo admin account; no multi-tenant isolation.

## 7. Next actions (safe, in order)

1. **B3** — approve a local run so screenshots can be captured (13 shots, list ready).
2. **B4/B8** — confirm price and supply support email + refund wording.
3. **B1** — approve the push; then open a PR from `release/v1.0.0-commercial`.
4. **B5** — create/authorize marketplace accounts; I then hand over the ready
   listing copy in `MARKETPLACE-LISTINGS.md`.
5. Re-run `python scripts/build_release.py` after any code change — it takes
   seconds and re-verifies the archive.

Nothing above is blocked on technical work: the code, tests, archive and
listing material are finished. Every remaining item is a decision or an
account action that belongs to you.