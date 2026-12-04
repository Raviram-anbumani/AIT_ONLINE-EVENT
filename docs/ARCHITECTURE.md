# Dec&Dash — System Architecture

> **Snapshot Basis:** Documented from the actual repository at commit `256d07b` (`Version 1 completed`, dated `2026-11-29`) plus current working-tree runtime state (`backend/decanddash_dev.db`).

---

## 1. High-Level Architecture Overview

Dec&Dash is a decoupled full-stack competition platform structured around two strictly separated web portals (**Student Portal** and **Admin Console**), backed by a single **FastAPI** REST API (`backend/app/main.py`) and relational SQL persistence via **SQLAlchemy 2.x** and **Alembic**.

```mermaid
flowchart LR
    subgraph Client["Browser Client (React 19 + Vite 8)"]
        SUI["Student Portal (/login, /dashboard, /today, /calendar, /problems, /leaderboard, /achievements, /profile, /rules)"]
        AUI["Admin Console (/admin/login, /admin/dashboard, /admin/problems, /admin/submissions, /admin/students, /admin/leaderboard, /admin/scoring, /admin/adjustments, /admin/announcements, /admin/settings, /admin/audit-logs)"]
        SCTX["Student Contexts: AuthContext, ChallengeContext, NotificationContext"]
        ACTX["Admin Contexts: AdminAuthContext, AdminDataContext"]
        APIC["src/services/apiClient.js (Isolated JWT Storage + Refresh Mutex)"]
        LS["localStorage: decdash_student_tokens_v1 / decdash_admin_tokens_v1"]

        SUI --> SCTX --> APIC
        AUI --> ACTX --> APIC
        APIC <--> LS
    end

    subgraph Proxy["Dev Proxy / Prod Reverse Proxy"]
        VITE["Vite Dev Proxy (/api -> http://127.0.0.1:8000)"]
        RP["Nginx / Caddy (Serves dist/ + Proxies /api -> Uvicorn)"]
    end

    subgraph Backend["FastAPI Backend (backend/app/)"]
        CORS["CORS Middleware + Exception Handlers (422 Sanitizer, Generic 500)"]
        RL["InMemoryRateLimiter (Per-IP Auth Sliding Window)"]
        JWT["Context-Bound JWT & HMAC Refresh Rotation (security.py, token_service.py)"]
        RBAC["RBAC & Dependency Guards (dependencies.py, rbac.py)"]
        API["API v1 Router (/api/v1 — 64 paths, 77 operations + /api/v1/health)"]
        SVC["Domain Services (16 modules: scoring, submission, leaderboard, excel, governance, etc.)"]
        CLOCK["Authoritative UTC -> Asia/Kolkata Clock (time_ist.py + dev_clock.py)"]
        ORM["SQLAlchemy 2.x Models (18 tables, UTCDateTime TypeDecorator)"]

        CORS --> RL --> API
        API --> JWT
        API --> RBAC
        API --> SVC
        SVC --> CLOCK
        SVC --> ORM
    end

    subgraph Database["Relational Database (Alembic 20261128_0005)"]
        DEVDB["SQLite (backend/decanddash_dev.db — Active Local Dev)"]
        PRODDB["MySQL 8.0+ (utf8mb4_unicode_ci, InnoDB — Target Production)"]
    end

    APIC -->|HTTP/JSON + Refresh Cookies| Proxy
    Proxy --> CORS
    ORM --> DEVDB
    ORM -.->|Target Production URL| PRODDB
```

---

## 2. Frontend Architecture (`src/`)

### 2.1 Technology Stack
- **Framework:** React `19.3.1` (`src/main.jsx` with `StrictMode`)
- **Routing:** React Router DOM `7.18.7` (`BrowserRouter` in `src/App.jsx`)
- **Build & Styling:** Vite `8.4.0`, Tailwind CSS `4.3.5` (`@tailwindcss/vite`), custom utility classes in `src/index.css` (`.card-surface`, `.hero-gradient`, `.btn-primary-gradient`, `.progress-gradient`)
- **UI & Feedback:** Lucide React `1.82.0`, Framer Motion `14.14.0`, Sonner `2.0.8` (`Toaster`), Canvas Confetti `1.9.4`
- **Linting:** Oxlint `1.94.0` (`.oxlintrc.json`)

### 2.2 Portal & Route Isolation (`src/App.jsx`)
The SPA cleanly isolates Student and Admin authentication, navigation, state providers, and storage:

- **Top-Level Providers:**
  - `ErrorBoundary` -> `Toaster` -> `AuthProvider` -> `AdminAuthProvider` -> `BrowserRouter`
- **Student Portal Tree:** Wrapped in `StudentPortalProviders` (`ChallengeProvider` -> `NotificationProvider`) inside `StudentOnlyRoute` + `AppLayout`:
  - Public routes: `/login`, `/register` (blocked behind `StudentGuestRoute` if already authenticated as student)
  - Redirect aliases: `/` -> `/dashboard`, `/student/*` -> `/dashboard`
  - Protected student routes:
    - `/dashboard` (`Dashboard.jsx`)
    - `/today` (`TodaysQuest.jsx`)
    - `/calendar` (`ChallengeCalendar.jsx`)
    - `/problems` (`AllProblems.jsx`)
    - `/leaderboard` (`Leaderboard.jsx`)
    - `/achievements` (`Achievements.jsx`)
    - `/profile` (`Profile.jsx`)
    - `/rules` (`Rules.jsx`)
