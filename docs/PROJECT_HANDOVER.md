# Dec&Dash — Master Technical Handover Report

**Prepared:** `2026-11-29` | **Repository HEAD:** `256d07b` (`Version 1 completed`) | **Workspace:** `c:\Raviram\Projects - IT\Dec&Dash`

---

## Part 1 — Executive Summary

**Dec&Dash** is a full-stack daily coding challenge platform built for institutional LeetCode competitions (branded around SVCE / AIT, tagline *"30 Days. 30 Problems. Endless Progress."*). It separates **Student** participation from **Administrator** event governance across two frontend SPAs served out of one React application, communicating over HTTPS/HTTP JSON with a FastAPI REST API (`77` operations across `64` paths) backed by SQLAlchemy 2.x and Alembic migrations targeting **MySQL 8.0+** (and actively running on **SQLite** in local development).

At the current handover snapshot:
- **Core backend mechanics** (Argon2id auth, context-bound JWTs, refresh token family rotation, IST competition clock, future-challenge masking, submission queue accept/reject, immutable `point_transactions` ledger, versioned `scoring_configs`, Excel bulk upload, and audit logging) are implemented and covered by **`92` passing Pytest tests** on Alembic-migrated SQLite databases.
- **Several integration mismatches, frontend runtime bugs, and partial `30`-day DB constraint remnants** exist and are cataloged in [KNOWN_ISSUES.md](KNOWN_ISSUES.md) and Part 14 below.
- **Production MySQL 8.0 runtime connectivity** has **not** been tested locally yet (`backend/.env` is not present); only offline MySQL DDL compilation (`alembic upgrade head --sql`) has been verified.

---

## Part 2 — Satellite Documentation Map

| Document | Focus |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | React portal split, context hydration, FastAPI request pipeline, JWT/session design & sequence diagram |
| [DATABASE_REFERENCE.md](DATABASE_REFERENCE.md) | Full column/constraint/index specification for all 19 tables, 5 Alembic migrations, ER diagram & dev DB counts |
| [API_REFERENCE.md](API_REFERENCE.md) | All 77 OpenAPI operations + health check, security schemes, frontend callers, unmounted routes & mismatches |
| [DEVELOPER_SETUP.md](DEVELOPER_SETUP.md) | Windows Python/Node setup, `.env` variables, SQLite vs MySQL commands, admin CLI tools & tests |
| [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) | Production topology, MySQL provisioning, Nginx/Caddy + Uvicorn workers, backups, rollback & readiness checklist |
| [KNOWN_ISSUES.md](KNOWN_ISSUES.md) | Severity-ranked catalog (`KI-001`..`KI-016` + debt) with exact file paths, line numbers & remediation guidance |
| [FEATURE_STATUS.md](FEATURE_STATUS.md) | Feature completeness matrix & exact latest test/lint/build command results |
| [CHANGELOG.md](CHANGELOG.md) | Grounded git history (`10d1b4c`, `edc932c`, `256d07b`) and working tree status |

---

## Part 3 — High-Level System Architecture

```mermaid
flowchart TD
    B["Browser (Port 5173 in Dev / 443 in Prod)"] --> SPA["React 19 + Vite 8 SPA (src/App.jsx)"]
    SPA --> SP["Student Portal (/dashboard, /today, /calendar, /problems, /leaderboard, /achievements, /profile, /rules)"]
    SPA --> AP["Admin Console (/admin/*)"]
    SP --> APIC["src/services/apiClient.js (Dual Scopes + Refresh Lock)"]
    AP --> APIC
    APIC -->|"/api/v1/* via Vite Proxy or Nginx"| FAST["FastAPI 0.165 (backend/app/main.py)"]
    FAST --> AUTH["JWT + Argon2id + Refresh Rotation (security.py, token_service.py)"]
    FAST --> SVC["Domain Services (16 modules in backend/app/services/)"]
    SVC --> CLK["Server Clock & TZ Engine (time_ist.py -> Asia/Kolkata)"]
    SVC --> DB[("SQLAlchemy 2.x -> SQLite Dev / MySQL 8.0 Prod")]
```

---

## Part 4 — Technology Stack & Package Versions

