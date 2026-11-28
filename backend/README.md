# Dec&Dash Backend (FastAPI + MySQL 8.0)

Authoritative REST API backend for **Dec&Dash** (`30 Days. 30 Problems. Endless Progress.`).

## Environment Prerequisites

- Python 3.12 (`C:\Users\Raviram Anbumani\AppData\Local\Programs\Python\Python312\python.exe`)
- MySQL Community Server 8.0 (`MySQL80` service running on `127.0.0.1:3306`)

## 1. Python Virtual Environment

```powershell
cd backend
& "C:\Users\Raviram Anbumani\AppData\Local\Programs\Python\Python312\python.exe" -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## 2. Create MySQL Database & Development User

Execute in MySQL Workbench (or MySQL CLI as an administrator):

```sql
CREATE DATABASE IF NOT EXISTS decanddash
CHARACTER SET utf8mb4
COLLATE utf8mb4_unicode_ci;

CREATE USER IF NOT EXISTS 'decdash_dev'@'localhost'
IDENTIFIED BY 'REPLACE_WITH_A_STRONG_LOCAL_PASSWORD';

CREATE USER IF NOT EXISTS 'decdash_dev'@'127.0.0.1'
IDENTIFIED BY 'REPLACE_WITH_A_STRONG_LOCAL_PASSWORD';

GRANT ALL PRIVILEGES ON decanddash.* TO 'decdash_dev'@'localhost';
GRANT ALL PRIVILEGES ON decanddash.* TO 'decdash_dev'@'127.0.0.1';

FLUSH PRIVILEGES;
```

## 3. Configure Environment Variables

Copy `.env.example` to `.env` and populate your real local MySQL password and generated random secrets:

```powershell
Copy-Item .env.example .env
# Generate random secrets locally:
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
```

Update `backend/.env`:

```env
DATABASE_URL=mysql+pymysql://decdash_dev:YOUR_URL_ENCODED_PASSWORD@127.0.0.1:3306/decanddash?charset=utf8mb4
JWT_SECRET_KEY=<generated-random-secret>
JWT_REFRESH_SECRET_KEY=<different-generated-random-secret>
```

Verify connectivity:

```powershell
.\.venv\Scripts\python.exe scripts\check_db.py
```

## 4. Run Alembic Migrations & Seeding

```powershell
.\.venv\Scripts\alembic.exe -c alembic.ini upgrade head
.\.venv\Scripts\alembic.exe -c alembic.ini current

# Create initial Super Admin (prompts securely for password or reads SUPER_ADMIN_PASSWORD env var)
.\.venv\Scripts\python.exe scripts\create_super_admin.py --name "Lead Organizer" --email "superadmin@decanddash.in"

