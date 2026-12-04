# Installation Guide — TechCommerce

**Version 1.0.0** · FastAPI + Next.js e-commerce platform

This guide takes you from a downloaded package to a running store on your own
machine. Two paths are covered: **Docker** (fastest) and **local** (for
development or when Docker is unavailable).

---

## 1. Requirements

| Component | Minimum | Notes |
|---|---|---|
| Python | 3.11 or 3.12 | 3.12 recommended; 3.12 is what CI and the clean-install verification used |
| Node.js | 20 LTS | required for the frontend |
| Disk | ~1.5 GB | ~700 MB Python + Node dependencies |
| RAM | 2 GB free | SQLite default needs very little |
| OS | Windows 10/11, macOS 12+, Linux | commands below are cross-platform |

Optional: Docker Desktop 4.x if you use the Docker path. PostgreSQL 15+ only if
you do not want to keep the default SQLite database.

---

## 2. What is in the package

```
TechCommerce/
├── main.py                 FastAPI entry point
├── core/                   models, routers, services
├── frontend/               Next.js 15 app
├── alembic/                database migrations
├── scripts/                seed.py, seed_catalog.py, scraper, importers
├── tests/                  pytest suite
├── requirements.txt        runtime dependencies (app + Docker + Celery)
├── requirements-optional.txt   ML modules, S3 storage, scraper
├── .env.example            configuration template
├── Dockerfile / docker-compose.yml
├── docs/                   documentation (this folder included)
└── CHANGELOG.md, LICENSE
```

The package deliberately contains **no** `node_modules/`, `.next/`, `*.db` or
`.env` file — those are generated in the steps below.

---

## 3. Docker installation (recommended)

### 3.1 Configure

```bash
cd TechCommerce
cp .env.example .env
```

Generate a signing secret and put it in `.env`:

```bash
# macOS / Linux
openssl rand -hex 32
# Windows PowerShell
[System.Convert]::ToHexString((1..32 | % { Get-Random -Maximum 256 }))
```

Set in `.env`:

```ini
JWT_SECRET_KEY=<paste the generated value>
SEED_ADMIN_EMAIL=owner@yourstore.com
SEED_ADMIN_PASSWORD=<a strong password you choose>
FRONTEND_URL=http://localhost:3000
```

> Never ship an installation with the demo password `admin123`. The seed prints
> a warning while it is in use.

### 3.2 Start

```bash
docker compose up --build
```

First build takes 5–10 minutes. The stack starts Redis, the API, a Celery
worker and beat, the frontend and nginx.

| Service | URL |
|---|---|
| Storefront | http://localhost |
| Storefront (direct) | http://localhost:3000 |
| API docs (Swagger) | http://localhost:8000/docs |
| Health check | http://localhost:8000/health |

### 3.3 Seed the catalog

The API auto-seeds an empty database on first boot. To force a reseed or use
custom admin credentials:

```bash
docker compose exec backend python -m scripts.seed
```

### 3.4 Stop / reset

```bash
docker compose down          # stop, keep data
docker compose down -v       # stop and DELETE all data volumes
```

### 3.5 Optional: PostgreSQL instead of SQLite

```bash
# in .env
DATABASE_URL=postgresql+psycopg://techcommerce:techcommerce@localhost:5432/techcommerce

docker compose --profile postgres up --build
```

---

## 4. Local installation (no Docker)

### 4.1 Backend

```bash
cd TechCommerce
python -m venv .venv

# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

Only install the optional extras if you need them:

```bash
pip install -r requirements-optional.txt   # ML modules, S3 storage, scraper
```

Configure and create the database:

```bash
cp .env.example .env        # then edit JWT_SECRET_KEY + SEED_ADMIN_*
python -m scripts.seed      # creates ./techcommerce.db with the 90-product sourced catalog
```

Start the API:

```bash
python -m uvicorn main:app --host 0.0.0.0 --port 8000
```

### 4.2 Frontend

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:3000.

The frontend calls the API at `NEXT_PUBLIC_API_URL` (default
`http://127.0.0.1:8000` in `frontend/.env.development`). If your API runs
elsewhere, create `frontend/.env.local`:

```ini
NEXT_PUBLIC_API_URL=http://127.0.0.1:8000
```

---

## 5. First login

1. Open http://localhost:3000/admin/login
2. Sign in with the `SEED_ADMIN_EMAIL` / `SEED_ADMIN_PASSWORD` you configured.
3. If you left the defaults, they are `admin@gmail.com` / `admin123`.
4. **Change the password immediately** under `/admin/customers`, or recreate the
   database with your own `SEED_ADMIN_*` values.

Customer accounts are created at `/register`. Guest checkout works without an
account.

### Recovering an admin on a hosted instance

Set `BOOTSTRAP_TOKEN` (long random string), `SEED_ADMIN_EMAIL` and
`SEED_ADMIN_PASSWORD`, then:

```bash
curl -X POST https://your-api.example.com/api/v1/auth/bootstrap-admin \
     -H "X-Bootstrap-Token: <your token>"
```

It only works while the database has no admin, and returns **404** when
`BOOTSTRAP_TOKEN` is not set.

---

## 6. Post-install checks

```bash
curl http://localhost:8000/health
# {"status":"ok","database":"up"}

curl "http://localhost:8000/api/v1/catalog/products?page=1&page_size=2"
```

Then in the browser: browse `/products`, search `/search`, build a PC at
`/pc-builder`, add to cart, apply coupon `TECH10`, and check out.

---

## 7. Running the tests

```bash
pip install -r requirements.txt
pytest -q                       # 229 passed, 1 skipped on a clean install
ruff check .                    # lint gate
```

The skip is the optional ML ranker test; it runs once
`requirements-optional.txt` is installed.

---

## 8. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `JWT_SECRET_KEY` error on Docker start | `.env` not configured | set `JWT_SECRET_KEY` (32+ bytes) |
| Empty catalog | database never seeded | `python -m scripts.seed` |
| 500 with "Internal server error" | genuine server error | read the server log — tracebacks go there, not to the browser |
| `Port 8000 already in use` | another process | Windows: `netstat -ano \| findstr :8000` then `taskkill /PID <pid> /F` |
| Frontend cannot reach the API | `NEXT_PUBLIC_API_URL` wrong | set it to your API origin and restart `npm run dev` |
| Coupon "Invalid coupon code" | typo / inactive | use a seeded code: `TECH10`, `WELCOME500`, `GAMING15`, `FREESHIP`, `FESTIVE20` |
| Payment "not configured" | no gateway credentials | that is expected in demo mode; add sandbox credentials in `.env` |
| Images 404 on a remote host | relative `/uploads/...` URLs | set the API origin in `NEXT_PUBLIC_API_URL` so `assetUrl()` resolves it |

Reset everything:

```bash
# local
rm techcommerce.db && python -m scripts.seed
# docker
docker compose down -v && docker compose up --build
```

---

## 9. Uninstall

```bash
docker compose down -v            # removes containers and data
deactivate 2>/dev/null || true    # leave the venv
rm -rf .venv frontend/node_modules techcommerce.db
```