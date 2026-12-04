# FAQ — TechCommerce

Answers limited to verified behaviour. If a question is not here, the honest
answer is in "Known limitations" at the bottom.

---

## Buying and licensing

**What exactly do I get?**
Full source code: FastAPI backend (`core/`, `main.py`), Next.js frontend
(`frontend/`), database models and Alembic migrations, a 90-product sourced catalog snapshot with verified photos,
229 automated tests, Docker and Render deployment configuration, and the full
documentation set (installation, deployment, user manual, FAQ, changelog).

**Is this a monthly subscription?**
No. It is a one-time source-code purchase. You host it yourself; there is no
per-order fee and no vendor dependency. AI search and the advisor run locally
with no external API key, so there are no per-query costs either.

**What licence does it come with?**
MIT (`LICENSE`). You may use it commercially, modify it and redistribute it. Keep
the copyright notice.

**Can I resell it or use it for client work?**
MIT permits it. You cannot resell the *same code* as a competing source-code
product and claim it as your own; that is a marketplace rule and an ethical line,
not a licence restriction.

**Can I use it for a client's store?**
Yes — that is a common use case. One licence covers the deployment you build
for them.

**Do I get updates?**
This is a delivered source package. You own the code from delivery. Ongoing
updates, if offered, are stated on the listing page — do not assume them.

---

## Technical requirements

**What do I need to run it?**
Python 3.11/3.12, Node.js 20, and about 2 GB of free RAM. Docker is optional but
makes setup easier. No external services are required for a local run.

**Does it need PostgreSQL?**
No. SQLite is the default and works out of the box. PostgreSQL is supported for
production (SQLite is single-writer), and converter scripts move data between the
two.

**Does it need Redis?**
Only for background jobs (Celery worker + beat for invoices and notifications).
The storefront, cart, checkout and admin panel run without it in local mode.

**Do I need API keys for the AI features?**
No. AI search and the advisor use a local parser and your own catalog. There is
no OpenAI/Anthropic dependency and no per-query cost.

**Which payment gateways are supported?**
bKash, Nagad and SSLCommerz adapters, plus cash on delivery. All three digital
gateways need *your* merchant credentials; they ship in sandbox mode by default.

**Does it work on shared hosting?**
Not the standard Python shared plan. You need a VPS, a PaaS (Render/Fly), or a
Docker host. Any host that runs a Python web process and a Node build works.

---

## Setup

**How long does installation take?**
Roughly 10 minutes locally once Python and Node are installed; 5–10 minutes for
the first Docker build.

**What is the admin login?**
Whatever you set in `SEED_ADMIN_EMAIL` / `SEED_ADMIN_PASSWORD`. The fallback demo
account is `admin@gmail.com` / `admin123` — change it before going live, and the
seed prints a warning while it is in use.

**The catalog is empty after install. What happened?**
The database was not seeded. Run `python -m scripts.seed` (or
`docker compose exec backend python -m scripts.seed`).

**Do I have to use the bundled products?**
No. Delete them from `/admin/products` or drop the database and start empty. The
seed only fills empty tables; it never overwrites your data.

**Can I import my existing catalog?**
Yes — `scripts/import_products.py` for CSV/JSON-style import, or
`scripts/import_icecat.py` for Icecat data (needs an Icecat API key). The
Bangladesh retailer scraper is included if your sources match it.

---

## Features

**How good is the AI search, really?**
It is a deterministic local parser, not a language model. It recognises budget
phrases, use cases, brands, categories and common specs, then scores catalog
items. It is fast, free and private. It will not understand arbitrary prose the
way an LLM would — that is the deliberate trade-off, and the graceful fallback to
keyword search keeps results usable.

**Is the comparison "winner" logic configurable?**
The scoring service (`core/services/comparison_scoring.py`) is plain Python.
Adjust the weights to match your own priorities.

**Does the PC Builder know real compatibility rules?**
It validates the rules stored in the compatibility table (socket, form factor,
power headroom) against your catalog data. Seed the rules correctly for your
product range.

**Can customers review products without buying?**
The review flow supports verified-purchase marking; whether that is enforced
depends on your configuration. Enforcing it strictly is a small policy change in
the review router.

**Does it send emails?**
Not by itself. Order and notification *records* are created. Delivering email
requires connecting an SMTP or transactional-email provider — a documented
extension point, not a missing feature pretending to work.

**Are invoices real PDFs?**
Yes — `POST /api/v1/invoices/{order_number}/generate` produces a PDF (verified in
the clean-install run), and `GET /api/v1/invoices/{order_number}` downloads it.

---

## Security

**Is the admin panel secure?**
Every admin endpoint verifies the JWT signature, expiry and admin role at router
level; customer tokens are rejected. Every mutation writes an audit row. This is
verified by automated tests (401 without a token, 403 for non-admins) and was a
deliberate fix — earlier builds had unauthenticated admin routes.

**Did you remove the old admin backdoor?**
Yes. `POST /api/v1/auth/bootstrap-admin` previously let anyone create
`admin@gmail.com` unauthenticated. It now requires a `BOOTSTRAP_TOKEN` secret,
returns 404 when that token is unset, and only works while no admin exists.

**Do error responses leak internals?**
No. Unhandled exceptions return `{"detail":"Internal server error"}`. Details and
tracebacks are written to the server log, and appear in the response only when
`DEBUG=true`.

**Are payment callbacks trusted?**
No. Callback data is verified server-side against the gateway before an order is
marked paid.

**How are passwords stored?**
bcrypt hashes (cost factor from the library default). No SHA256 fallback, and the
API never returns password hashes.

**Is upload safe?**
Uploads are streamed with a 5 MB cap and validated by MIME type *and* magic
bytes; the stored extension comes from the detected type, so a renamed executable
or an image-extension HTML file is rejected.

---

## Support and limits

**What if something breaks?**
Read the server log first — real tracebacks are logged there even when the
browser response is generic. `INSTALLATION.md` has a troubleshooting table. If it
is a defect in the shipped code, report it with the log excerpt and your
environment.

**Can I get a refund?**
Per the marketplace's policy. If the delivered package does not do what its
listing page promises, you are entitled to a refund under that policy.

**Do you offer customisation?**
Not included in the purchase price. The codebase is documented and MIT licensed
so your own developer (or a contractor) can extend it.

---

## Known limitations (read before buying)

1. **Bundled catalog is sourced, not synthetic.** It holds 90 real retailer listings with verified photos; prices are reference prices at the recorded observation time and products seed with zero stock.
   generated samples, not real transactions.
2. **No email delivery out of the box.** Password reset issues a token; you must
   connect a mail provider.
3. **Rate limiting is per process**, effective on one API instance. Multiple
   instances need a shared store (Redis).
4. **Payment gateways need your credentials** and a sandbox pass before go-live.
5. **Single-tenant.** No multi-seller marketplace, no tenant isolation.
6. **No refund/return workflow** and no subscription billing.
7. **Search is database-backed**, not Elasticsearch. Fine for tens of thousands
   of products; move to a search service at marketplace scale.
8. **Not a hosted service.** You are responsible for servers, TLS, backups and
   monitoring — the deployment guide covers all of it.