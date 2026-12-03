# Deployment Guide — TechCommerce

**Version 1.0.0** · Production deployment for a single-tenant storefront.

Three targets are documented: **VPS with Docker Compose** (recommended),
**Render**, and **Vercel + separate API host**. Every step assumes you have
already completed `INSTALLATION.md` once locally.

---

## 1. Production checklist

Do these before exposing the store to customers.

| # | Item | Why |
|---|---|---|
| 1 | `JWT_SECRET_KEY` = 32+ random bytes | token forgery otherwise |
| 2 | `SEED_ADMIN_PASSWORD` set, ≠ `admin123` | default admin is public |
| 3 | `DEBUG` unset or `false` | prevents error details leaking |
| 4 | `DATABASE_URL` → PostgreSQL | SQLite is single-writer |
| 5 | HTTPS in front of everything | secure cookies + payment redirects |
| 6 | `FRONTEND_URL` + `CORS_EXTRA_ORIGINS` exact | blocks cross-origin misuse |
| 7 | `PAYMENT_SANDBOX_MODE=false` + live merchant credentials | only when going live |
| 8 | `SENTRY_DSN` set | you need to see runtime errors |
| 9 | Backups scheduled | orders/customers are money |
| 10 | Redis reachable by Celery | invoices/notifications queue |

---

## 2. Target A — VPS with Docker Compose (recommended)

### 2.1 Server

Ubuntu 22.04/24.04, 2 vCPU / 2 GB RAM / 40 GB SSD is enough for a small store.
Open ports 80 and 443 only.

```bash
sudo apt update && sudo apt install -y docker.io docker-compose-plugin nginx certbot python3-certbot-nginx git
sudo usermod -aG docker $USER && newgrp docker
git clone <your-repo> /opt/techcommerce && cd /opt/techcommerce
```

### 2.2 Environment

```bash
cp .env.example .env
nano .env
```

```ini
DATABASE_URL=postgresql+psycopg://techcommerce:<db-password>@postgres:5432/techcommerce
JWT_SECRET_KEY=<openssl rand -hex 32>
SEED_ADMIN_EMAIL=owner@yourstore.com
SEED_ADMIN_PASSWORD=<strong>
FRONTEND_URL=https://yourstore.com
CORS_EXTRA_ORIGINS=https://www.yourstore.com
NEXT_PUBLIC_API_URL=https://api.yourstore.com
PAYMENT_SANDBOX_MODE=true
DEBUG=false
SENTRY_DSN=
POSTGRES_PASSWORD=<db-password>
```

### 2.3 Launch

```bash
docker compose --profile postgres up -d --build
docker compose exec backend python -m scripts.seed   # first boot only
docker compose ps
curl -f https://yourstore.com/health
```

### 2.4 TLS + reverse proxy

nginx in the compose stack listens on `:80`. Put TLS in front with host nginx:

```nginx
# /etc/nginx/sites-available/techcommerce
server {
    listen 80;
    server_name yourstore.com www.yourstore.com;
    location /.well-known/acme-challenge/ { root /var/www/html; }
    location / { return 301 https://$host$request_uri; }
}
server {
    listen 443 ssl http2;
    server_name yourstore.com www.yourstore.com;
    ssl_certificate     /etc/letsencrypt/live/yourstore.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/yourstore.com/privkey.pem;

    client_max_body_size 10M;

    location /api/     { proxy_pass http://127.0.0.1:8000; include proxy_params; }
    location /uploads/ { proxy_pass http://127.0.0.1:8000; include proxy_params; }
    location /         { proxy_pass http://127.0.0.1:3000; include proxy_params; }
}
```

```bash
sudo ln -s /etc/nginx/sites-available/techcommerce /etc/nginx/sites-enabled/
sudo certbot --nginx -d yourstore.com -d www.yourstore.com
sudo nginx -t && sudo systemctl reload nginx
```

### 2.5 Backups

```bash
# /opt/techcommerce/backup.sh
docker compose exec -T postgres pg_dump -U techcommerce techcommerce | gzip > /var/backups/tc-$(date +%F).sql.gz
find /var/backups -name 'tc-*.sql.gz' -mtime +14 -delete
```

```bash
crontab -e
0 3 * * * /opt/techcommerce/backup.sh
```

Also back up `uploads_data` (product images, invoice PDFs).

### 2.6 Updates

```bash
cd /opt/techcommerce
git pull
docker compose --profile postgres up -d --build
docker compose exec backend alembic upgrade head
```

---

## 3. Target B — Render (blueprint included)

`render.yaml` in the repository defines a free Postgres database and a Python
web service.

1. Push the repository to GitHub.
2. Render → **New → Blueprint** → select the repo.
3. Set the secrets Render asks for: `SEED_ADMIN_EMAIL`, `SEED_ADMIN_PASSWORD`,
   `SENTRY_DSN` (optional), `CORS_EXTRA_ORIGINS` (your frontend origin).