- **Frontend (`package.json`):** React `^19.3.1`, React Router DOM `^7.18.7`, Vite `^8.4.0`, Tailwind CSS `^4.3.5` (`@tailwindcss/vite`), Framer Motion `^14.14.0`, Lucide React `^1.82.0`, Sonner `^2.0.8`, Canvas Confetti `^1.9.4`, Oxlint `^1.94.0` (verified on **Node `v24.12.0`**, **npm `11.6.2`**).
- **Backend (`backend/.venv`, Python `3.12.10`):** FastAPI `0.165.0`, Starlette `1.10.0`, SQLAlchemy `2.1.9`, Alembic `1.20.1`, Pydantic `2.14.4`, Pydantic Settings `2.16.3`, PyMySQL `1.2.4`, Cryptography, `argon2-cffi 25.1.0`, `PyJWT 2.15.1`, `openpyxl 3.1.5`, `python-multipart 0.0.34`, `email-validator 2.4.0`, `tzdata 2026.6`, Uvicorn `0.54.0`, Pytest `9.2.0`, HTTPX `0.29.0`.

---

## Part 5 — Repository Structure Overview

- **`src/`** — React frontend:
  - `src/pages/` — 11 student pages + `NotFound.jsx`
  - `src/components/` — Organized into `achievements/`, `calendar/`, `challenges/`, `common/`, `dashboard/`, `layout/`, `leaderboard/`, `navigation/`, `notifications/`
  - `src/context/` — `AuthContext.jsx`, `ChallengeContext.jsx`, `NotificationContext.jsx`
  - `src/services/` — Live `apiClient.js`, `authService.js`, plus 3 dead legacy mock services
  - `src/admin/` — Isolated admin portal (`auth/`, `components/` including `ExcelBulkUploadModal.jsx`, `context/AdminDataContext.jsx`, `layouts/AdminLayout.jsx`, `pages/`, and dead `services/adminService.js`)
  - `src/utils/` — Date, permission, storage, scoring, calendar status, and submission helpers
  - `src/data/` & `src/serverMock/` — Legacy mock files (`mockAchievements.js` is still imported by `ChallengeContext.jsx`; the rest are dead)
- **`backend/`** — Python backend:
  - `app/main.py` — FastAPI app factory, CORS, global error handlers, `/api/v1/health`
  - `app/core/` — `config.py`, `dependencies.py`, `dev_clock.py`, `rate_limiter.py`, `rbac.py`, `security.py`, `time_ist.py`
  - `app/db/` — `base.py`, `session.py`, `types.py`, `validators.py`, `seed.py`, `seed_data.py`
  - `app/models/` — 17 ORM model files defining 18 tables
  - `app/schemas/` — 8 Pydantic v2 request/response schema modules + `common.py`
  - `app/api/v1/` — `router.py` + 17 endpoint files (16 mounted, `admin_dev_clock.py` unmounted)
  - `app/services/` — 16 service modules encapsulating business rules and transactional ledger writes
  - `alembic/versions/` — 5 sequential schema migrations (`20261128_0001`..`0005`)
  - `scripts/` — `check_db.py`, `create_super_admin.py`, `reset_clean_production_db.py`, `reset_dev_db.py`, `seed_dev.py`
  - `tests/` — 18 Pytest test modules + `conftest.py` (`92` passing tests)
  - Runtime artifacts in repo: `backend/decanddash_dev.db`, `backend/decanddash_dev.db.bak`, `backend/decanddash_dev_backup_20261128_182206.db`

---

## Part 6 — Authentication, Authorization & Security Audit

