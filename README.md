# Dec&Dash

> **30 Days. 30 Problems. Endless Progress.**
> Full-stack LeetCode daily coding competition platform built with **React 19 + Vite 8 + Tailwind CSS 4** and **FastAPI + SQLAlchemy 2.x + Alembic** (targeting MySQL 8.0 in production; currently running SQLite in local dev).

---

## Architecture & Key Capabilities

- **Two Isolated Portals:** Separate Student Portal (`/dashboard`, `/today`, `/calendar`, `/problems`, `/leaderboard`, `/achievements`, `/profile`, `/rules`) and Admin Console (`/admin/*`), enforced with cryptographically separated JWT signing keys, audiences, `HttpOnly` refresh cookies, and isolated frontend token storage (`decdash_student_tokens_v1` vs `decdash_admin_tokens_v1`).
- **Authoritative Server Time (`Asia/Kolkata`):** UTC-backed database storage converted consistently to competition timezone for daily problem unlocks, confidentiality masking of future problems, and countdown windows.
- **Automated Ledger-Backed Scoring Engine:** Versioned `scoring_configs`, idempotent append-only `point_transactions`, time-bonus evaluation using original `submitted_at`, daily login credits, streak milestones, achievements, and compensating recalculation entries.
- **Admin Governance & Bulk Excel Operations:** Two-phase `.xlsx` problem import (preview + transactional commit), submission verification queue (accept/reject), manual point adjustments, competition date change impact preview, announcements -> student notifications, leaderboard freezing, and immutable audit logs.

---

## Quick Start (Windows Local Dev)

```powershell
# 1. Start FastAPI Backend (port 8000, using active SQLite dev DB)
cd backend
$env:DATABASE_URL = "sqlite:///./decanddash_dev.db"
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000

# 2. In a second terminal at repo root: Start Vite Frontend (port 5173)
npm install
npm run dev -- --host 127.0.0.1 --port 5173
```

- **Student Portal:** `http://127.0.0.1:5173/login`
- **Admin Console:** `http://127.0.0.1:5173/admin/login`
- **Swagger / OpenAPI:** `http://127.0.0.1:8000/docs`

---

## Technical Documentation Index

| Document | Contents |
|---|---|
| [Project Handover Report](docs/PROJECT_HANDOVER.md) | Master 17-part technical reference covering every subsystem, workflow, verification run, and roadmap |
| [System Architecture](docs/ARCHITECTURE.md) | Component structure, portal isolation, JWT/refresh rotation, scoring flow & Mermaid diagrams |
| [Database Reference](docs/DATABASE_REFERENCE.md) | All 18 ORM tables + `alembic_version`, columns, constraints, indexes, 5 Alembic migrations & ER diagram |
| [API Reference](docs/API_REFERENCE.md) | Complete catalog of all 77 OpenAPI endpoints, schemas, frontend callers & contract mismatches |
| [Developer Setup](docs/DEVELOPER_SETUP.md) | Windows setup, `.env` configuration, MySQL/SQLite migrations, admin provisioning & test commands |
| [Deployment Guide](docs/DEPLOYMENT_GUIDE.md) | Production Nginx/Caddy + Uvicorn + MySQL 8.0 deployment, backups, rollback & readiness checklist |
| [Known Issues & Tech Debt](docs/KNOWN_ISSUES.md) | Verified bugs, schema mismatches, dead legacy files & security/scaling caveats |
| [Feature Status](docs/FEATURE_STATUS.md) | Module-by-module implementation status and latest verified check results |
| [Changelog](docs/CHANGELOG.md) | Factual git commit history and working tree summary |

*(Additional pre-existing backend references remain in `backend/README.md`, `backend/DEPLOYMENT.md`, and `PROJECT_PROGRESS.md`.)*

---

## Current Verification Snapshot (`2026-11-29`)

- **Backend Tests (`pytest`):** `92 passed, 0 failed, 0 skipped` (isolated SQLite DBs migrated via Alembic; live MySQL 8.0 not yet tested locally without `backend/.env`).
- **Alembic Offline MySQL DDL (`alembic upgrade head --sql`):** Exited `0` (revision `20261128_0005`).
- **Frontend Lint (`npm run lint`):** `0 errors, 13 warnings` (`oxlint`, 94 files).
- **Frontend Build (`npm run build`):** Built cleanly in `2.40s` (`dist/assets/index-*.js` chunk warning at `552.51 kB`).