- **Admin Console Tree:** Wrapped in `AdminPortalProviders` (`AdminDataProvider`) inside `AdminOnlyRoute` + `AdminLayout`:
  - Public admin route: `/admin/login` (`AdminLogin.jsx`, inside `AdminGuestRoute`)
  - Redirect aliases: `/admin` -> `/admin/dashboard`, `/admin/*` -> `/admin/dashboard`
  - Protected admin routes:
    - `/admin/dashboard` (`AdminDashboard.jsx`)
    - `/admin/problems` (`ProblemManagement.jsx`, includes `ExcelBulkUploadModal.jsx`)
    - `/admin/submissions` (`SubmissionManagement.jsx`)
    - `/admin/students` (`StudentManagement.jsx`)
    - `/admin/leaderboard` (`LeaderboardManagement.jsx`)
    - `/admin/scoring` (`ScoringConfiguration.jsx`)
    - `/admin/adjustments` (`PointAdjustments.jsx`)
    - `/admin/announcements` (`Announcements.jsx`)
    - `/admin/settings` (`CompetitionSettings.jsx`)
    - `/admin/audit-logs` (`AuditLogs.jsx`)

### 2.3 Frontend State, Hydration & Refresh Flow
- **`src/services/apiClient.js`:** Central `apiRequest(path, { scope, method, body, auth, retryOn401, responseType })` wrapper using `API_BASE_URL` (`import.meta.env.VITE_API_BASE_URL || '/api/v1'`).
  - Uses separate `localStorage` keys: `decdash_student_tokens_v1` and `decdash_admin_tokens_v1`.
  - Uses per-scope singleton promise mutex (`refreshPromises.student`, `refreshPromises.admin`) so concurrent `401` responses trigger a single `POST /auth/{scope}/refresh` call with `credentials: 'include'`.
- **Context Hydration:**
  - `ChallengeContext` (`src/context/ChallengeContext.jsx`) fetches `/student/competition`, `/student/dashboard`, `/student/scoring-config`, `/student/calendar`, `/student/challenges`, `/student/submissions` (loops pages), `/student/leaderboard`, `/student/point-transactions`, `/student/activities`, and `/student/announcements`, then triggers idempotent `POST /student/daily-login` when active.
  - `NotificationContext` (`src/context/NotificationContext.jsx`) loads `/student/notifications` and refreshes on focus/login.
  - `AdminDataContext` (`src/admin/context/AdminDataContext.jsx`) loads `/admin/dashboard`, `/admin/settings`, `/admin/scoring-config`, `/admin/challenges`, `/admin/submissions`, `/admin/leaderboard`, `/admin/students`, `/admin/point-adjustments`, `/admin/announcements`, and `/admin/audit-logs`.
  - Both contexts re-sync on `window` `focus` / `visibilitychange` (with a 3-second cooldown debounce) and after write mutations; there are no WebSockets or SSE push streams.

---

## 3. Backend Architecture (`backend/app/`)

### 3.1 Request Lifecycle & Middleware (`backend/app/main.py`)
1. **FastAPI App:** Configured with Swagger (`/docs`), ReDoc (`/redoc`), and OpenAPI schema (`/openapi.json`).
2. **CORS Middleware:** Uses `settings.frontend_origins_list` (comma-separated origins in `FRONTEND_ORIGINS`, `allow_credentials=True`).
3. **Exception Handlers:**
   - `HTTPException` -> `{ "success": false, "message": ... }`
   - `RequestValidationError` (`422`) -> `{ "success": false, "message": ..., "errors": [...] }` (does not echo rejected raw input values, protecting password fields)
   - Unhandled `Exception` (`500`) -> `{ "success": false, "message": "An unexpected internal error occurred." }`
4. **Routing (`backend/app/api/v1/router.py`):** Mounts 16 router modules under `/api/v1` plus `/api/v1/health` directly in `main.py` (**64 paths / 77 operations total**; `admin_dev_clock.py` is unmounted).

### 3.2 Authentication, Token Separation & Session Security
- **Password Hashing (`app/core/security.py`):** Argon2id (`argon2-cffi`, `time_cost=3`, `memory_cost=65536`, `parallelism=2`, `hash_len=32`, `salt_len=16`). Enforces >= 8 chars, <= 128 chars, letter + digit requirement, no leading/trailing spaces, and rejects common weak passwords.
- **Cryptographically Domain-Separated JWTs:**
  - `HS256` access tokens (`ACCESS_TOKEN_EXPIRE_MINUTES=30`) use HMAC-SHA256-derived keys salted with `decanddash:access:{student|admin}:v1`, binding `iss="decanddash-api"`, `aud="decanddash-{student|admin}"`, `acct`, `sub`, `role`, `jti`, and `fam`. A student token cannot authenticate against admin routes or vice versa.
