# Dec&Dash — Known Issues, Bugs & Technical Debt

> **Audit Scope:** Observed repository state at commit `256d07b` (`Version 1 completed`). Items below are **documented only** — not modified or patched during this handover audit.

---

## 1. Critical Issues

### KI-001: Database Check Constraints Still Hardcode `<= 30` / `<= 31` After `1..366` Challenge Migration
- **Affected Files:**
  - `backend/app/models/submission.py:27-30` (`ck_submissions_competition_day: competition_day >= 1 AND competition_day <= 30`)
  - `backend/app/models/daily_login.py:13-16` (`ck_daily_logins_competition_day: competition_day >= 1 AND competition_day <= 30`)
  - `backend/app/models/point_transaction.py:25-28` (`ck_point_transactions_competition_day: (competition_day IS NULL) OR (competition_day >= 1 AND competition_day <= 30)`)
  - `backend/app/models/leaderboard_snapshot.py:12-15` (`ck_leaderboard_snapshots_competition_day: competition_day >= 1 AND competition_day <= 31`)
- **Cause:** Alembic revision `20261128_0005_dynamic_challenge_day_range.py` updated `challenges.ck_challenges_day_number_range` to `1..366`, but did **not** alter `submissions`, `daily_logins`, `point_transactions`, or `leaderboard_snapshots`.
- **Impact / Trigger:** If an admin sets competition duration `> 30` days (`end_date - start_date + 1 > 30`), student logins, submissions, and point ledger writes on Day `31+` (and leaderboard freeze snapshots on Day `32+`) fail with database `IntegrityError` (`500`).
- **Recommended Resolution:** Add an Alembic migration (`0006`) updating all four check constraints (and matching SQLAlchemy models) to `<= 366`.

### KI-002: `GET /api/v1/student/point-transactions` Fails (`500`) When Manual Point Adjustments Exist
- **Affected Files:**
  - `backend/app/schemas/notifications.py:26-34` (`StudentPointTransactionItem.scoring_config_version: int`)
  - `backend/app/services/admin_governance_service.py` (`create_point_adjustment` creates `PointTransaction` with `scoring_config_version=None`)
- **Cause:** Manual adjustment transactions set `scoring_config_version=None`, violating the non-nullable `int` annotation on `StudentPointTransactionItem`.
- **Impact / Trigger:** Any student who has received a manual point adjustment triggers Pydantic `ResponseValidationError` -> HTTP `500` on `GET /api/v1/student/point-transactions` (and an incomplete Student Portal load warning if affected).
- **Recommended Resolution:** Change `StudentPointTransactionItem.scoring_config_version` to `int | None = None`.

---

## 2. High-Severity Issues

### KI-003: Live MySQL 8.0 Runtime Execution Not Yet Verified Locally
- **Affected Files:** `backend/.env.example`, `backend/app/core/config.py`, `backend/scripts/check_db.py`
- **Status:** `backend/.env` is absent locally, so active dev runs against SQLite (`backend/decanddash_dev.db`), and `pytest` runs against temporary SQLite DBs. Running `check_db.py` without `.env` fails against MySQL (`127.0.0.1:3306`). Offline MySQL DDL SQL (`alembic upgrade head --sql`) succeeds (`RC=0`), and runtime behavior against live MySQL 8.0 has not been exercised.
- **Recommended Resolution:** Configure `backend/.env` with valid MySQL 8.0 credentials, run `check_db.py`, `alembic upgrade head`, and execute smoke/integration tests against MySQL.

### KI-004: `LeaderboardSnapshot` Written on Freeze but Never Read on Query
- **Affected File:** `backend/app/services/leaderboard_service.py` (`get_paginated_leaderboard`, `freeze_leaderboard`)
- **Cause:** Freezing creates `LeaderboardSnapshot` rows, yet `get_paginated_leaderboard` always calls `compute_ranked_leaderboard_entries` live from `PointTransaction` + `Submission` even when `competition_settings.leaderboard_frozen` is `True`.
- **Impact:** Late score recalculations or post-freeze point adjustments could change displayed frozen standings instead of serving the immutable snapshot.
- **Recommended Resolution:** Query final `LeaderboardSnapshot` rows when `comp_settings.leaderboard_frozen` is `True`.