1. **Dual-Portal Token Separation:** Student (`aud="decanddash-student"`) and Admin (`aud="decanddash-admin"`) access JWTs use distinct HMAC-derived signing keys from `JWT_SECRET_KEY`, checked alongside `acct` claims and `auth_sessions` active-family lookups (`backend/app/core/dependencies.py`).
2. **Refresh Rotation & Reuse Detection:** Every `/auth/{student|admin}/refresh` rotates the opaque refresh row (`rotated_at`) under its `family_id`. Replaying a previously rotated token immediately revokes all rows in that `family_id` (`token_service.py`).
3. **Password Hashing & Input Hygiene:** Passwords use Argon2id (`argon2-cffi`), `422` validation handlers strip raw input values so secrets are never echoed back, and login endpoints return generic `401` errors.
4. **Rate Limiting Caveat:** `InMemoryRateLimiter` (`25 req/60s` per scope + `request.client.host`) protects `/auth/student/register`, `/auth/student/login`, and `/auth/admin/login`, but is process-local and ignores proxy `X-Forwarded-For` headers.
5. **Single-Admin Policy vs Legacy Multi-Role RBAC (`KI-006`):** Although clean production usage relies on one admin account (`reset_clean_production_db.py` creates one `super_admin` record), `admins.role IN ('super_admin', 'admin')`, `rbac.py` permission sets, `/auth/admin/rbac/*` test endpoints, and frontend `src/utils/permissions.js` still remain in the codebase. Additionally, `adminAuthService.js` fails to copy top-level `res.data.permissions` into the hydrated admin object (`KI-005`).
6. **Script Secret Hygiene (`KI-015`):** `backend/scripts/reset_clean_production_db.py:160-161` still contains a non-empty fallback password literal when `DECDASH_ADMIN_PASSWORD` is unset. Always set `DECDASH_ADMIN_EMAIL` and `DECDASH_ADMIN_PASSWORD` explicitly (or use `create_super_admin.py`). `backend/app/core/config.py` also contains non-production default JWT placeholder values when `.env` is absent — override both `JWT_SECRET_KEY` and `JWT_REFRESH_SECRET_KEY` outside local dev.

---

## Part 7 — Competition Lifecycle & Authoritative Time Engine

- **Server Time Authority (`backend/app/core/time_ist.py`):** All timestamps persist in UTC (`UTCDateTime`) and convert to `CompetitionSettings.timezone` (default `Asia/Kolkata`).
- **Dynamic Duration Formula:** `total_days = (end_date - start_date).days + 1`, supporting arbitrary date ranges in `CompetitionSettings`, subject to DB check constraint limits noted in `KI-001`.
- **Event Status & Day States:** `compute_competition_context` derives `upcoming`, `active`, or `completed` status alongside daily open/close countdowns using exclusive upper boundary (`target_date + 1 day 00:00:00` when `submission_window_end == 23:59:59`).
- **Future Problem Confidentiality:** `student_competition.py` / `competition_service.py` mask challenges beyond `visible_max_day` (`0` when upcoming, `current_day` when active, `total_days` when completed) and hide unpublished `draft` challenges.

---

## Part 8 — Automated Scoring Engine & Ledger Architecture

1. **Append-Only Idempotent Ledger (`point_transactions`):** Every awarded credit carries a unique `idempotency_key` so retries never duplicate points.
2. **Dynamic Components:**
   - **Difficulty Points:** Resolved from active `scoring_configs` (`easy_points`, `medium_points`, `hard_points`) upon admin acceptance.
   - **IST Time Bonus:** Evaluated strictly from original server-recorded `submission.submitted_at` against `time_bonus_intervals_json` (24-hour contiguous slot validation in `validators.py`), never from admin review time.
   - **Daily Login Reward:** `POST /api/v1/student/daily-login` awards `active_cfg.login_points` once per active IST competition day via savepoint-guarded `uq_daily_logins_student_day` and returns `awarded_points` dynamically to the frontend notification banner.
   - **Streak Milestones & Optional Completion Bonus:** `streak_milestone_awards` grants one-time milestone credits per tier; `completion_bonus` awards only when `completion_bonus_enabled` is `True` and `solved_count >= ctx.total_days`.
3. **Retroactive Recalculation:** `POST /admin/scoring-config/recalculate` compares historical accepted transactions and daily logins against the currently active `ScoringConfig` and posts compensating `correction` ledger entries without mutating past records.
4. **Known Ledger/UI Gaps:** `GET /student/point-transactions` throws `500` if a student has a manual adjustment (`scoring_config_version=None`, `KI-002`); `TimeBonusIndicator.jsx`, `DailyQuestCard.jsx`, and `TodaysQuest.jsx` have preview calculation bugs (`KI-008`).

---

## Part 9 — Challenge Schedule & Excel Bulk Upload

