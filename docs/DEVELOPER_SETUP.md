# Dec&Dash — Developer Setup & Operations Guide (Windows)

This guide explains how to set up, run, migrate, test, and maintain the existing **Dec&Dash** workspace on Windows without overwriting existing development data.

---

## 1. Prerequisites

| Tool | Observed Workspace Version | Notes |
|---|---|---|
| **Python** | `3.12.10` | Virtual environment at `backend/.venv` |
| **Node.js / npm** | `Node v24.12.0` / `npm 11.6.2` | Root React + Vite frontend (`package.json`) |
| **MySQL Server** | `8.0+` (optional for SQLite local dev; required for production) | `utf8mb4` / `utf8mb4_unicode_ci` |
| **Git** | Standard Git CLI | Repository root: `c:\Raviram\Projects - IT\Dec&Dash` |

---

## 2. Environment Configuration

### 2.1 Backend Environment (`backend/.env`)
Create `backend/.env` from `backend/.env.example`:

```powershell
Copy-Item backend\.env.example backend\.env
```

Key environment variables parsed by `backend/app/core/config.py`:

| Variable | Description | Example / Default Behavior |
|---|---|---|
| `ENVIRONMENT` | `development` \| `test` \| `production` | `development` |
| `DATABASE_URL` | SQLAlchemy DB connection URL | Default in code points to local MySQL (`mysql+pymysql://...`), or use `sqlite:///./decanddash_dev.db` for local SQLite |
| `JWT_SECRET_KEY` | Access JWT signing secret (HS256 key derivation) | Generate with `secrets.token_urlsafe(48)`; **never** reuse default in non-local envs |
| `JWT_REFRESH_SECRET_KEY` | Refresh token HMAC-SHA256 secret | Separate `secrets.token_urlsafe(48)` secret |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Short-lived access JWT lifetime | `30` |
| `REFRESH_TOKEN_EXPIRE_DAYS` | Standard refresh token lifetime | `14` |
| `REMEMBER_ME_REFRESH_DAYS` | Extended refresh lifetime (`remember=true`) | `30` |
| `FRONTEND_ORIGINS` | Comma-separated CORS allowed origins | `http://127.0.0.1:5173,http://localhost:5173` |
| `TIMEZONE` | Authoritative competition timezone | `Asia/Kolkata` |
| `COOKIE_SECURE` | HTTPS-only cookies (`false` locally, `true` in prod) | `false` |
| `COOKIE_SAMESITE` | Cookie SameSite policy | `lax` |
| `ENABLE_DEV_CLOCK_OVERRIDE` | Dev clock override flag (auto-disabled in `production`) | `true` |
| `ENABLE_DEMO_LOGIN` | Demo login helper flag (auto-disabled in `production`) | `true` |

Generate strong random secrets:
```powershell
.\backend\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
```

### 2.2 Frontend Environment (Optional)
- In local development (`npm run dev`), `vite.config.js` automatically proxies `/api/*` to `http://127.0.0.1:8000`.
- For custom API hosts or production builds, copy `.env.production.example` and configure `VITE_API_BASE_URL` (defaults to `/api/v1` in `src/services/apiClient.js`).

---

## 3. Dependency Installation