### KI-005: Admin Permissions Array Dropped in `mapAdminDto` (`src/admin/auth/adminAuthService.js`)
- **Affected Files:** `src/admin/auth/adminAuthService.js:25,50,75` vs backend `AdminAuthData` / `AdminMeData`
- **Cause:** Backend returns `permissions` on `res.data.permissions` alongside `res.data.admin`; frontend passes only `res.data.admin` to `mapAdminDto` and looks for `dto.permissions`, causing `adminUser.permissions` to always be `[]`.
- **Mitigation Currently Masking Bug:** `src/utils/permissions.js` evaluates `hasPermission` directly from `adminUser.role` rather than `adminUser.permissions`, except `ROLE_LABELS` in `src/utils/permissions.js:11-14` labels both `super_admin` and `admin` as `'Administrator'`.
- **Recommended Resolution:** Merge `res?.data?.permissions` into the mapped admin object or unify single-admin permissions cleanly.

### KI-006: Single-Admin Requirement vs Retained Multi-Role RBAC Code
- **Affected Files:** `backend/app/core/rbac.py`, `backend/app/models/admin.py`, `backend/app/api/v1/endpoints/auth_admin.py` (`/rbac/*`), `src/utils/permissions.js`
- **Mismatch:** Product governance notes call for a single administrator model without tiered admin roles, yet the backend and frontend still carry `super_admin` vs `admin` role checks, permission enums, and RBAC test endpoints. *(Currently mitigated because `reset_clean_production_db.py` creates one `super_admin` account.)*

### KI-007: Silent Data Truncation Beyond Page 1 Across Contexts
- **Affected Files:** `src/context/ChallengeContext.jsx:183,186,189`, `src/context/NotificationContext.jsx:28`, `src/admin/context/AdminDataContext.jsx:323-329`, `src/admin/pages/AdminDashboard.jsx:46-59`
- **Cause:** Only `fetchAllStudentSubmissions` loops over `total_pages`. Challenges (`page_size=50`), leaderboard, point transactions, notifications (`page_size=50`), admin students, admin submissions, audit logs, and adjustments (`page_size=100`) fetch only `page=1`.
- **Impact:** Once a cohort exceeds `100` students or `100` submissions, frontend KPIs (`AdminDashboard`), tables, and leaderboard ranks silently omit remaining rows.
- **Recommended Resolution:** Implement paginated requests in UI tables or loop page fetches cleanly, and rely on server-side `dashboardSummary` counts for KPIs.

### KI-008: Time Bonus Preview Bugs (`TimeBonusIndicator.jsx`, `DailyQuestCard.jsx`, `TodaysQuest.jsx`)
- **Affected Files:**
  - `src/components/dashboard/TimeBonusIndicator.jsx:8` — passes hardcoded day `1` (`calculateTimeBonus(now.toISOString(), 1, scoringConfig)`), so `isTimestampWithinSubmissionWindow(now, 1)` returns `false` on Days `2+` and displays `+0 pts`.
  - `src/components/challenges/DailyQuestCard.jsx:28` & `src/pages/TodaysQuest.jsx:28` — call `calculateTimeBonus(now.toISOString())` without passing `scoringConfig`, ignoring admin updates to time-bonus intervals.

---

## 3. Medium-Severity Bugs & Schema Mismatches

### KI-009: Dead Header Button Throws `TypeError: resetDemoAll is not a function`
- **Affected Files:** `src/components/common/StudentIdentityHeader.jsx:12,28-33,115-122` vs `src/context/AuthContext.jsx`
- **Cause:** Destructures `resetDemoAll` (from the deleted mock layer), which `AuthContext` does not export; clicking **"Reset Demo Progress"** throws a runtime `TypeError`. (Also references unused `reloadFromStorage` from `useChallenges()`.)

