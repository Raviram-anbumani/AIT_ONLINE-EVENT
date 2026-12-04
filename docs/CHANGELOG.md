# Dec&Dash — Change History (`CHANGELOG.md`)

> **Factual Record:** Every entry below reflects commits observed directly in `git log --stat -n 30` and current repository state.

---

## Working Tree State (Post-`256d07b`)
- `M backend/decanddash_dev.db` — Active SQLite development database updated during local runtime usage (`12` challenges, `3` students, `1` admin, `2` scoring config versions, `3` submissions, `11` point transactions, `17` audit logs).
- Addition of comprehensive handover documentation under `docs/` and updated root `README.md`.

---

## `[256d07b]` — `2026-11-29 00:08:45 +0530` (`Version 1 completed`)
**Author:** `Raviram-anbumani` (`53` files changed, `+5047 / -773` lines)

- **Dynamic Competition Duration & Migration `0005`:**
  - Added `backend/alembic/versions/20261128_0005_dynamic_challenge_day_range.py`, expanding `challenges.day_number` range check from `1..30` to `1..366`.
  - Updated `Challenge` model (`backend/app/models/challenge.py`), admin challenge endpoints/schemas (`admin_challenges.py`, `admin_management.py`), and frontend date utilities (`src/utils/dates.js`, `ChallengeCalendarGrid.jsx`, `ChallengeDetailsModal.jsx`, `SubmissionCountdown.jsx`, `DashboardHero.jsx`) to display exact calendar dates and dynamic season length.
- **Excel Bulk Problem Upload:**
  - Added `openpyxl` backend service (`backend/app/services/admin_excel_service.py`), template download (`GET /admin/challenges/excel-template`), preview/commit API endpoints (`admin_challenges.py`), `ExcelBulkUploadModal.jsx`, and comprehensive tests (`backend/tests/test_excel_bulk_upload.py`).
- **Dynamic Daily Login Reward & Config Synchronization:**
  - Updated scoring/login/challenge/settings propagation (`admin_governance_service.py`, `competition_service.py`, `scoring_service.py`, `AdminDataContext.jsx`, `ChallengeContext.jsx`, `LoginRewardIndicator.jsx`, `ScoringConfiguration.jsx`, `CompetitionSettings.jsx`).
  - Added integration suites `backend/tests/test_student_admin_sync_e2e.py` and `backend/tests/test_system_wide_config_integration.py`.
- **Clean Reset Script & Router Adjustment:**
  - Added `backend/scripts/reset_clean_production_db.py` for clean database resets and single-admin initialization.
  - Removed `admin_dev_clock` router mount from `backend/app/api/v1/router.py` and updated `test_dev_clock.py`.
  - Updated `backend/decanddash_dev.db` and created `backend/decanddash_dev.db.bak`.

---

## `[edc932c]` — `2026-11-28 21:43:26 +0530` (`Changes 2`)
**Author:** `Raviram-anbumani`

- Added development clock controller (`backend/app/core/dev_clock.py`) and temporary `admin_dev_clock.py` router mount (later unmounted in `256d07b`).
- Updated submission window and competition validation (`submission_service.py`, `competition_service.py`, `admin_governance_service.py`, `dependencies.py`).
- Added dev-clock and lifecycle integration tests (`test_dev_clock.py`, `test_end_to_end_lifecycle.py`) and SQLite backup `backend/decanddash_dev_backup_20261128_182206.db`.

---

## `[10d1b4c]` — `2026-11-28 18:20:46 +0530` (`Initial commit`)
**Author:** `Raviram-anbumani` (`220` files)

- Initialized full-stack codebase combining the React 19 + Vite 8 + Tailwind CSS 4 frontend (`src/`) and FastAPI + SQLAlchemy 2.x + Alembic backend (`backend/`).
- Included Alembic migrations `20261128_0001` through `20261128_0004` (`18` tables + `alembic_version`), Argon2id auth + domain-separated JWTs + `auth_sessions` refresh rotation, RBAC (`rbac.py`), scoring engine, leaderboard/notifications, dev seed scripts, production `.env.*.example` templates, `backend/DEPLOYMENT.md`, `PROJECT_PROGRESS.md`, and backend Pytest suite.