# Run idempotent development seed (blocked automatically when ENVIRONMENT=production)
.\.venv\Scripts\python.exe scripts\seed_dev.py
```

## 5. Run Server & Tests

```powershell
.\.venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000
.\.venv\Scripts\python.exe -m pytest -v tests
.\.venv\Scripts\python.exe -m pytest -v tests\test_auth_student.py tests\test_auth_admin.py tests\test_jwt_and_rbac.py
```

## 6. Stage 3 Authentication, JWT Security & RBAC

Student and Administrator authentication flows are strictly separated at the endpoint, token-audience/signing-key, session-table, and dependency layers:

- **Password Security**: Argon2id hashing via `argon2-cffi` (`hash_password` / `verify_password`), strong password policy (`>= 8` chars, at least one letter and one number, no leading/trailing spaces, common-password rejection), generic `401` login failures, and validation error sanitization so plaintext secrets never echo in HTTP `422` responses.
- **Domain-Separated Access JWTs**: Short-lived JWTs (`ACCESS_TOKEN_EXPIRE_MINUTES=30`, `HS256`) signed with HMAC-derived keys specific to `"student"` (`aud="decanddash-student"`) vs `"admin"` (`aud="decanddash-admin"`), carrying `sub`, `acct`, `role`, `iss`, `aud`, `iat`, `exp`, `jti`, and `fam`. A valid student token cannot authorize any admin endpoint and vice versa.
- **Persistent Sessions & Refresh Rotation (`auth_sessions`)**: High-entropy opaque refresh tokens stored as HMAC-SHA256 digests (`refresh_token_hash`) and issued both in the response `tokens` payload and as scoped `HttpOnly` cookies (`dec_dash_student_refresh` on `/api/v1/auth/student`, `dec_dash_admin_refresh` on `/api/v1/auth/admin`).
  - Refreshing atomically rotates the session row (`rotated_at`), creating a child session under the same `family_id`.
  - Presenting an already-rotated refresh token triggers **reuse detection**, revoking the entire session family (`revoked_reason="refresh_token_reuse_detected"`) and invalidating access tokens in that family immediately.
  - Multiple device logins create independent `family_id`s so logging out on one device does not revoke other active devices.
- **Role-Based Access Control (RBAC)**:
  - `super_admin`: full permissions (`ALL_PERMISSIONS`), including overriding published problems, managing student suspension, freezing leaderboard, editing scoring config/settings, performing point adjustments, viewing audit logs, and managing admin accounts.
  - `admin` (Club Admin): base operational permissions (`view_dashboard`, `manage_problems`, `review_submissions`, `view_students`, `view_leaderboard`, `manage_announcements`) plus `perform_point_adjustments` only when `competition_settings.allow_admin_point_adjustments` is `true` in MySQL.

### Stage 3 Endpoints (`/api/v1`)

| Method | Path | Scope | Description |
| --- | --- | --- | --- |
| `POST` | `/auth/student/register` | Public | Register active student account and open initial session |
| `POST` | `/auth/student/login` | Public | Student login (email, reg no, or LeetCode handle) |
| `GET` | `/auth/student/me` | Student Bearer | Return authenticated active student profile |
| `POST` | `/auth/student/refresh` | Refresh token / cookie | Atomically rotate student session tokens |
| `POST` | `/auth/student/logout` | Student Bearer and/or refresh | Revoke student session family and clear cookie |
| `POST` | `/auth/admin/login` | Public | Admin login (`super_admin` or `admin`) + `ADMIN_LOGIN` audit log |
| `GET` | `/auth/admin/me` | Admin Bearer | Return admin profile and DB-computed permissions |
| `POST` | `/auth/admin/refresh` | Refresh token / cookie | Atomically rotate admin session tokens |
| `POST` | `/auth/admin/logout` | Admin Bearer and/or refresh | Revoke admin session family, clear cookie + `ADMIN_LOGOUT` audit log |
| `GET` | `/auth/admin/rbac/admin-check` | `admin` or `super_admin` | Backend RBAC verification for shared admin routes |
| `GET` | `/auth/admin/rbac/super-admin-check` | `super_admin` only | Backend RBAC verification for Super Admin routes |
| `GET` | `/auth/admin/rbac/permission-adjustments-check` | `perform_point_adjustments` | DB-driven permission check (`allow_admin_point_adjustments`) |

### Example Requests (Placeholder Credentials Only)

```powershell
# Student registration example
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/v1/auth/student/register" `
  -ContentType "application/json" `
  -Body '{"name":"Student Name","email":"student@svce.ac.in","reg_no":"2023CSE001","department":"CSE","year":"III Year","password":"<CHANGE_ME_STRONG_PASS>","confirm_password":"<CHANGE_ME_STRONG_PASS>"}'

# Admin login + /me check example
$adminRes = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/v1/auth/admin/login" `
  -ContentType "application/json" `
  -Body '{"email":"superadmin@decanddash.in","password":"<CHANGE_ME_ADMIN_PASS>"}'
Invoke-RestMethod -Method Get -Uri "http://127.0.0.1:8000/api/v1/auth/admin/me" `
  -Headers @{ Authorization = "Bearer $($adminRes.data.tokens.access_token)" }
