# Dec&Dash — Database Reference

> **Schema Authority:** SQLAlchemy 2.x models in `backend/app/models/` and Alembic migrations in `backend/alembic/versions/` (`20261128_0001` through `20261128_0005`).

---

## 1. Engine Support & Runtime Status

| Aspect | Production Target | Active Local Dev Runtime |
|---|---|---|
| **Database Engine** | MySQL 8.0+ (`InnoDB`, `utf8mb4`, `utf8mb4_unicode_ci`) | SQLite file (`backend/decanddash_dev.db`) |
| **Driver / Config** | `pymysql` + `cryptography` (`MYSQL_TABLE_ARGS`) | Python built-in `sqlite3` |
| **Timestamp Storage** | `DATETIME(fsp=6)` normalized to UTC (`UTCDateTime`) | Naive `DATETIME` normalized to UTC (`UTCDateTime`) |
| **Alembic Revision** | `20261128_0005` (`alembic upgrade head --sql` verified) | `20261128_0005 (head)` (live tables verified) |
| **Table Count** | `18` application tables + `alembic_version` (`19` total) | `18` application tables + `alembic_version` (`19` total) |

---

## 2. Entity-Relationship Diagram

```mermaid
erDiagram
    admins ||--o{ auth_sessions : "owns admin sessions (CASCADE)"
    admins ||--o{ competition_settings : "freezes (SET NULL)"
    admins ||--o{ scoring_configs : "creates/updates/activates (SET NULL)"
    admins ||--o{ challenges : "creates/updates (SET NULL)"
    admins ||--o{ announcements : "creates/updates (SET NULL)"
    admins ||--o{ submissions : "reviews (SET NULL)"
    admins ||--o{ point_adjustments : "issues (RESTRICT)"
    admins ||--o{ point_transactions : "relates to (SET NULL)"
    admins ||--o{ audit_logs : "recorded actor (SET NULL)"

    students ||--o{ auth_sessions : "owns student sessions (CASCADE)"
    students ||--o{ submissions : "submits (RESTRICT)"
    students ||--o{ daily_logins : "logs in daily (RESTRICT)"
    students ||--o{ streak_milestone_awards : "earns streaks (RESTRICT)"
    students ||--o{ point_transactions : "ledger entries (RESTRICT)"
    students ||--o{ point_adjustments : "adjusted (RESTRICT)"
    students ||--o{ student_achievements : "unlocks (RESTRICT)"
    students ||--o{ notifications : "receives (RESTRICT)"
    students ||--o{ student_activities : "activity feed (RESTRICT)"
    students ||--o{ leaderboard_snapshots : "ranked in (RESTRICT)"

    challenges ||--o{ submissions : "receives (RESTRICT)"
    submissions ||--o{ point_transactions : "generates (RESTRICT)"
    scoring_configs ||--o{ submissions : "scored by version (SET NULL)"
    scoring_configs ||--o{ daily_logins : "scored by version (SET NULL)"
    scoring_configs ||--o{ streak_milestone_awards : "scored by version (SET NULL)"
    scoring_configs ||--o{ point_transactions : "scored by version (SET NULL)"
    point_transactions ||--|| point_adjustments : "backs adjustment (RESTRICT)"
    achievement_definitions ||--o{ student_achievements : "defines badge (RESTRICT)"
    announcements ||--o{ notifications : "broadcasts (SET NULL)"
    auth_sessions ||--o{ auth_sessions : "parent rotation (SET NULL)"
```

---

## 3. Complete Table Reference (All 19 Tables)

> Column nullability, types, primary keys (`PK`), foreign keys (`FK`), unique constraints (`UQ`), indexes (`IX`), and check constraints (`CK`) below are extracted directly from SQLAlchemy metadata and Alembic migrations.