### KI-010: Admin Dev-Clock Banner Throws `TypeError` & Fake Baseline Chart Data (`AdminDashboard.jsx`)
- **Affected File:** `src/admin/pages/AdminDashboard.jsx:41,138-146,164`
- **Causes:**
  1. Calls `setBackendDevClock(null)` from `useAdminData()`, which `AdminDataContext` no longer exports.
  2. `dailySeries` injects synthetic baseline numbers (`baseAcc = 42 + ((d * 5) % 24)`, `baseRej = 2 + (d % 4)`) onto real submission counts on prior days instead of plotting pure DB counts.

### KI-011: Clearing `leetcode_username` on `PATCH /api/v1/student/profile` Raises DB Error (`500`)
- **Affected File:** `backend/app/services/competition_service.py:858`
- **Cause:** Assigns `payload.leetcode_username or None`, whereas `students.leetcode_username` is `NOT NULL` (`backend/app/models/student.py:35`). (Frontend validation in `Profile.jsx:49` blocks empty submissions, so only direct API callers trigger this.)

### KI-012: Admin UI / DTO Field Mismatches (Blank / `undefined` Renders)
- **`src/admin/pages/ProblemManagement.jsx:302,307,318,373` vs `src/admin/context/AdminDataContext.jsx:76-111`:** UI reads `item.submissionCount` (`undefined`) and `item.isLockedNormalEdit` (`undefined`), bypassing UI edit/override lock guards (`PATCH`/`DELETE` fails at backend with 400/409). `ProblemEditorModal` also lacks `leetcodeNumber`, `estimatedTime`, and `hint` fields, and `editProblem` drops the 3rd override-reason argument.
- **`src/admin/context/AdminDataContext.jsx:176` vs `backend/app/schemas/submission.py:155-186`:** Maps `dto.student_department`, which `AdminSubmissionItem` does not return.
- **`src/admin/pages/StudentManagement.jsx:395-422`:** Reads `selectedStudent.dailyLedger` and `selectedStudent.rejectedCount`, neither populated by `AdminDataContext` (`undefined rejected`).
- **`src/admin/pages/PointAdjustments.jsx:290`:** Renders `{row.adminRole}` which is omitted by `mapAdjustmentDto` and backend schema.
- **`src/admin/pages/Announcements.jsx:30,48,67,203`:** Renders `By {ann.createdBy}` (`undefined`), collects `scheduledFor` which `AdminDataContext` ignores on save, and has no UI trigger for `POST /admin/announcements/{id}/archive`.
- **`src/admin/pages/LeaderboardManagement.jsx:125`:** Reads `settings.frozenBy` and `settings.frozenAt`, which `AdminCompetitionSettingsItem` omits (`Finalized by undefined on — IST`).
- **`src/pages/Achievements.jsx:136`:** Reads `badge.currentValue` instead of `badge.progressCurrent` (`ChallengeContext.jsx:579`), rendering `/1`, `/3`, etc.
- **`src/pages/Rules.jsx:142`:** Uses `key={slot.hour}` on `time_bonus_intervals` items that have `id` and no `hour` field (React duplicate key warning).
- **`src/pages/Profile.jsx:109`:** Renders `#{currentRank}` without guarding `currentRank === null`.
- **`src/context/ChallengeContext.jsx:431`:** Checks `todayChallengeData.current_submission`, while backend `TodayChallengeData` returns `latest_submission` (saved by fallback to `submissionsByDay`). Also `XpNotificationToast` state `xpEvent` has no callers invoking `setXpEvent`.

### KI-013: Excel Bulk Import Stores `competition_day` in `leetcode_number`
- **Affected File:** `backend/app/services/admin_excel_service.py:699`
- **Cause:** Sets `leetcode_number=row.competition_day` when creating bulk-imported challenges because the spreadsheet template captures title, URL, difficulty, topic, and day number without a LeetCode problem number column.

### KI-014: Dead Attribute Assignment in `admin_governance_service.py`
- **Affected File:** `backend/app/services/admin_governance_service.py:872-873`
- **Cause:** Assigns `stu.current_streak` and `stu.longest_streak` directly onto `Student` ORM objects during date updates, though `students` has no such columns (harmless at runtime, values are discarded on commit).

