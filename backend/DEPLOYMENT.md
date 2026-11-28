# Dec&Dash — Production Deployment Guide

## 1. Prerequisites
- **Python 3.12+**
- **MySQL 8.0+** (`utf8mb4` character set)
- **Node.js 20+** (for building the React frontend)
- **Reverse Proxy** (Nginx or Caddy with TLS/HTTPS)

## 2. MySQL 8.0 Database Setup
```sql
CREATE DATABASE decanddash CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'decdash_app'@'localhost' IDENTIFIED BY 'REPLACE_WITH_STRONG_PASSWORD';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX, REFERENCES ON decanddash.* TO 'decdash_app'@'localhost';
FLUSH PRIVILEGES;
```

## 3. Backend Environment & Migrations
```bash
cd backend
cp .env.production.example .env
# Edit .env with real DATABASE_URL, FRONTEND_ORIGINS, and generated JWT secrets:
# python -c "import secrets; print(secrets.token_urlsafe(48))"

python -m venv .venv
source .venv/bin/activate  # Windows: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Apply database migrations
alembic upgrade head

# Create initial Super Admin account (interactive / env-based)
python -m scripts.create_super_admin
```

## 4. Run Backend Service
```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 4 --proxy-headers
```
Verify health endpoint:
```bash
curl -fsS http://127.0.0.1:8000/api/v1/health
```

## 5. Build Frontend
```bash
# From repository root
npm ci
npm run build
```
Serve `dist/` via Nginx/Caddy with SPA fallback (`try_files $uri $uri/ /index.html;`) and proxy `/api/` to `http://127.0.0.1:8000`.

## 6. Security & Operations Checklist
- `ENVIRONMENT=production` (disables dev clock override and demo login)
- `COOKIE_SECURE=true` over HTTPS
- Separate `JWT_SECRET_KEY` and `JWT_REFRESH_SECRET_KEY`
- Restrict `FRONTEND_ORIGINS` to the exact production HTTPS domain
- Schedule daily MySQL backups (`mysqldump --single-transaction decanddash > backup_$(date +%F).sql`)
- Monitor `GET /api/v1/health` (`status == "ok"` and `database == "connected"`)
