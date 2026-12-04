# Product Description — TechCommerce

Copy-ready text for listings. Pick the length you need. Claims are limited to
what the shipped code actually does.

---

## Short (≈50 words) — for marketplace card / tweet

> TechCommerce is a production-ready e-commerce platform built with FastAPI and
> Next.js 15. It ships a full storefront, a secured admin dashboard with
> analytics, AI-powered natural-language search, a PC builder with compatibility
> checks, product comparison, coupons, invoicing and bKash/Nagad/SSLCommerz
> payment adapters. Source code included, MIT licensed.

---

## Medium (≈150 words) — Gumroad / Codester description

**Sell tech products online — with an actual working backend.**

TechCommerce is a complete, self-hosted e-commerce platform: **Python FastAPI**
on the backend, **Next.js 15 + React 19 + TypeScript** on the frontend, SQLite
out of the box and PostgreSQL when you scale.

**What makes it different from a template:** the smart features are real code,
not mockups. AI search parses "gaming laptop under 100000 for university" into
filters and returns ranked real catalog items. The PC Builder checks socket and
form-factor compatibility and estimates power draw. The comparison engine scores
a winner across specs and price.

The admin panel enforces JWT + role checks on every endpoint, writes an audit log
for every mutation, and gives you revenue charts, order management, coupons,
delivery zones, customer administration and PDF invoices.

Everything is documented: installation, deployment, user manual, API reference
at `/docs`. Run it locally in about ten minutes. **Source included. MIT licence.**

---

## Long (≈450 words) — for a landing page or AppSumo-style pitch

### TechCommerce — a complete tech e-commerce platform you own

Most "e-commerce templates" stop at pretty product cards. TechCommerce keeps
going: it has the catalog engine, the checkout, the payment adapters, the admin
operations, the analytics and the smart shopping tools that make an online tech
store actually work.

#### Built for tech retail

Selling laptops, PC components or phones means structured data — CPU, socket,
RAM type, GPU, wattage, refresh rate. TechCommerce is built around a
**specification engine** with per-category templates, so product pages render
comparable spec tables instead of a wall of text. That same structure powers the
comparison engine and the PC builder.

#### Shopping that understands people

- **Natural-language AI search.** No API key, no per-query cost. A local parser
  extracts budget, use case, brand, category and specs from a sentence and scores
  matching products. Graceful filter relaxation means a near-miss query still
  returns useful results.
- **AI Advisor.** Plain-English product recommendations drawn only from your real
  catalog.
- **PC Builder.** Pick parts, get compatibility validation, estimated power draw
  and bottleneck warnings.
- **Comparison.** Side-by-side specs, price and an explainable winner.

#### An admin panel that is actually secure

Every `/api/v1/admin` endpoint verifies the JWT signature, expiry and admin role.
Previously the platform's admin routes were unauthenticated stubs — that is
fixed, and the flow is covered by automated tests (401 without a token, 403 for
customers, audit rows on all mutations).

You get a dashboard with 30-day revenue, orders by status, top products and
low-stock alerts; full product CRUD with validated image uploads; order
management with enforced status transitions; coupons with usage limits and
expiry; delivery zones; customer administration; and role-based staff access.

#### Commerce done properly

Session carts, guest checkout, server-validated coupons, delivery-zone charges,
invoice PDFs, and payment adapters for **bKash, Nagad and SSLCommerz** with
server-side verification — callbacks are never trusted, and sandbox mode is the
default so you cannot accidentally charge a real card while testing.

#### Deploy anywhere

Docker Compose (with Redis, Celery worker and beat, nginx), a one-click Render
blueprint, or plain `uvicorn` + `npm run build`. SQLite by default, PostgreSQL
for production, and converter scripts for moving between them.

#### Documented and tested

229 automated tests pass on a clean install, lint is clean, and the package
includes an installation guide, deployment guide, user manual, FAQ and API
reference. A clean-install verification — empty database → seed → serve → guest
checkout with a coupon, invoice and tracking — is part of the release process.

#### What you get

Full source code (backend + frontend), database schema and migrations, seed
90-product sourced catalog snapshot with verified photos, test suite, Docker and Render deployment configs,
and the complete documentation set. **MIT licensed — use it commercially, modify
it, ship it.**

#### Honest limitations

The bundled catalog is 90 sourced retailer listings with reference prices and zero stock (set your own inventory). Email delivery for
password resets needs your SMTP provider. Rate limiting is per-process. Payment
gateways require your own merchant credentials. This is a single-tenant platform,
not a SaaS with tenant isolation.

---

## Feature bullets (for a feature section)

- FastAPI + SQLAlchemy 2.0 + Pydantic v2 backend, Alembic migrations
- Next.js 15 / React 19 / TypeScript / Tailwind frontend, 22 routes
- 100+ documented API endpoints, interactive docs at `/docs`
- JWT auth with refresh tokens; bcrypt password hashing
- Role-based access: admin, employee, customer
- AI natural-language product search (budget, use case, brand, specs)
- AI Advisor recommendations from the live catalog
- PC Builder with compatibility and power checks
- Product comparison with winner scoring
- Spec engine with per-category templates
- Cart, guest checkout, coupons, delivery zones
- bKash / Nagad / SSLCommerz adapters, sandbox-first
- PDF invoices, order notifications
- Admin dashboard with revenue analytics and audit logging
- Image upload with magic-byte validation
- Rate limiting on auth and search endpoints
- Docker Compose, Render blueprint, Postgres + SQLite support
- 229 passing tests, clean lint, error responses that never leak internals

---

## SEO keywords

e-commerce platform source code, FastAPI e-commerce, Next.js store template,
headless commerce, PC builder script, product comparison engine, AI product
search, Bangladesh payment gateway integration, bKash Nagad SSLCommerz,
marketplace source code, admin dashboard, MIT e-commerce source.

---

## Tagline options

1. "A complete tech storefront — with the smart parts actually built."
2. "FastAPI + Next.js commerce, from catalog engine to invoice PDF."
3. "Own your store. Source code, tests and docs included."