### 3.1 `admins`
Stores administrator accounts.

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | `VARCHAR(36)` | `NO` | PK (UUID) |
| `name` | `VARCHAR(120)` | `NO` | Display name |
| `email` | `VARCHAR(255)` | `NO` | Normalized lowercase; `uq_admins_email` |
| `password_hash` | `VARCHAR(255)` | `NO` | Argon2id hash |
| `role` | `VARCHAR(20)` | `NO` | `super_admin` or `admin` |
| `title` | `VARCHAR(120)` | `NO` | Job title |
| `department` | `VARCHAR(120)` | `NO` | Department |
| `avatar_color` | `VARCHAR(16)` | `NO` | Hex color (default `#5741C8`) |
| `is_active` | `BOOLEAN` | `NO` | Soft enable/disable |
| `created_at` | `DATETIME(6)` | `NO` | UTC timestamp |
| `updated_at` | `DATETIME(6)` | `NO` | UTC timestamp |
| `last_login_at` | `DATETIME(6)` | `YES` | Last login UTC |

- **Constraints & Indexes:** `PK(id)`, `UQ uq_admins_email(email)`, `IX ix_admins_role_active(role, is_active)`, `CK ck_admins_role: role IN ('super_admin', 'admin')`.

### 3.2 `students`
Stores registered student participants.

| Column | Type | Null | Default / Notes |
|---|---|---|---|
| `id` | `VARCHAR(36)` | `NO` | PK (UUID) |
| `name` | `VARCHAR(120)` | `NO` | Student full name |
| `reg_no` | `VARCHAR(32)` | `NO` | Registration number; `uq_students_reg_no` |
| `email` | `VARCHAR(255)` | `NO` | Email; `uq_students_email` |
| `college` | `VARCHAR(120)` | `NO` | Default `SVCE` |
| `department` | `VARCHAR(120)` | `NO` | Department |
| `year` | `VARCHAR(40)` | `NO` | Academic year |
| `leetcode_username` | `VARCHAR(80)` | `NO` | LeetCode handle (`NOT NULL`) |
| `password_hash` | `VARCHAR(255)` | `NO` | Argon2id hash |
| `avatar_color` | `VARCHAR(16)` | `NO` | Hex color (default `#7357E8`) |
| `account_status` | `VARCHAR(20)` | `NO` | Server default `active` (`active`/`suspended`) |
| `is_demo` | `BOOLEAN` | `NO` | Demo flag |
| `created_at` | `DATETIME(6)` | `NO` | UTC timestamp |
| `updated_at` | `DATETIME(6)` | `NO` | UTC timestamp |
| `last_login_at` | `DATETIME(6)` | `YES` | Last login UTC |

- **Constraints & Indexes:** `PK(id)`, `UQ uq_students_email(email)`, `UQ uq_students_reg_no(reg_no)`, `IX ix_students_leetcode_username(leetcode_username)`, `IX ix_students_account_status(account_status)`, `CK ck_students_account_status: account_status IN ('active', 'suspended')`.

### 3.3 `auth_sessions`
Persistent refresh-token rotation tree with session-family reuse detection (added in `20261128_0002`).

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | `VARCHAR(36)` | `NO` | PK (UUID) |
| `family_id` | `VARCHAR(36)` | `NO` | Session family UUID |
| `parent_session_id` | `VARCHAR(36)` | `YES` | FK -> `auth_sessions.id` (`SET NULL`) |
| `account_type` | `VARCHAR(16)` | `NO` | `'student'` or `'admin'` |
| `student_id` | `VARCHAR(36)` | `YES` | FK -> `students.id` (`CASCADE`) |
| `admin_id` | `VARCHAR(36)` | `YES` | FK -> `admins.id` (`CASCADE`) |
| `refresh_token_hash` | `VARCHAR(128)` | `NO` | HMAC-SHA256 digest (`uq_auth_sessions_refresh_token_hash`) |
| `remember_me` | `BOOLEAN` | `NO` | Extended TTL toggle |
| `device_label` | `VARCHAR(160)` | `YES` | Truncated User-Agent |
| `ip_address` | `VARCHAR(64)` | `YES` | Client IP |
| `expires_at` | `DATETIME(6)` | `NO` | Refresh expiry UTC |
| `last_used_at` | `DATETIME(6)` | `YES` | Last activity UTC |
| `rotated_at` | `DATETIME(6)` | `YES` | Non-null once rotated |
| `revoked_at` | `DATETIME(6)` | `YES` | Non-null once revoked |
| `revoked_reason` | `VARCHAR(120)` | `YES` | e.g., `logout`, `refresh_token_reuse_detected` |
| `created_at` | `DATETIME(6)` | `NO` | UTC timestamp |

