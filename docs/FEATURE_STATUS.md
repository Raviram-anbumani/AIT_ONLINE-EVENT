# Dec&Dash — Feature Implementation & Quality Status

> **Assessment Basis:** Code inspection + test/build execution at commit `256d07b` (`2026-11-29`).

---

## 1. Module Status Matrix

| Module | Overall Status | Working Scope | Gaps / Caveats |
|---|---|---|---|
| **Student Auth & Sessions** | Fully Working (SQLite) | Registration, login, Argon2id hashing, scoped refresh cookie + rotation, reuse revocation, registration toggle | No password reset/change UI or endpoint |
| **Admin Auth & Sessions** | Partial | Isolated JWT context, login/logout/refresh, active session verification | `mapAdminDto` drops `permissions`; multi-role RBAC code remains despite single-admin goal |
| **Competition Settings & Lifecycle** | Partial | Dynamic start/end/conclusion dates, `setup`/`active`/`completed` status, date-change impact preview, audit logging | Days `> 30` hit DB check constraints on `submissions`/`daily_logins`/`point_transactions`/`leaderboard_snapshots`; `frozenBy`/`frozenAt` missing on settings DTO |
| **Daily Challenge Schedule** | Partial | Challenge creation/editing/deletion (`1..366` days), confidential future masking on student routes, override guard | `ProblemManagement` reads missing `submissionCount`/`isLockedNormalEdit`; modal omits `leetcodeNumber`/`estimatedTime`/`hint` |
| **Excel Bulk Problem Upload** | Working | `.xlsx` template download, 2-phase preview (date/row validation & conflict detection), transactional commit (`cancel`/`skip_conflicts`/`replace_future`) | Bulk import stores `competition_day` as placeholder `leetcode_number` (`admin_excel_service.py:699`) |
| **Student Submissions & Queue** | Working | Canonical LeetCode submission URL parsing, IST window check, attempt tracking, admin accept/reject workflow, duplicate-day lock | Accepted submission `reviewer_note` omitted from `StudentSubmissionItem` |
| **Automated Scoring Engine** | Working | Configurable Easy/Medium/Hard points, 24h IST intervals, daily login points (dynamic), streak milestones, versioned config, retroactive recalculation | Student `TimeBonusIndicator` / `DailyQuestCard` / `TodaysQuest` preview calculations have bugs (`targetDay=1` / missing `scoringConfig`); point-transactions `GET` fails with `500` on manual adjustments (`scoring_config_version=None`) |
| **Leaderboard & Freeze** | Partial | Deterministic 6-level tie-breaking, department/year/search filters, freeze trigger, CSV export (client) | `get_paginated_leaderboard` recomputes live instead of reading `LeaderboardSnapshot` when frozen; frontend fetches page 1 only (`page_size=100`) |
| **Student Achievements & Streaks** | Partial | 8 achievement definitions, server-side unlock evaluation on accept, mark-seen endpoint, streak calculation | `Achievements.jsx` displays `undefined/{target}` (`currentValue` vs `progressCurrent`); `StreakIndicator` uses static `SCORING_CONFIG`; 2 badges hardcode `30` days |
| **Notifications & Announcements** | Partial | Broadcast announcements (`draft`/`published`), per-student notifications on publish & review, mark read/all-read | `Announcements.jsx` `createdBy` blank, `scheduledFor` ignored on save, no `archive` button; no admin inbox / 1-to-1 messaging |
| **Point Adjustments & Audit Logs** | Partial | Atomic manual adjustment ledger + `PointAdjustment` record + `AuditLog` trail, filterable audit logs | Breaks `GET /api/v1/student/point-transactions` (`500`); `PointAdjustments.jsx` `adminRole` blank |
| **Admin Dashboard Analytics** | Partial | Pending/accepted counts, published progress, audit feed | `dailySeries` injects synthetic baseline numbers; `setBackendDevClock(null)` button crashes (`TypeError`); page-1 truncation beyond 100 items |
| **MySQL 8.0 Database Target** | Unverified Locally | MySQL `utf8mb4` types/table args configured; `alembic upgrade head --sql` MySQL DDL compiles (`RC=0`) | Active local dev runs SQLite (`decanddash_dev.db`); live MySQL connectivity not verified without `.env` |

---

## 2. Summary of Verification Checks (Observed Results)

| Check | Command | Scope & Condition | Outcome |
|---|---|---|---|
| **Backend Pytest Suite** | `.\backend\.venv\Scripts\python.exe -m pytest -v backend\tests` | 18 test files; isolated temp SQLite DBs migrated via Alembic | **`92 passed, 0 failed, 0 skipped`** (`49.95s`) |
| **Backend Bytecode Compile** | `.\backend\.venv\Scripts\python.exe -m compileall -q backend\app backend\scripts backend\alembic` | Syntax check across app, scripts, Alembic | **Exited `0`** |
| **Alembic Current (SQLite)** | `alembic -c alembic.ini current` (`DATABASE_URL=sqlite:///./decanddash_dev.db`) | Active `backend/decanddash_dev.db` | **`20261128_0005 (head)`** |
| **Alembic Offline MySQL DDL** | `alembic -c alembic.ini upgrade head --sql` | Offline MySQL DDL compilation (`MySQLImpl`) | **Exited `0`** |
| **Live MySQL Connectivity** | `.\backend\.venv\Scripts\python.exe backend\scripts\check_db.py` | Default `config.py` URL without `backend/.env` | **Failed** (timeout in sandbox / access denied locally; live MySQL unverified) |
| **Frontend Linter** | `npm run lint` (`oxlint`) | 94 files, 104 rules (`.oxlintrc.json`) | **`0 errors, 13 warnings`** (`395ms`) |
| **Frontend Production Build** | `npm run build` (`vite v8.4.0`) | Production static bundle to `dist/` | **Succeeded (`2.40s`)**; chunk warning on `index-*.js` (`552.51 kB`) |