```

### Production Hardening Notes

- Never deploy default development keys: generate distinct 48+ byte random values for `JWT_SECRET_KEY` and `JWT_REFRESH_SECRET_KEY` in `backend/.env`.
- Set `ENVIRONMENT=production`, `COOKIE_SECURE=true` behind HTTPS/TLS, and restrict `FRONTEND_ORIGINS` to exact deployed frontend origins (cookie-based `/refresh` and `/logout` reject mismatched `Origin` headers).
- Stage 3 enforces authentication rate limiting per client IP via a single-process in-memory sliding window (`25` attempts / `60s`); multi-worker production deployments should additionally enforce edge/reverse-proxy or Redis-backed rate limiting.

## 7. Stage 4 Competition Workflow, Submissions & Admin Verification

**Submission Window Policy:** **The daily submission window is 12:00 AM to 11:59:59 PM IST, and the previous day's challenge closes at the next day's 12:00 AM IST.** Internally, each competition day uses the exclusive half-open IST interval `[competition_day_start, next_day_start)` derived from `competition_settings` and authoritative server UTC time converted to `Asia/Kolkata`. Submissions are manually reviewed by club organizers; no problem/time/login/streak points or leaderboard rankings are calculated or awarded until Stage 5 (only persisted ledger totals, if any, are reported).

### Future Challenge Confidentiality & Access Rules

- **Strict DB-Layer Cutoff**: Student calendar, challenge list, search/pagination, detail, and submission endpoints filter directly in SQL with `schedule_status = 'scheduled'` and `challenge_date <= visible_max_date` (when `status == 'upcoming'`, zero challenges are visible).
- **Zero Enumeration Leaks**: Accessing an unpublished, draft, future, or nonexistent challenge ID returns the same generic `404` (`Challenge not found.`). Future calendar days (`day_number > current_day` or before start) return generic `"Upcoming"` locked placeholders with no titles, difficulties, slugs, or URLs.
- **Daily Login Tracking (`POST /api/v1/student/daily-login`)**: Idempotently records at most one `DailyLogin` per student per active IST competition day (`uq_daily_logins_student_day` + transaction-safe savepoint handling), recording `awarded_points=0` in Stage 4. `login_student(..., track_daily_login=True)` also supports idempotent auth integration without duplicates.
- **Submission Attempt & Review Integrity**:
  - Accepted domain: strictly `https://leetcode.com` or `https://www.leetcode.com` matching `/problems/<slug>/submissions/<id>/` or `/submissions/detail/<id>/`; rejects duplicate `leetcode_submission_id`.
  - Rejected attempts remain permanently in DB history and allow subsequent retries (`attempt_number` increments) while the daily window is open.
  - A `pending` submission blocks duplicate pending submissions (`409`) until reviewed; an `accepted` submission locks that student/day (`uq_submissions_one_accepted_per_day`) against further attempts (`409`).
  - Admin verification (`accept` / `reject`) preserves original `submitted_at`, rejects future-dated or out-of-window unapproved submissions, requires a non-empty student-visible `rejection_reason` (separate from internal admin `reviewer_note`), uses atomic status guards, and writes one `AuditLog` record per transition.

### Stage 4 Endpoints (`/api/v1`)

| Method | Path | Scope / Permission | Description |
| --- | --- | --- | --- |
| `GET` | `/student/dashboard` | Student Bearer | Competition state, counts, persisted ledger points (`current_streak=null`), today's availability & eligibility |
| `GET` | `/student/profile` | Student Bearer | Authenticated student's public profile (reuses `/auth/student/me` schema, no secrets) |
| `GET` | `/student/competition` | Student Bearer | Season dates, IST timezone, live status, submission deadline policy, rules |
| `GET` | `/student/calendar` | Student Bearer | Past/today challenge metadata + state (`Upcoming`/`Available`/`Pending`/`Accepted`/`Rejected`/`Missed`); generic future placeholders |
| `GET` | `/student/challenges/today` | Student Bearer | Today's scheduled challenge, IST open/close timestamps, remaining seconds, attempt status |
| `GET` | `/student/challenges` | Student Bearer | Paginated/filtered (`difficulty`, `status`, `order`) visible challenges (`<= today_ist`) |
| `GET` | `/student/challenges/{challenge_id}` | Student Bearer | Challenge detail for visible days only (`404` for future/draft/nonexistent IDs) |
| `POST` | `/student/daily-login` | Student Bearer | Idempotent daily activity check-in during active competition days (`awarded_points=0`) |
| `POST` | `/student/submissions` | Student Bearer | Submit today's LeetCode submission URL (rejects manipulated fields/URLs/windows) |
| `GET` | `/student/submissions` | Student Bearer | Paginated/filtered student submission history (includes `rejection_reason`, hides `reviewer_note`) |
| `GET` | `/student/submissions/{submission_id}` | Student Bearer | Student's own submission detail (`404` for other students' IDs) |
| `GET` | `/admin/submissions` | Admin (`review_submissions`) | Review queue (`oldest_pending` default sort, status/date/challenge filters) |
| `GET` | `/admin/submissions/{submission_id}` | Admin (`review_submissions`) | Full administrative submission detail |
| `POST` | `/admin/submissions/{submission_id}/accept` | Admin (`review_submissions`) | Atomically accept pending submission & record `SUBMISSION_ACCEPTED` audit log |
| `POST` | `/admin/submissions/{submission_id}/reject` | Admin (`review_submissions`) | Reject pending submission with mandatory `rejection_reason` & `SUBMISSION_REJECTED` audit log |
| `GET` | `/admin/challenges` | Admin (`manage_problems`) | View all scheduled, draft, and future challenges |