4. Deploy. `JWT_SECRET_KEY` is generated automatically.
5. Deploy the frontend separately (Cloudflare Pages, Vercel, or Render static)
   with `NEXT_PUBLIC_API_URL` pointing at the API URL.
6. Verify `https://<api>.onrender.com/health` and log in at `/admin/login`.

Notes:
- The start command runs `alembic upgrade head`, then `scripts.seed`, then
  Gunicorn. Seeding only fills an empty database.
- Free Render Postgres expires; move to a paid instance before going live.
- Set `DEBUG` to `false` (the blueprint already does).

---

## 4. Target C — Vercel frontend + separate API

**API** (Render/Fly/VPS): deploy the FastAPI app, then set `FRONTEND_URL` and
`CORS_EXTRA_ORIGINS` to your Vercel domain. CORS already allows
`https://*.vercel.app` via regex — add your custom domain explicitly.

**Frontend** (Vercel):

```
Root directory:   frontend
Build command:    npm run build
Output:           Next.js default (do not use "export")
Env:              NEXT_PUBLIC_API_URL=https://api.yourstore.com
```

Because `NEXT_PUBLIC_*` is inlined at build time, changing the API URL requires
a redeploy.

---

## 5. Database migration (SQLite → PostgreSQL)

```bash
# 1. Export the current SQLite data
python scripts/convert_sqlite_to_postgres.py     # writes techcommerce_postgres.sql

# 2. Point the app at Postgres
export DATABASE_URL=postgresql+psycopg://user:pass@host:5432/techcommerce

# 3. Create the schema, then import the dump
alembic upgrade head
psql "$DATABASE_URL" -f techcommerce_postgres.sql

# 4. Verify row counts
psql "$DATABASE_URL" -c "select count(*) from products; select count(*) from orders;"
```

The reverse direction (`scripts/convert_postgres_to_sqlite.py`) exists for
pulling a production snapshot into a local environment.

---

## 6. Scaling notes

| Concern | Now | When to change |
|---|---|---|
| Workers | 2 Gunicorn workers | >2 as CPU allows; each worker = 1 process |
| Rate limiting | in-process memory | move to Redis when running >1 instance |
| Sessions/cart | DB-backed via cookie | already stateless-safe for multi-instance |
| Celery | 1 worker + beat | scale workers for invoice/notification volume |
| Static files | served by FastAPI `/uploads` | move to S3/R2 (`S3_*` env + storage backend) behind a CDN |
| Database | Postgres pool 5+10 | raise `pool_size` for higher concurrency |

---

## 7. Monitoring

- **Health**: `GET /health` returns `{"status":"ok","database":"up"}`; a DB
  failure returns `200` with `{"status":"degraded"}` so load balancers keep the
  instance up while you are alerted.
- **Sentry**: set `SENTRY_DSN` — unhandled exceptions are reported server-side
  (browser responses stay generic unless `DEBUG=true`).
- **Logs**: structured access log per request (`method path status ms`) plus
  audit rows for every admin mutation.
- **Uptime**: point your monitor at `/health` every 60 s.

---

## 8. Security operations

| Task | Command |
|---|---|
| Rotate JWT secret | change `JWT_SECRET_KEY`, restart → all sessions invalidated |
| Reset an admin password | `SEED_ADMIN_*` + `POST /auth/bootstrap-admin` (only if no admin exists), otherwise `/admin/customers` or SQL |
| Review admin actions | `select * from audit_logs order by created_at desc limit 50;` |
| Check CORS | send an `Origin` header from a non-allowed domain, expect no ACAO header |
| Verify error safety | trigger a 500 with `DEBUG=false`, expect `{"detail":"Internal server error"}` |

---

## 9. Go-live smoke test

Run in this order on the production URL:

1. `GET /health` → `ok`
2. `GET /api/v1/catalog/products?page=1` → products present
3. Register a test customer at `/register`
4. Log in at `/admin/login` with the production admin
5. `GET /api/v1/admin/dashboard` with the token → `200`; without → `401`
6. Add a product to cart, apply `TECH10`, check out as guest
7. Download the invoice PDF
8. Track the order by number + email
9. Trigger a failing request and confirm no traceback is returned
10. Confirm backups ran, then delete the test order and test customer

---

## 10. Rollback

```bash
git log --oneline -5
git checkout <previous-tag>
docker compose --profile postgres up -d --build
# database: restore the latest dump if a migration must be undone
gunzip -c /var/backups/tc-YYYY-MM-DD.sql.gz | docker compose exec -T postgres psql -U techcommerce techcommerce
```

Keep the previous image tag and a recent dump before every deploy — that pair
is your rollback.