- Admins can create, edit, delete future slots, or override published/past problems via `/admin/problems`.
- **Two-Phase Excel Bulk Import (`admin_excel_service.py` + `ExcelBulkUploadModal.jsx`):**
  1. Download template (`GET /admin/challenges/excel-template`).
  2. Upload `.xlsx` to `POST /admin/challenges/bulk-upload/preview` to validate problem URLs (`https://leetcode.com/problems/<slug>/`), difficulties, dates against `CompetitionSettings`, duplicate rows, and conflicts against existing scheduled days.
  3. Commit via `POST /admin/challenges/bulk-upload/commit` choosing `conflict_mode` (`cancel`, `skip_conflicts`, or `replace_future` — past/today slots are protected from silent overwrite) and optional `skip_invalid_rows`.
  4. Audit logged cleanly. *(Caveat `KI-013`: imported rows default `leetcode_number = row.competition_day`.)*

---

## Part 10 — Leaderboard, Tie-Breaking & Freeze Mechanics

Rankings are derived deterministically in `leaderboard_service.py`:
1. `total_points` DESC
2. `solved_count` DESC
3. `time_bonus_points` DESC
4. `longest_streak` DESC
5. `earliest_accepted_at` ASC
6. `name.lower()` ASC, `student_id` ASC

When `POST /admin/leaderboard/freeze` runs, `competition_settings.leaderboard_frozen` toggles `True` and writes `LeaderboardSnapshot` rows (`is_final=True`). *(Caveat `KI-004`: `get_paginated_leaderboard` currently still computes live rather than reading stored `LeaderboardSnapshot` rows when frozen.)*

---

## Part 11 — Notifications, Announcements & Activity Feed

- Publishing an announcement (`POST /admin/announcements/{id}/publish`) fans out `notifications` rows idempotently (`uq_notifications_student_announcement`) to all active students (`notification_service.py`).
- Accepting or rejecting a submission inserts a student `Notification` and `StudentActivity` row inside the review transaction.
- **Gap:** Admins do not yet have a 1-to-1 inbox/messages view (`Announcements.jsx` handles broadcasts only, and its `createdBy`/`scheduledFor`/`archive` wiring is incomplete — see `KI-012`).

---

## Part 12 — Database Layer Summary & Migration State

- **`18` ORM tables + `alembic_version`** (`19` total); see [DATABASE_REFERENCE.md](DATABASE_REFERENCE.md) for full column lists, foreign keys (`RESTRICT` / `SET NULL` / `CASCADE`), unique constraints, indexes, and check constraints.
- **Current Alembic Head:** `20261128_0005` (`dynamic_challenge_day_range`).
- **Active Local Data (`backend/decanddash_dev.db`):** Pre-populated dev SQLite DB with `1` admin, `3` students, `12` challenges, `2` scoring configs (v2 active), `3` submissions, `11` point transactions, `1` manual adjustment, and `17` audit logs.

---

## Part 13 — Runtime Verification Summary (`2026-11-29`)

| Area | Latest Observed Verification Result |
|---|---|
| **Backend Pytest Suite** | `92 passed, 0 failed, 0 skipped` in `49.95s` (isolated Alembic SQLite DBs) |
| **Backend Syntax Compile** | `compileall` exited `0` (`backend/app`, `scripts`, `alembic`) |
| **Alembic SQLite Current** | `20261128_0005 (head)` on `backend/decanddash_dev.db` |
| **Alembic MySQL DDL (`--sql`)** | Exited `0` (`MySQLImpl`) |
| **Live MySQL 8.0 Check** | **Not verified** (`backend/.env` absent; `check_db.py` fails without credentials) |
| **Frontend Oxlint** | `0 errors, 13 warnings` across `94` files |
| **Frontend Vite Build** | Succeeded in `2.40s` (`dist/assets/index-*.js` = `552.51 kB`) |
| **Running Local Dev Servers** | FastAPI Uvicorn on `127.0.0.1:8000` (SQLite) & Vite on `127.0.0.1:5173` |

---

## Part 14 — Critical Risks & Immediate Fix Priorities

