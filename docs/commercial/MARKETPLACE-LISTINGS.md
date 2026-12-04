# Marketplace Listings — TechCommerce v1.0.0

Submission-ready copy for each platform, in priority order. **Nothing here has
been published.** Account creation, KYC, legal acceptance, payout setup and the
final Publish action are yours.

---

## 0. Shared assets checklist

Prepare once, reuse everywhere:

| Asset | Spec | Status |
|---|---|---|
| Title | ≤ 70 chars | drafted below |
| Short description | ≤ 160 chars | drafted below |
| Long description | platform limit | `PRODUCT-DESCRIPTION.md` (short/medium/long) |
| Feature list | bullet list | `FEATURE-LIST.md` |
| Screenshots | 1280×720 min, 6–8 images | **pending** — see `SCREENSHOTS-CHECKLIST.md` |
| Cover image | 1280×720 or 1600×900 | **pending** |
| Demo URL | live storefront | **pending** — needs an approved deploy |
| Documentation | PDF or folder | ready (`docs/commercial/*.md`) |
| Licence file | `LICENSE` | ready (MIT) |
| Support email | your address | **you must supply** |
| Refund terms | platform policy | **you must confirm** |

**Suggested title (all platforms):**
`TechCommerce — FastAPI + Next.js E-Commerce Platform with AI Search & PC Builder`
(70 chars)

**Short description:**
`Production-ready tech e-commerce platform: FastAPI + Next.js 15, AI search, PC builder, comparison, coupons, invoices, bKash/Nagad/SSLCommerz, admin analytics.`
(159 chars)

---

## 1. Gumroad (priority 1)

**Why first:** fastest to publish, keeps the largest share, no review gate, good
for developer buyers.

### Product name
`TechCommerce — E-Commerce Platform (FastAPI + Next.js)`

### Tagline
`A complete tech storefront — with the smart parts actually built.`

### Price
$79 standard / $149 extended (see `PRICING.md`)

### Description (paste as-is)

```
Sell tech products online — with an actual working backend, not a mockup.

TechCommerce is a complete, self-hosted e-commerce platform:
• Backend: Python FastAPI + SQLAlchemy 2.0 + Pydantic v2 + Alembic
• Frontend: Next.js 15, React 19, TypeScript, Tailwind
• Database: SQLite out of the box, PostgreSQL for production

WHAT MAKES IT DIFFERENT

The smart features are real code:
• AI search — parses "gaming laptop under 100000 for university" into budget,
  use case, brand and specs, then ranks real catalog items. No API key, no
  per-query cost.
• AI Advisor — plain-English recommendations from your own catalog only.
• PC Builder — component compatibility, power estimation, bottleneck warnings.
• Comparison engine — side-by-side specs, price and an explainable winner.
• Specification engine — per-category spec templates, so laptop and component
  pages render comparable tables instead of text blobs.

A SECURED ADMIN PANEL
• JWT signature + expiry + role verified on every admin endpoint
• Audit log on every mutation
• Revenue/orders/top-products analytics, low-stock alerts
• Product, order, coupon, delivery-zone and customer management
• Image uploads validated by MIME type AND magic bytes (5 MB cap)
• Role-based staff access with an employee workspace

COMMERCE
• Session cart, guest checkout, server-validated coupons
• Delivery zones with charges and estimated days
• bKash / Nagad / SSLCommerz adapters — sandbox by default, callbacks verified
  server-side (never trusted)
• PDF invoices and order tracking

DEPLOY ANYWHERE
• Docker Compose (API, frontend, Redis, Celery worker + beat, nginx)
• One-click Render blueprint
• Or plain uvicorn + npm run build
• SQLite ↔ PostgreSQL converter scripts included

QUALITY YOU CAN CHECK
• 229 automated tests passing on a clean install
• Clean lint (ruff)
• Clean-install verification: empty database → seed → serve → guest checkout
  with a coupon → invoice PDF → order tracking
• Error responses never leak tracebacks or internal paths

WHAT YOU GET
Full source (backend + frontend), database models + migrations, demo catalog
generator, test suite, Docker and Render configs, and documentation:
installation guide, deployment guide, user manual, FAQ, feature list, changelog.

LICENCE
MIT — use it commercially, modify it, ship it. Copyright notice must stay.

HONEST LIMITATIONS
• Bundled catalog is 90 sourced listings with reference prices and zero stock; set your own inventory
• Email delivery (password reset, order mail) needs your SMTP provider
• Rate limiting is per-process (single instance); use Redis for multi-instance
• Payment gateways need your own merchant credentials
• Single-tenant platform, not a multi-seller SaaS

REQUIREMENTS
Python 3.11/3.12, Node.js 20, ~2 GB RAM. Docker optional.

Support: <YOUR SUPPORT EMAIL> · Documentation included. Refunds per Gumroad policy.
```