### Stage 4 Request, Response & Error Examples

```json
// POST /api/v1/student/submissions -> 201 Created
{
  "success": true,
  "message": "Submission received and queued for coding club verification.",
  "data": {
    "id": "sub-uuid",
    "challenge_id": "dec-day-12",
    "challenge_title": "Rotting Oranges",
    "difficulty": "Medium",
    "competition_day": 12,
    "competition_date": "2026-12-12",
    "submission_url": "https://leetcode.com/problems/rotting-oranges/submissions/1476543210/",
    "leetcode_submission_id": "1476543210",
    "attempt_number": 1,
    "status": "pending",
    "submitted_at": "2026-12-12T06:30:00Z",
    "submitted_at_ist": "2026-12-12T12:00:00+05:30",
    "within_window": true,
    "reviewed_at": null,
    "reviewed_at_ist": null,
    "rejection_reason": null
  }
}

// POST /api/v1/student/submissions (past challenge / duplicate / future challenge) -> 400 / 409 / 404
{
  "success": false,
  "message": "The submission window for this past challenge has closed."
}
```

### Migrations & Test Commands (Stage 4)

```powershell
# Apply all Alembic migrations (through 20261128_0004)
.\.venv\Scripts\alembic.exe -c alembic.ini upgrade head

# Run complete backend regression, Stage 4 & Stage 5 suites
.\.venv\Scripts\python.exe -m pytest -v tests
.\.venv\Scripts\python.exe -m pytest -v tests\test_scoring_engine.py tests\test_admin_management.py
```

## 8. Stage 5 Automated Scoring Engine & Admin Management APIs

### Scoring Rules & Integrity Guarantees