- **Constraints & Indexes:** `PK(id)`, `UQ uq_auth_sessions_refresh_token_hash(refresh_token_hash)`, `IX ix_auth_sessions_family_id(family_id)`, `IX ix_auth_sessions_student_active(student_id, revoked_at)`, `IX ix_auth_sessions_admin_active(admin_id, revoked_at)`, `IX ix_auth_sessions_expires_at(expires_at)`, `CK ck_auth_sessions_account_type`, `CK ck_auth_sessions_account_owner` (XOR owner invariant).

### 3.4 `competition_settings`
Singleton competition configuration record.

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | `VARCHAR(36)` | `NO` | PK (UUID or `"dec-dash-2026"`) |
| `competition_name` | `VARCHAR(120)` | `NO` | Event title |
| `tagline` | `VARCHAR(255)` | `NO` | Subtitle |
| `start_date` | `DATE` | `NO` | Day 1 date |
| `end_date` | `DATE` | `NO` | Final day date |
| `conclusion_date` | `DATE` | `NO` | Wrap-up/conclusion date (`>= end_date`) |
| `winner_announcement_period` | `VARCHAR(160)` | `NO` | Display text |
| `timezone` | `VARCHAR(64)` | `NO` | e.g., `Asia/Kolkata` |
| `submission_window_start` | `TIME` | `NO` | Daily window open time |
| `submission_window_end` | `TIME` | `NO` | Daily window close time |
| `registration_enabled` | `BOOLEAN` | `NO` | Gates `POST /auth/student/register` |
| `event_status` | `VARCHAR(20)` | `NO` | `'setup'`, `'active'`, or `'completed'` |
| `allow_admin_point_adjustments` | `BOOLEAN` | `NO` | Permits `admin` role point adjustments |
| `leaderboard_frozen` | `BOOLEAN` | `NO` | Freezes standings |
| `frozen_at` | `DATETIME(6)` | `YES` | Freeze timestamp UTC |
| `frozen_by_admin_id` | `VARCHAR(36)` | `YES` | FK -> `admins.id` (`SET NULL`) |
| `created_at` / `updated_at` | `DATETIME(6)` | `NO` | UTC timestamps |

- **Constraints:** `PK(id)`, `CK ck_competition_settings_date_range: start_date <= end_date`, `CK ck_competition_settings_conclusion_date: end_date <= conclusion_date`, `CK ck_competition_settings_event_status: event_status IN ('setup', 'active', 'completed')`.

### 3.5 `scoring_configs`
Versioned scoring configuration rules; at most one row can hold `active_slot = 1`.

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | `VARCHAR(36)` | `NO` | PK |
| `version` | `INTEGER` | `NO` | Strictly increasing (`uq_scoring_configs_version`) |
| `easy_points` / `medium_points` / `hard_points` | `INTEGER` | `NO` | Non-negative (`>= 0`) |
| `login_points` | `INTEGER` | `NO` | Daily login reward (`>= 0`) |
| `completion_bonus` | `INTEGER` | `NO` | Season completion bonus (`>= 0`) |
| `completion_bonus_enabled` | `BOOLEAN` | `NO` | Added in `0004`, server default `false` |
| `streak_milestones_json` | `JSON` | `NO` | List of `{ days, bonus, label }` |
| `time_bonus_intervals_json` | `JSON` | `NO` | List of `{ id, startTime, endTime, label, bonus }` |
| `is_active` | `BOOLEAN` | `NO` | Active flag (`ix_scoring_configs_is_active`) |
| `active_slot` | `SMALLINT` | `YES` | `1` if active else `NULL` (`uq_scoring_configs_single_active`) |
| `created_at` / `updated_at` / `activated_at` | `DATETIME(6)` | `NO/NO/YES` | UTC (`activated_at` added in `0004`) |
| `created_by_admin_id` / `updated_by_admin_id` / `activated_by_admin_id` | `VARCHAR(36)` | `YES` | FK -> `admins.id` (`SET NULL`) |