### Gumroad settings
- Type: **Digital product**
- Content: ZIP (see §6 packaging) + `docs/commercial/` + `LICENSE`
- Versions: one version `1.0.0`
- Licence tiers: **Standard** and **Extended** (two products or one product with
  two variants — Extended = unlimited client projects)
- Enable "Receipt" with install instructions link
- Disable "Allow comments"? Optional; comments help conversion, keep them on
- Refund policy: "30 days, per Gumroad policy" (confirm)

**Actions I will not take:** creating the Gumroad account, entering payout/bank
details, accepting Gumroad's terms, publishing.

---

## 2. Codester (priority 2)

**Why:** category-specific buyers (scripts/templates), higher-intent traffic.

- Category: **Scripts → E-commerce** (secondary: *Web Applications*)
- Title: `TechCommerce — Tech E-Commerce Platform | FastAPI + Next.js | AI Search, PC Builder`
- Price: $69 regular / $139 extended
- Files: ZIP only (Codester expects a single archive)
- Include: `docs/` folder, `LICENSE`, `CHANGELOG.md`

### Description (adapt the Gumroad text)

Use the Gumroad description, then append:

```
INSTALLATION SUPPORT
Installation guide included. Paid installation available on request.

TECH STACK
Python 3.12 · FastAPI · SQLAlchemy 2.0 · Alembic · PostgreSQL/SQLite
Next.js 15 · React 19 · TypeScript · Tailwind CSS
Redis · Celery · Docker Compose · nginx

DOCUMENTATION INCLUDED
Installation guide · Deployment guide · User manual · FAQ · Changelog
```

**Codester requirements to verify before submitting:** their reviewer checks
that the item installs from the included files. Because the package excludes
`node_modules/`, state clearly in the item notes: *"Run `npm install` in
`frontend/` — dependencies are installed by the buyer, not bundled."*

**Actions I will not take:** account creation, author agreement acceptance,
submission/publish.

---

## 3. Fiverr (priority 3)