- **Difficulty points are awarded only after acceptance** (`Easy`: +10, `Medium`: +20, `Hard`: +30 from the assigned challenge's difficulty). Pending and rejected submissions award zero points.
- **Daily login points are awarded once per competition day** (`+2` points on first daily login record inside an active IST competition day; repeated logins create no additional transaction).
- **Time bonus is based on original submission time in IST** (`Asia/Kolkata`) across all 24 hourly slots (`+24` at `00:00–00:59 IST` down to `+1` at `23:00–23:59:59 IST`). **Verification time does not affect time bonus.**
- **Missed days break streaks**: streaks count consecutive accepted competition days only (never pending/rejected days) and milestones (`3d -> +5`, `7d -> +15`, `15d -> +30`, `30d -> +100`) are awarded at most once per student via `streak_milestone_awards` and re-evaluated safely on out-of-order verification.
- **Point transactions are immutable**: every automated reward and admin adjustment inserts a new append-only `point_transactions` entry guarded by database unique `idempotency_key` constraints (`submission:<id>:difficulty`, `submission:<id>:time_bonus`, `daily_login:<id>:login`, `student:<id>:milestone:<days>:<comp_id>`, `adjustment:<id>`). Accepted submission scoring executes inside the acceptance transaction so partial/unscored accepted submissions cannot exist.
- **Admin adjustments use compensating ledger transactions** (`manual_adjustment`), never overwriting prior transactions or editable student totals.
- **Configuration changes do not recalculate historical awards**: `scoring_configs` is versioned (`is_active` + `active_slot=1`), preserving prior ledger entries under their recorded `scoring_config_version`. The optional `+50` completion bonus stays disabled (`completion_bonus_enabled=False`) unless explicitly confirmed and enabled by a Super Admin.
- **Achievements (`achievement_definitions` / `student_achievements`)**: automatically evaluated and idempotently unlocked after verified progress (`First Blood`, `Getting Started`, `Consistency Rookie`, `Consistency Pro`, `Unstoppable`, `Perfect Month`, `Hard Mode`, `Challenge Master`).

### Stage 5 Endpoints (`/api/v1`)

| Method | Path | Scope / Permission | Description |
| --- | --- | --- | --- |
| `GET` | `/student/dashboard` | Student Bearer | Full score breakdown, streaks, earned achievements, next streak milestone |
| `GET` | `/student/announcements` | Student Bearer | Published announcements feed (excludes drafts & archived) |
| `GET` | `/admin/dashboard` | `view_dashboard` | Aggregate competition, student, challenge, submission, and ledger counts |
| `GET/POST` | `/admin/challenges` | `manage_problems` | List or schedule future challenges with date/day & URL checks |
| `GET/PUT/PATCH/DELETE` | `/admin/challenges/{id}` | `manage_problems` | Read, edit future challenges, or delete unsubmitted future challenges |
| `GET` | `/admin/students` | `view_students` | Searchable, filterable, sortable paginated student directory with ledger points & streaks |
| `GET` | `/admin/students/{id}` | `view_students` | Student profile, submission summary, point breakdown, login count & achievements |
| `PATCH` | `/admin/students/{id}` | `manage_student_status` | Super Admin audited student profile edit (blocks point/password tampering) |
| `POST` | `/admin/students/{id}/suspend` | `manage_student_status` | Super Admin suspend with mandatory reason + active session revocation |
| `POST` | `/admin/students/{id}/reactivate` | `manage_student_status` | Super Admin reactivate with mandatory reason preserving all historical data |
| `GET/POST/PATCH/DELETE` | `/admin/announcements*` | `manage_announcements` | Draft announcement CRUD (`publish` & `archive` transitions with audit logs) |
| `GET` | `/admin/scoring-config` | `view_dashboard` | View active scoring config (`versions` & `/{version}` also available) |
| `POST` | `/admin/scoring-config` | `edit_scoring_config` | Super Admin creates new validated scoring version (`24h` contiguous coverage) |
| `POST` | `/admin/scoring-config/{v}/activate` | `edit_scoring_config` | Super Admin atomically activates version `v` for future events |
| `GET/POST` | `/admin/point-adjustments` | `view_students` / `perform_point_adjustments` | Signed immutable ledger adjustments (respects `allow_admin_point_adjustments`) |
| `GET` | `/admin/audit-logs*` | `view_audit_logs` | Super Admin read-only, filtered, append-only administrative audit trail |

### Stage 5 Example Requests & Responses

```json
// POST /api/v1/admin/point-adjustments -> 201 Created
{
  "success": true,
  "message": "Point adjustment recorded successfully.",
  "data": {
    "id": "adj-uuid",
    "student_id": "stu-uuid",
    "student_name": "Student Name",
    "student_reg_no": "2023CSE001",
    "admin_id": "adm-uuid",
    "admin_name": "Super Admin",
    "point_transaction_id": "tx-uuid",
    "amount": 10,
    "previous_points": 32,
    "new_points": 42,
    "reason": "Verified submission time correction",
    "note": null,
    "created_at": "2026-12-08T08:50:00Z"
  }
}

// POST /api/v1/admin/point-adjustments (when allow_admin_point_adjustments=false for Club Admin) -> 403 Forbidden
{
  "success": false,
  "message": "You do not have permission to perform this action."
}
```

### Known Limitations & Next Stage
- Leaderboard ranking APIs, student notifications endpoints, and React frontend API integration belong to Stage 6.
- Live MySQL 8.0 verification requires populating `backend/.env` with local `decanddash` credentials.

## Key URLs

- API Base: `http://127.0.0.1:8000/api/v1`
- Swagger UI: `http://127.0.0.1:8000/docs`
- Health Check: `http://127.0.0.1:8000/api/v1/health`
