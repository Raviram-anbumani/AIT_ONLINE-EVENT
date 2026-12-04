# Dec&Dash — Production Deployment Guide

This guide covers deploying **Dec&Dash** with the compiled React SPA (`dist/`), **FastAPI + Uvicorn** backend (`backend/app/main.py`), and **MySQL 8.0** behind a TLS-terminating reverse proxy (**Nginx** or **Caddy**).

---

## 1. Production Deployment Architecture

```mermaid
flowchart LR
    U["Student / Admin Browsers (HTTPS)"] --> RP["Nginx / Caddy Reverse Proxy (TLS 443)"]
    RP -->|"Static SPA + try_files -> index.html"| DIST["Built React Assets (dist/)"]
    RP -->|"/api/ -> Proxy Pass + Forwarded Headers"| UV["Uvicorn ASGI Workers (127.0.0.1:8000)"]
    UV -->|"PyMySQL Pool (size=10, overflow=20, utf8mb4)"| MYSQL["MySQL 8.0 Database Server (127.0.0.1:3306)"]
    BK["Scheduled mysqldump --single-transaction"] --> MYSQL
```

> **Scaling Note on Workers:** `backend/app/core/rate_limiter.py` (`InMemoryRateLimiter`) and `backend/app/core/dev_clock.py` use process-local memory. With multiple Uvicorn workers (`--workers 4`), per-IP rate limiting operates independently per worker process unless moved to Redis, and `X-Forwarded-For` is not inspected by `rate_limiter.py` (it reads `request.client.host`).

---

## 2. Production Prerequisites

- **OS / Runtime:** Linux or Windows Server with Python `3.12+` and Node.js `20+` (`24.x` observed in dev).
- **Database:** MySQL `8.0+` (`InnoDB`, `utf8mb4`, `utf8mb4_unicode_ci`).
- **Reverse Proxy:** Nginx or Caddy with TLS certificate (HTTPS required when `COOKIE_SECURE=true`).
- **Baseline References:** See `backend/.env.production.example`, `.env.production.example`, and `backend/DEPLOYMENT.md`.

---

## 3. MySQL 8.0 Provisioning

Execute as a privileged MySQL administrator:

```sql
CREATE DATABASE decanddash
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

CREATE USER 'decdash_app'@'localhost'
  IDENTIFIED BY '<REPLACE_WITH_STRONG_PASSWORD>';

GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX, REFERENCES
  ON decanddash.* TO 'decdash_app'@'localhost';

FLUSH PRIVILEGES;
```

*(Note: Granting `CREATE, ALTER, INDEX, REFERENCES` allows Alembic migrations to execute; optionally use a separate migration role in hardened environments.)*

---

## 4. Environment Configuration (`backend/.env` & `.env.production`)

Copy `backend/.env.production.example` to `backend/.env` on the production server:

```env
ENVIRONMENT=production
DATABASE_URL=mysql+pymysql://decdash_app:<URL_ENCODED_PASSWORD>@127.0.0.1:3306/decanddash?charset=utf8mb4
JWT_SECRET_KEY=<64_CHAR_RANDOM_ACCESS_SECRET>
JWT_REFRESH_SECRET_KEY=<DIFFERENT_64_CHAR_RANDOM_REFRESH_SECRET>
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=14
REMEMBER_ME_REFRESH_DAYS=30
FRONTEND_ORIGINS=https://your-domain.example.com
TIMEZONE=Asia/Kolkata
COOKIE_SECURE=true
COOKIE_SAMESITE=lax
ENABLE_DEV_CLOCK_OVERRIDE=false
ENABLE_DEMO_LOGIN=false
```

Important `Settings` behavior (`backend/app/core/config.py`):
- When `ENVIRONMENT=production`, `allow_dev_clock_override` and `allow_demo_login` always evaluate to `False`.
- Never reuse repository default secret placeholders in production; rotate both `JWT_SECRET_KEY` and `JWT_REFRESH_SECRET_KEY` independently using `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
- For the frontend build (`.env.production`), set `VITE_API_BASE_URL=/api/v1` when serving SPA and API behind the same reverse proxy origin, or the full HTTPS API base URL if hosted separately (updating `FRONTEND_ORIGINS` accordingly).

---

## 5. Build, Migrate & Bootstrap Sequence

```bash
# 1. Backend virtualenv & dependencies
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# 2. Verify MySQL connection & apply Alembic schema migrations
python scripts/check_db.py
alembic upgrade head
alembic current  # Expect: 20261128_0005 (head)