Sell **installation and customisation as a service** — not the code itself
(Fiverr's digital-product rules differ per category).

### Gig title
`I will install and configure your TechCommerce e-commerce platform`

### Packages

| Tier | Price | Delivery | Includes |
|---|---|---|---|
| Basic | $250 | 3 days | Install on your server, seed catalog, admin setup, smoke test |
| Standard | $400 | 5 days | + branding (logo, colours, copy), payment sandbox config |
| Premium | $600 | 7 days | + catalog import (up to 500 products), SMTP setup, go-live checklist |

### Gig description

```
You get a working store, not a half-configured install.

I install and configure TechCommerce (FastAPI + Next.js), the e-commerce
platform I build and maintain, on your server:

• Server setup and deployment (Docker Compose, VPS, or Render)
• Environment configuration and secrets
• Database setup (SQLite or PostgreSQL) and catalog seeding
• Admin account provisioning with your own credentials
• Payment gateway sandbox configuration (bKash / Nagad / SSLCommerz)
• Full smoke test: catalog, search, cart, checkout, coupon, invoice, tracking
• Handover call and written notes

What you need to provide: server access (or a host account), a domain, and your
payment merchant credentials if you want gateways live.

Please message me before ordering so I can confirm your environment.
```

**Actions I will not take:** creating the Fiverr seller account, identity
verification, publishing the gig, messaging buyers.

---

## 4. Upwork (priority 4)

### Project-catalog entry title
`FastAPI + Next.js E-Commerce Platform — Full Installation & Configuration`

### Description

```
I deploy and configure TechCommerce, a production e-commerce platform built with
FastAPI (Python) and Next.js 15 (TypeScript), on your infrastructure.

Scope:
1. Server provisioning and deployment (Docker Compose on a VPS, or Render)
2. Environment and secret configuration (JWT, database, CORS, admin credentials)
3. Database setup (SQLite or PostgreSQL) with migrations and catalog seeding
4. Payment gateway sandbox setup (bKash / Nagad / SSLCommerz) or COD
5. End-to-end verification: catalog, AI search, cart, checkout, coupon, invoice,
   order tracking
6. Written handover documentation

Deliverables: a running store, admin access, and a configuration summary.

Fixed price: $300 (installation) · $150 per additional customisation.
Timeline: 2–4 days.

You provide: host/server access, domain, and merchant credentials if gateways are
required. The platform source is MIT licensed and included.
```

**Actions I will not take:** account creation, proposals, client messaging,
contracts.

---

## 5. AppSumo (priority 5, optional)

AppSumo is for SaaS subscriptions, not source-code products. Two honest options:

**Option A — skip it.** AppSumo's model (lifetime deals, hosted SaaS, high revenue
share) does not fit a self-hosted source product. Submitting a source-code ZIP
will likely be rejected.

**Option B — only if you host it.** If you later run TechCommerce as a hosted
service (multi-tenant, monthly plans), AppSumo becomes viable. That requires real
build work: tenant isolation, billing, onboarding — none of which exists today.
Do not claim it does.

**Recommendation:** skip AppSumo for v1.0.0; revisit only if you build a hosted
version. That is the honest call, not a shortcut.

---

## 6. Release package (ZIP) — required for every submission

Build the archive with this exclusions list. Excludes are non-negotiable: they
carry secrets, machine state, or hundreds of MB of dead weight.

**Include**
```
main.py, core/, scripts/, alembic/, ml/ (source only), tests/
frontend/ (source, config, package.json, package-lock.json, public/)
nginx/, docs/, Dockerfile, docker-compose.yml, render.yaml
requirements.txt, requirements-optional.txt, .env.example
README.md, CHANGELOG.md, LICENSE, COMMERCIALIZATION-STATUS.md
alembic.ini, pyproject.toml, pytest.ini, .gitignore
```

**Exclude**
```
.git/  .github/ (optional, keep if you want CI examples)
node_modules/  frontend/.next/  frontend/out/  frontend/node_modules/
__pycache__/  *.pyc  .pytest_cache/  .ruff_cache/
.env  .env.local  frontend/.env.local
*.db  *.sql  *.dump  techcommerce.db
uploads/ (runtime artifacts; keep uploads/products/cat-*.svg placeholders)
scripts/.scrape_cache/  .vercel/
```

**Verify before uploading**

```bash
# no secrets
unzip -l TechCommerce-1.0.0.zip | grep -Ei '\.env$|\.db$|\.git/|node_modules'
# should print nothing

# size sanity (should be well under 20 MB)
ls -lh TechCommerce-1.0.0.zip

# the package actually works
unzip TechCommerce-1.0.0.zip -d /tmp/tc-check
cd /tmp/tc-check && python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt && python -m scripts.seed && pytest -q
```

---

## 7. Listing approval gates — your decisions

| # | Decision | Who |
|---|---|---|
| 1 | Final price per channel | you |
| 2 | Account creation / login per marketplace | you |
| 3 | Terms of service / author agreement acceptance | you |
| 4 | Payout and tax details | you |
| 5 | Refund policy wording | you |
| 6 | Support email + response window | you |
| 7 | Screenshots / cover images | we capture together, you approve |
| 8 | Publishing the listing | you |

I have prepared everything up to those gates and stopped there.