### KI-015: `reset_clean_production_db.py` Credential Fallback & Missing `achievement_definitions` Seed
- **Affected File:** `backend/scripts/reset_clean_production_db.py:160-161`
- **Issues:**
  1. Contains a non-empty fallback password literal when `DECDASH_ADMIN_PASSWORD` is unset.
  2. Clears all operational tables except `achievement_definitions`, without seeding `achievement_definitions` on an empty DB.

### KI-016: Unmounted Dev Clock Router & Single-Process Rate Limiter
- `backend/app/api/v1/endpoints/admin_dev_clock.py` is excluded from `backend/app/api/v1/router.py` (`404` on `/api/v1/admin/dev-clock`).
- `backend/app/core/rate_limiter.py` keeps hit counters in process-local memory keyed only by `request.client.host`, so limits are not shared across multiple Uvicorn workers and do not parse forwarded proxy IP headers.

---

## 4. Low-Severity UI Hardcoding, Dead Code & Lint/Build Debt

1. **Hardcoded `30` / `December 2026` Copy Across UI:** `src/utils/dates.js` (`SEASON_CONFIG`), `src/components/dashboard/StatsCards.jsx:31-32` (`/30`), `src/components/dashboard/StreakIndicator.jsx:7,24` (reads static `SCORING_CONFIG.streakMilestones` instead of context `scoringConfig`, hardcodes `"Max 30-day streak milestone achieved!"`), `src/components/leaderboard/LeaderboardTable.jsx:159`, `src/pages/AllProblems.jsx:55`, `src/pages/Profile.jsx:298`, `src/pages/Rules.jsx`, `src/components/calendar/ChallengeDetailsModal.jsx:55,70`, `src/admin/pages/AdminDashboard.jsx:133,159`, `src/admin/pages/SubmissionManagement.jsx:160`, `src/components/navigation/Sidebar.jsx`, `src/components/navigation/navConfig.js`, `src/utils/submissionRules.js`, `src/utils/calendarStatus.js`, `src/data/mockAchievements.js`, and `index.html`.
2. **Dead Frontend Legacy / Mock Files (14 files unreachable from `src/App.jsx` / `src/main.jsx`):**
   - `src/services/{challengeService,leaderboardService,submissionService}.js`
   - `src/admin/services/adminService.js`
   - `src/serverMock/adminChallengeSchedule.js`
   - `src/utils/{challengeVisibility,leaderboard}.js`
   - `src/data/{mockAdminData,mockAdmins,mockNotifications,mockProblems,mockStudents,mockSubmissions}.js`
   - Unused template assets: `src/assets/{hero.png,react.svg,vite.svg}`
   - Dead exports in live utilities: `resetAllDemoStorage` + 10 obsolete mock keys in `src/utils/storage.js`; `evaluateAchievements` in `src/data/mockAchievements.js`; unused `streaks.js` helper path via `scoring.js`; unused `validateSubmissionPayload` in `submissionRules.js`.
3. **Oxlint Warnings (`13 warnings`, `0 errors`):** Across `src/hooks/useCountUp.js`, `src/admin/auth/AdminAuthContext.jsx`, `src/context/NotificationContext.jsx`, `src/context/AuthContext.jsx`, `src/admin/pages/CompetitionSettings.jsx`, `src/admin/pages/ScoringConfiguration.jsx`, `src/admin/context/AdminDataContext.jsx`, and `src/context/ChallengeContext.jsx` (`set-state-in-effect`, `only-export-components`, `exhaustive-deps`).
4. **Vite Bundle Warning:** Production build entry chunk `dist/assets/index-*.js` is `552.51 kB` (`172.25 kB` gzip), exceeding Vite's `500 kB` chunk warning threshold despite per-page lazy route chunks (`Dashboard-*.js`, `ProblemManagement-*.js`, etc.).
5. **Missing 1-to-1 Admin Messaging:** Students have a notification dropdown (`NotificationContext`), while Admins only have broadcast `Announcements` and a pending-submissions bell counter redirect (`AdminLayout`).