- **Constraints:** `uq_scoring_configs_version`, `uq_scoring_configs_single_active`, `ix_scoring_configs_is_active`, `ck_scoring_configs_active_slot_sync: (is_active = 1 AND active_slot = 1) OR (is_active = 0 AND active_slot IS NULL)`, plus 5 non-negative point checks.

### 3.6 `challenges`
Daily LeetCode challenge schedule (`1..366` days after migration `0005`).

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | `VARCHAR(36)` | `NO` | PK |
| `day_number` | `INTEGER` | `NO` | `uq_challenges_day_number`; `1 <= day_number <= 366` |
| `challenge_date` | `DATE` | `NO` | `uq_challenges_challenge_date` |
| `title` | `VARCHAR(200)` | `NO` | Problem title |
| `leetcode_number` | `INTEGER` | `NO` | Problem number |
| `slug` | `VARCHAR(180)` | `NO` | `ix_challenges_slug` |
| `leetcode_url` | `VARCHAR(500)` | `NO` | Canonical `https://leetcode.com/problems/<slug>/` |
| `difficulty` | `VARCHAR(16)` | `NO` | `'Easy'`, `'Medium'`, `'Hard'` |
| `topic` | `VARCHAR(120)` | `NO` | Category tag |
| `estimated_time` | `VARCHAR(40)` | `NO` | Display duration |
| `summary` / `hint` / `internal_notes` | `TEXT` | `NO` | Details & hints |
| `schedule_status` | `VARCHAR(20)` | `NO` | Default `'scheduled'` (`'scheduled'` / `'draft'`) |
| `created_by_admin_id` / `updated_by_admin_id` | `VARCHAR(36)` | `YES` | FK -> `admins.id` (`SET NULL`; `created_by_admin_id` added in `0004`) |
| `created_at` / `updated_at` | `DATETIME(6)` | `NO` | UTC timestamps |

- **Constraints & Indexes:** `uq_challenges_day_number`, `uq_challenges_challenge_date`, `ix_challenges_slug`, `ix_challenges_status_day`, `ck_challenges_day_number_range (1..366)`, `ck_challenges_difficulty`, `ck_challenges_schedule_status`.

### 3.7 `submissions`
Student LeetCode submission attempts and review state.

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | `VARCHAR(36)` | `NO` | PK |
| `student_id` | `VARCHAR(36)` | `NO` | FK -> `students.id` (`RESTRICT`) |
| `challenge_id` | `VARCHAR(36)` | `NO` | FK -> `challenges.id` (`RESTRICT`) |
| `competition_day` | `INTEGER` | `NO` | `CK: 1..30` (**Known Issue: not updated in `0005`**) |
| `leetcode_username` | `VARCHAR(80)` | `NO` | Snapshot of username |
| `submission_url` | `VARCHAR(500)` | `NO` | Normalized submission URL |
| `leetcode_submission_id` | `VARCHAR(64)` | `YES` | `uq_submissions_leetcode_submission_id` |
| `status` | `VARCHAR(20)` | `NO` | `'pending'`, `'accepted'`, `'rejected'` |
| `accepted_day_lock` | `INTEGER` | `YES` | `competition_day` when accepted else `NULL` |
| `submitted_at` | `DATETIME(6)` | `NO` | Authoritative UTC time |
| `within_window` / `window_override_approved` | `BOOLEAN` | `NO` | Window flags |
| `override_reason` / `rejection_reason` / `reviewer_note` | `TEXT` | `YES` | `rejection_reason` added in `0003` |
| `reviewed_at` | `DATETIME(6)` | `YES` | Review time UTC |
| `reviewed_by_admin_id` | `VARCHAR(36)` | `YES` | FK -> `admins.id` (`SET NULL`) |
| `attempt_number` | `INTEGER` | `NO` | `>= 1` |
| `awarded_difficulty_points` / `awarded_time_bonus` | `INTEGER` | `NO` | Snapshot awarded points |
| `scoring_config_version` | `INTEGER` | `YES` | FK -> `scoring_configs.version` (`SET NULL`) |
| `is_demo` | `BOOLEAN` | `NO` | Demo marker |
| `created_at` / `updated_at` | `DATETIME(6)` | `NO` | UTC timestamps |