Before live production rollout or extending competition length past 30 days, address these items documented in [KNOWN_ISSUES.md](KNOWN_ISSUES.md):
1. **`KI-001` (Critical):** Add migration `0006` raising `<= 30` / `<= 31` check constraints on `submissions`, `daily_logins`, `point_transactions`, and `leaderboard_snapshots` to `<= 366`.
2. **`KI-002` (Critical):** Make `StudentPointTransactionItem.scoring_config_version` nullable (`int | None = None`) so manual point adjustments do not break `GET /api/v1/student/point-transactions` (`500`).
3. **`KI-003` (High):** Provision `backend/.env` with MySQL 8.0 credentials, apply `alembic upgrade head`, and validate E2E tests against live MySQL.
4. **`KI-004` / `KI-009` / `KI-010` (High/Med):** Serve `LeaderboardSnapshot` when frozen, remove dead `"Reset Demo Progress"` (`resetDemoAll`) and `setBackendDevClock(null)` UI calls, and remove synthetic chart baseline offsets in `AdminDashboard.jsx`.
5. **`KI-005` / `KI-007` / `KI-008` / `KI-012`:** Fix `TimeBonusIndicator` (`targetDay = 1`), `TodaysQuest`/`DailyQuestCard` scoringConfig arguments, `Achievements.jsx` `progressCurrent`, full pagination handling, and DTO/UI field alignments (`ProblemManagement`, `Announcements`, `PointAdjustments`, `StudentManagement`, `LeaderboardManagement`, `adminAuthService`).

---

## Part 15 — Security & Configuration Hygiene for Handover

- Keep `backend/.env` and any secrets **out of Git** (only `.env.example` and `.env.production.example` are tracked).
- Replace fallback defaults in `backend/scripts/reset_clean_production_db.py` (`DECDASH_ADMIN_PASSWORD`) and ensure `JWT_SECRET_KEY` / `JWT_REFRESH_SECRET_KEY` are randomly generated per environment.
- Ensure `ENVIRONMENT=production` and `COOKIE_SECURE=true` are set behind HTTPS before opening student registration.

---

## Part 16 — Developer Onboarding & Continuation Guide

- **Adding a Backend Feature:** Define SQLAlchemy model changes -> generate/author Alembic revision (`backend/alembic/versions/`) -> add Pydantic schemas (`backend/app/schemas/`) -> implement transactional service logic (`backend/app/services/`) -> expose route (`backend/app/api/v1/endpoints/` + `router.py`) -> add isolated Pytest coverage (`backend/tests/`).
- **Adding a Frontend Feature:** Update context mapping (`ChallengeContext.jsx` or `AdminDataContext.jsx`) via `apiRequest` (`src/services/apiClient.js`) -> update page/component UI without hardcoding season day counts (`30`) or static dates (`December 2026`) -> run `npm run lint` and `npm run build`.
- **Safe Cleanup Opportunity:** Once verified, deleting the 14 unreachable mock/service files listed in `KNOWN_ISSUES.md` Section 4 will eliminate dead localStorage code and reduce developer confusion.

---

## Part 17 — Final Handover Sign-Off Table

| Subsystem | Code State | Tests / Build Evidence | Production Readiness |
|---|---|---|---|
| **Backend Core & Auth** | Complete (`auth_student`, `auth_admin`, JWT, `auth_sessions`) | Verified in `pytest` (`92 passed`, SQLite) | Ready after `.env` secret rotation & MySQL verification |
| **Scoring, Submissions & Excel Import** | Complete (pending `KI-001`, `KI-002` fixes) | Verified in `pytest` (SQLite) | Needs `KI-001` & `KI-002` fixes + MySQL run |
| **Student Portal UI** | Functional with localized UI bugs (`KI-008`, `KI-009`, `KI-012`) | `npm run build` OK; `oxlint` `0` errors | Fix `StudentIdentityHeader` crash & `TimeBonusIndicator` before event launch |
| **Admin Console UI** | Functional with localized UI/DTO gaps (`KI-005`, `KI-010`, `KI-012`) | `npm run build` OK; `oxlint` `0` errors | Fix `AdminDashboard` chart/clock button, `ProblemManagement` lock metadata & pagination |
| **Database Target (MySQL 8.0)** | Schema & types authored; SQLite active in dev | `alembic upgrade head --sql` OK; live MySQL unverified | Provision MySQL instance, configure `.env`, run `check_db.py` & E2E verification |
