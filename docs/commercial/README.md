# Commercial Documentation — TechCommerce v1.0.0

Everything a buyer or operator needs. Start with the document that matches your
role.

| Document | Audience | Read when |
|---|---|---|
| [INSTALLATION.md](INSTALLATION.md) | buyer, developer | getting it running locally or in Docker |
| [DEPLOYMENT.md](DEPLOYMENT.md) | operator, DevOps | putting it on a real server |
| [USER-MANUAL.md](USER-MANUAL.md) | store staff, shoppers | learning the storefront and admin panel |
| [PRODUCT-DESCRIPTION.md](PRODUCT-DESCRIPTION.md) | seller | writing a listing |
| [FEATURE-LIST.md](FEATURE-LIST.md) | buyer, seller | checking what is actually included |
| [FAQ.md](FAQ.md) | buyer | questions before purchase |
| [PRICING.md](PRICING.md) | seller | setting the price |
| [MARKETPLACE-LISTINGS.md](MARKETPLACE-LISTINGS.md) | seller | submission copy per platform |
| [SCREENSHOTS-CHECKLIST.md](SCREENSHOTS-CHECKLIST.md) | seller | capturing listing images |

---

## Quick start (TL;DR)

```bash
# Docker
cp .env.example .env      # set JWT_SECRET_KEY, SEED_ADMIN_EMAIL, SEED_ADMIN_PASSWORD
docker compose up --build
# → http://localhost (store)  ·  http://localhost:8000/docs (API)

# Local
pip install -r requirements.txt
python -m scripts.seed
python -m uvicorn main:app --port 8000
cd frontend && npm install && npm run dev
# → http://localhost:3000
```

Demo admin (only if you did not set `SEED_ADMIN_*`): `admin@gmail.com` /
`admin123`. **Change it before production.**

Seeded coupons: `TECH10`, `WELCOME500`, `GAMING15`, `FREESHIP`, `FESTIVE20`.

---

## Verified state of this release

| Check | Result |
|---|---|
| Automated tests (clean Python 3.12 venv) | **229 passed, 1 skipped** |
| Lint (`ruff check .`) | clean |
| Frontend production build | green, 22 routes |
| Clean install (empty DB → seed → serve) | 90 sourced products + 90 verified photos |
| Live smoke test | health, catalog, AI search, advisor, auth, admin RBAC, cart → checkout → coupon → invoice → tracking |
| Secret scan | no `.env`, no `*.db` in the package |

The one skipped test is the optional ML ranker test; it runs after installing
`requirements-optional.txt`.

---

## Known limitations

Disclosed deliberately — do not ship a listing that contradicts this list.

1. The catalog is sourced (90 real retailer listings with verified photos). Products seed with zero stock; reviews and orders are not seeded.
2. **No email delivery out of the box** — password reset issues a token; connect
   an SMTP/transactional-email provider to send it.
3. **Rate limiting is per process** — effective on a single API instance.
4. **Payment gateways need your own merchant credentials** (bKash, Nagad,
   SSLCommerz). Sandbox mode is the default.
5. **Single-tenant** — one store per deployment, no multi-seller marketplace.
6. No refund/return workflow, no subscription billing.
7. Search is database-backed, sized for tens of thousands of products.

---

## Licence

MIT — see [`../../LICENSE`](../../LICENSE).
Copyright © 2026 Takbir Zaman Bhuiyan.