- **Opaque Refresh Token Rotation & Reuse Detection (`auth_sessions` + `token_service.py`):**
  - Refresh tokens (`secrets.token_urlsafe(48)`) are stored as HMAC-SHA256 digests (`refresh_token_hash`), returned in JSON `tokens`, and set as scoped `HttpOnly` cookies (`dec_dash_student_refresh` on `/api/v1/auth/student`, `dec_dash_admin_refresh` on `/api/v1/auth/admin`).
  - Each refresh rotates the row (`rotated_at`) into a new row sharing the same `family_id`.
  - Presenting an already-rotated token triggers **reuse detection**, immediately revoking the entire `family_id` (`revoked_reason="refresh_token_reuse_detected"`), which immediately invalidates any active access tokens checked by `_verify_active_session_family` in `dependencies.py`.
- **Rate Limiting (`app/core/rate_limiter.py`):** Thread-safe in-memory sliding window (`InMemoryRateLimiter`: 25 requests / 60s per `{scope}:{request.client.host}`) on student register/login and admin login.

### 3.3 Authoritative Server Time & Competition Lifecycle (`app/core/time_ist.py`)
- All database timestamps are stored in UTC via the custom `UTCDateTime` `TypeDecorator` (`app/db/types.py` — `DATETIME(fsp=6)` on MySQL, timezone-naive `DateTime` normalized to UTC on SQLite, restored as timezone-aware UTC on read).
- Competition schedule logic converts UTC timestamps to the configured competition timezone (`CompetitionSettings.timezone`, default `Asia/Kolkata` via Python `zoneinfo`).
- `compute_competition_context(comp_settings, now_utc)` computes `total_days = (end_date - start_date).days + 1`, `status` (`"upcoming" | "active" | "completed"`), `current_day`, `visible_max_day`, and `[start, exclusive_end)` submission window bounds.
- An isolated `dev_clock.py` controller supports simulated timestamps strictly when `ENVIRONMENT != "production"` and `ENABLE_DEV_CLOCK_OVERRIDE=true` (though its API endpoint `admin_dev_clock.py` is currently unmounted).

### 3.4 Scoring Engine & Ledger Integrity (`scoring_service.py`, `points_service.py`, `streak_service.py`)
- **Immutable Point Ledger (`point_transactions`):** Every awarded or reversed point event writes a row with a deterministic `idempotency_key` (e.g., `submission:{id}:difficulty`, `submission:{id}:time_bonus`, `daily_login:{student_id}:day:{n}`, `streak_milestone:{student_id}:{days}`, `student:{id}:completion_bonus:{comp_id}`), ensuring retries/double-clicks never double-award points.
- **Versioned Rules (`scoring_configs`):** Supports versioned rule snapshots (`easy_points`, `medium_points`, `hard_points`, `login_points`, `completion_bonus`, `completion_bonus_enabled`, `streak_milestones_json`, `time_bonus_intervals_json`) with a DB-enforced single active slot (`active_slot = 1`).
- **Original Submission Timestamp Fairness:** When an admin accepts a `pending` submission later, `calculate_time_bonus_from_config` evaluates `submission.submitted_at` (server-recorded at submission time), **not** `reviewed_at`.
- **Retroactive Revaluation (`POST /admin/scoring-config/recalculate`):** Rather than mutating historical ledger entries or silently overwriting prior scores, creates compensating `correction` transactions in `point_transactions` with unique keys (`scoring_recalc:{version}:{student_id}:{item_ref}`) and logs an `AuditLog` entry.
- **Deterministic Leaderboard (`leaderboard_service.py`):** Aggregates `point_transactions` and accepted `submissions` per student and sorts by:
  1. `total_points` DESC
  2. `solved_count` DESC
  3. `time_bonus_points` DESC
  4. `longest_streak` DESC
  5. `earliest_accepted_at` ASC
  6. `name.lower()` ASC, `student_id` ASC

---

## 4. Service & Data Flow: End-to-End Examples

```mermaid
sequenceDiagram
    autonumber
    participant S as Student Browser
    participant API as FastAPI /student/submissions
    participant SVC as submission_service + scoring_service
    participant DB as SQLite / MySQL

    S->>API: POST /api/v1/student/submissions { challenge_id, submission_url }
    API->>DB: Verify Student active, Challenge visible/scheduled, Competition active
    API->>SVC: Validate leetcode.com/problems/{slug}/submissions/{id}/ + Competition window
    SVC->>DB: INSERT submissions (status='pending', submitted_at=server_utc)
    API-->>S: 201 Created (StudentSubmissionItem)

    Note over DB: Admin opens /admin/submissions & approves
    participant A as Admin Browser
    A->>API: POST /api/v1/admin/submissions/{id}/accept
    API->>SVC: accept_submission() inside transaction
    SVC->>DB: UPDATE submissions SET status='accepted', accepted_day_lock=day
    SVC->>DB: INSERT point_transactions (difficulty + time_bonus + streak_milestone)
    SVC->>DB: INSERT streak_milestone_awards + student_achievements + notifications + student_activities + audit_logs
    DB-->>API: COMMIT
    API-->>A: 200 OK (AdminSubmissionItem)
```