# 3. Provision administrator account cleanly (never hardcode credentials)
python -m scripts.create_super_admin \
  --name "Event Administrator" \
  --email "admin@your-domain.example.com" \
  --title "Event Administrator" \
  --department "AIT"

# 4. Seed 8 badge definitions (if DB is empty of achievement_definitions)
# Verify competition_settings, scoring_configs (v1), and achievement_definitions exist before opening registration.

# 5. Build Frontend Static Bundle
cd ..
npm ci
npm run build
```

---

## 6. Service Startup & Reverse Proxy Setup

Start FastAPI via Uvicorn bound to loopback behind Nginx/Caddy:

```bash
cd backend
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 4 --proxy-headers
```

Example Nginx virtual host rules:
- Serve `dist/` with SPA fallback (`try_files $uri $uri/ /index.html;`) so client routes (`/admin/*`, `/dashboard`, etc.) resolve correctly on reload.
- Proxy `/api/` (and optionally disable `/docs`, `/redoc`, `/openapi.json` externally if desired) to `http://127.0.0.1:8000` with `Host`, `X-Real-IP`, `X-Forwarded-For`, and `X-Forwarded-Proto` headers.
- Verify health endpoint immediately after startup:
  ```bash
  curl -fsS https://your-domain.example.com/api/v1/health
  # Expect HTTP 200: {"status":"ok","environment":"production","database":"connected","timezone":"Asia/Kolkata",...}
  ```

---

## 7. Backup, Recovery & Rollback Plan

### Backup
Schedule daily logical backups with InnoDB transactional consistency:
```bash
mysqldump --single-transaction --routines --triggers -u decdash_app -p decanddash > decanddash_$(date +%F).sql
```
Take an immediate pre-deployment backup before every `alembic upgrade head` or competition date adjustment.

### Recovery & Rollback
1. **Application Rollback:** Revert git/release artifact to previous version, run `npm run build` / restart Uvicorn, and if a migration was applied that must be undone, restore from the pre-deploy `mysqldump` snapshot (or run `alembic downgrade <target_rev>` only if backward-compatible).
2. **Session Compromise Recovery:** Rotate `JWT_SECRET_KEY` and `JWT_REFRESH_SECRET_KEY` and restart Uvicorn; revoke suspicious rows in `auth_sessions`.
3. **Database Restoration:** Restore `mysql -u decanddash_app -p decanddash < decanddash_<date>.sql` during maintenance mode.

---

## 8. Pre-Deployment Verification Checklist

- [ ] `backend/.env` exists with `ENVIRONMENT=production`, MySQL `DATABASE_URL`, `COOKIE_SECURE=true`, HTTPS `FRONTEND_ORIGINS`, and newly generated random `JWT_SECRET_KEY` / `JWT_REFRESH_SECRET_KEY`.
- [ ] `python backend/scripts/check_db.py` succeeds against the live MySQL 8.0 instance.
- [ ] `alembic upgrade head` completes cleanly to `20261128_0005` and `achievement_definitions` (8 badges), `competition_settings`, active `scoring_configs`, and the Admin user exist.
- [ ] Competition dates & duration check: avoid extending active submissions past Day `30` until the remaining `<= 30` / `<= 31` check constraints are migrated (see `docs/KNOWN_ISSUES.md`).
- [ ] Verify manual `GET /api/v1/student/point-transactions` behavior before issuing manual point adjustments (see `docs/KNOWN_ISSUES.md` issue #2).
- [ ] Smoke-test Student login/submission and Admin login/problem creation/review over HTTPS via reverse proxy.
- [ ] Verify `/api/v1/health` returns `"status": "ok"` and `"database": "connected"` in production monitoring.