### Backend (`backend/`)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\pip.exe install -r requirements.txt
```

### Frontend (Repository Root)
```powershell
npm install
```

---

## 4. Database Setup & Migrations

### Option A: Active Local SQLite Development Database
If `backend/.env` is omitted, you can point `DATABASE_URL` to SQLite (`backend/decanddash_dev.db` already exists in the repo):

```powershell
cd backend
$env:DATABASE_URL = "sqlite:///./decanddash_dev.db"
.\.venv\Scripts\alembic.exe -c alembic.ini current
```

To initialize a fresh SQLite DB:
```powershell
$env:DATABASE_URL = "sqlite:///./decanddash_fresh.db"
.\.venv\Scripts\alembic.exe -c alembic.ini upgrade head
```

### Option B: MySQL 8.0 Local Setup
1. Provision MySQL schema and user:
   ```sql
   CREATE DATABASE IF NOT EXISTS decanddash
     CHARACTER SET utf8mb4
     COLLATE utf8mb4_unicode_ci;
   CREATE USER IF NOT EXISTS 'decdash_dev'@'127.0.0.1' IDENTIFIED BY '<YOUR_LOCAL_DB_PASSWORD>';
   GRANT ALL PRIVILEGES ON decanddash.* TO 'decdash_dev'@'127.0.0.1';
   FLUSH PRIVILEGES;
   ```
2. Set `DATABASE_URL=mysql+pymysql://decdash_dev:<URL_ENCODED_PASSWORD>@127.0.0.1:3306/decanddash?charset=utf8mb4` in `backend/.env`.
3. Verify connectivity and apply migrations:
   ```powershell
   cd backend
   .\.venv\Scripts\python.exe scripts\check_db.py
   .\.venv\Scripts\alembic.exe -c alembic.ini upgrade head
   ```

---

## 5. Admin Provisioning, Credential Management & Seeding

> **Security Rule:** Do **not** commit credentials or store real passwords in repository files.

- **Create an Admin Account Securely (`backend/scripts/create_super_admin.py`):**
  Reads `SUPER_ADMIN_PASSWORD` from environment or prompts interactively (`getpass`, minimum 10 chars, Argon2id hashed):
  ```powershell
  cd backend
  .\.venv\Scripts\python.exe scripts\create_super_admin.py --name "Lead Organizer" --email "admin@example.com"
  ```
- **Clean Reset & Single-Admin Bootstrap (`backend/scripts/reset_clean_production_db.py`):**
  Explicit CLI (`--confirm` required) that clears operational tables and bootstraps competition settings, scoring v1, and one `super_admin` record using `DECDASH_ADMIN_EMAIL` and `DECDASH_ADMIN_PASSWORD`. Always explicitly export `DECDASH_ADMIN_EMAIL` and `DECDASH_ADMIN_PASSWORD` before running so fallback values are never used. *(Note: This script does not seed `achievement_definitions`; ensure achievement definitions exist if resetting an empty DB.)*
- **Development Seed (`backend/scripts/seed_dev.py` & `backend/scripts/reset_dev_db.py`):**
  Blocked automatically when `ENVIRONMENT=production`. Reads `DEV_STUDENT_PASSWORD` / `--demo-student-password` (or generates random tokens if omitted).
- **Password Rotation:** No HTTP password-change endpoint exists yet. Rotate an admin password cleanly via Python script using `app.core.security.hash_password(...)` and revoke all `auth_sessions` rows for that admin.

---

## 6. Running Servers, Tests, Linter & Build

### Start Backend API Server (Port `8000`)
```powershell
cd backend
$env:DATABASE_URL = "sqlite:///./decanddash_dev.db"
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
```
- API Docs: `http://127.0.0.1:8000/docs`
- Health Check: `http://127.0.0.1:8000/api/v1/health`

### Start Frontend Dev Server (Port `5173`)
```powershell
npm run dev -- --host 127.0.0.1 --port 5173
```
- Student Portal: `http://127.0.0.1:5173/login`
- Admin Console: `http://127.0.0.1:5173/admin/login`

### Quality Checks & Test Commands
```powershell
# Backend Python bytecode check
.\backend\.venv\Scripts\python.exe -m compileall -q backend\app backend\scripts backend\alembic

# Backend Pytest suite (runs in isolation on temp SQLite DBs migrated via Alembic)
.\backend\.venv\Scripts\python.exe -m pytest -v backend\tests

# Alembic offline MySQL DDL verification
cd backend && .\.venv\Scripts\alembic.exe -c alembic.ini upgrade head --sql

# Frontend lint & production bundle
npm run lint
npm run build
```