- **Constraints & Indexes:** `uq_submissions_student_day_attempt(student_id, competition_day, attempt_number)`, `uq_submissions_one_accepted_per_day(student_id, accepted_day_lock)`, `uq_submissions_leetcode_submission_id(leetcode_submission_id)`, `ck_submissions_accepted_day_lock_sync`, `ck_submissions_competition_day (1..30)`, `ck_submissions_attempt_number`, `ck_submissions_status`, and 6 indexes (`status_day`, `status_submitted_at`, `student_day`, `student_submitted_at`, `challenge_status`, `submitted_at`).

### 3.8 `daily_logins`, `streak_milestone_awards`, `point_transactions`, `point_adjustments`

| Table | Purpose | Key Columns & Constraints |
|---|---|---|
| `daily_logins` | One login credit per student/day | PK `id`; FK `student_id` (`RESTRICT`), `scoring_config_version` (`SET NULL`); UQ `(student_id, competition_day)`; CK `competition_day 1..30` (**not raised in `0005`**), `awarded_points >= 0`; IX `competition_day`. |
| `streak_milestone_awards` | One award per milestone tier/student | PK `id`; FK `student_id` (`RESTRICT`), `scoring_config_version` (`SET NULL`); UQ `(student_id, milestone_days)`; CK `milestone_days >= 1`, `awarded_points >= 0`. |
| `point_transactions` | Immutable append-only points ledger | PK `id`; FK `student_id` (`RESTRICT`), `related_submission_id` (`RESTRICT`), `related_admin_id` (`SET NULL`), `scoring_config_version` (`SET NULL`); UQ `idempotency_key`; CK `transaction_type` in 8 types, `competition_day` (`NULL` or `1..30`, **not raised in `0005`**); IX `(student_id, created_at)`, `transaction_type`. |
| `point_adjustments` | Admin audit details linked 1:1 to ledger | PK `id`; FK `student_id` (`RESTRICT`), `admin_id` (`RESTRICT`), `point_transaction_id` (`RESTRICT`); UQ `point_transaction_id`; CK `amount != 0`; IX `admin_id`, `(student_id, created_at)`. |

`point_transactions.transaction_type` allowed values:
`challenge_difficulty`, `time_bonus`, `daily_login`, `streak_bonus`, `completion_bonus`, `manual_adjustment`, `reversal`, `correction`.

### 3.9 Remaining Tables (`achievements`, `announcements`, `notifications`, `student_activities`, `leaderboard_snapshots`, `audit_logs`, `alembic_version`)

| Table | Purpose | Key Constraints & Relationships |
|---|---|---|
| `achievement_definitions` | Badge definitions (PK `VARCHAR(64)`) | CK `target >= 1`, `metric IN ('solvedCount', 'longestStreak', 'hardSolved')`. Seeded with 8 badges in `seed_data.py`. |
| `student_achievements` | Unlocked badges per student | FK `student_id` (`RESTRICT`), `badge_id` (`RESTRICT`); UQ `(student_id, badge_id)`; IX `(student_id, seen)`. |
| `announcements` | Club announcements (`draft`/`published`/`archived`) | Status check & `archived_at`/`updated_by_admin_id` added in `0004`; FK `created_by_admin_id` / `updated_by_admin_id` -> `admins.id` (`SET NULL`); IX `(status, published_at)`. |
| `notifications` | Per-student notification items | FK `student_id` (`RESTRICT`), `announcement_id` -> `announcements.id` (`SET NULL`); UQ `(student_id, announcement_id)`; IX `(student_id, is_read, created_at)`. |
| `student_activities` | Student recent activity timeline | FK `student_id` (`RESTRICT`); IX `(student_id, created_at)`. |
| `leaderboard_snapshots` | Frozen / daily ranking snapshots | FK `student_id` (`RESTRICT`); UQ `(competition_day, student_id, is_final)`; CK `competition_day 1..31` (**not raised in `0005`**), `rank_position >= 1`; IX `(competition_day, is_final, rank_position)`. |
| `audit_logs` | Immutable admin governance trail | FK `admin_id` -> `admins.id` (`SET NULL`); IX `admin_id`, `action`, `module`, `created_at`. |
| `alembic_version` | Alembic migration pointer | `version_num VARCHAR(32)` PK (`20261128_0005` at HEAD). |

---

## 4. Alembic Migration Chain

1. **`20261128_0001` (`initial_database_schema`):** Creates 17 core tables (`admins`, `students`, `achievement_definitions`, `competition_settings`, `scoring_configs`, `challenges`, `announcements`, `submissions`, `daily_logins`, `streak_milestone_awards`, `point_transactions`, `point_adjustments`, `student_achievements`, `notifications`, `student_activities`, `leaderboard_snapshots`, `audit_logs`) with MySQL `InnoDB`/`utf8mb4` options.
2. **`20261128_0002` (`add_auth_sessions`):** Creates `auth_sessions` with family tracking, parent FK, and XOR owner check constraint.
3. **`20261128_0003` (`stage4_submission_review_fields`):** Adds `submissions.rejection_reason` and two submission indexes (`ix_submissions_status_submitted_at`, `ix_submissions_student_submitted_at`).
4. **`20261128_0004` (`stage5_scoring_and_admin_fields`):** Adds `challenges.created_by_admin_id`, `announcements.archived_at` + `updated_by_admin_id` + expands status check to `'archived'`, `scoring_configs.completion_bonus_enabled` + `activated_at` + `created_by_admin_id` + `activated_by_admin_id`, and `point_transactions.competition_day` (`NULL` or `1..30`).
5. **`20261128_0005` (`dynamic_challenge_day_range`):** Raises `challenges.ck_challenges_day_number_range` from `1..30` to `1..366`. Uses `op.batch_alter_table("challenges")` on SQLite and `DROP CHECK` / `CREATE CHECK` on MySQL. *(Note: `submissions`, `daily_logins`, `point_transactions`, and `leaderboard_snapshots` still keep `<= 30` / `<= 31` constraints.)*

---

## 5. Active Development Database Inspection (`backend/decanddash_dev.db`)

Verified read-only snapshot of `backend/decanddash_dev.db` as of `2026-11-29`:
- All `19` tables exist; `alembic_version` is at `20261128_0005`.
- Observed non-empty tables: `admins` (`1`), `students` (`3`), `competition_settings` (`1`), `scoring_configs` (`2` rows — v1 inactive with `login_points=2`, v2 active with `login_points=5`), `challenges` (`12`), `achievement_definitions` (`8`), `auth_sessions` (`8`), `daily_logins` (`4`), `submissions` (`3`), `point_transactions` (`11`), `point_adjustments` (`1`), `student_achievements` (`3`), `notifications` (`3`), `student_activities` (`7`), `audit_logs` (`17`).
- Observed empty tables: `announcements` (`0`), `leaderboard_snapshots` (`0`), `streak_milestone_awards` (`0`).

*(Verification note: Running `alembic upgrade head --sql` confirms MySQL DDL generation compiles with exit code `0`; `pytest` (`92 passed`) runs every test on isolated SQLite DBs migrated from scratch via Alembic `command.upgrade(cfg, "head")`. Live MySQL 8.0 execution remains unverified locally until `backend/.env` is configured.)*
