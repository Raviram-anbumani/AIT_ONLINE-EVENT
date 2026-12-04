# Dec&Dash — REST API Reference

> **API Base Prefix:** `/api/v1` (OpenAPI spec at `/openapi.json`, Swagger UI at `/docs`, ReDoc at `/redoc`).
> **Count:** `64` unique OpenAPI paths (`77` registered route operations across `/api/v1/health` and 16 routers in `backend/app/api/v1/router.py`). One extra router file (`admin_dev_clock.py`) exists but is **unmounted**.

---

## 1. Conventions & Envelope Format

- **Response Envelope (`ApiResponse[T]`):**
  ```json
  { "success": true, "message": "...", "data": { ... } }
  ```
- **Error Envelope:**
  - `HTTPException`: `{ "success": false, "message": "..." }`
  - `422 Unprocessable Content`: `{ "success": false, "message": "field: error", "errors": [{ "loc": ["field"], "msg": "..." }] }`
  - `500 Internal Server Error`: `{ "success": false, "message": "An unexpected internal error occurred." }`
- **Authentication Schemes:**
  - `StudentBearerAuth`: Student JWT (`aud="decanddash-student"`) + active `auth_sessions` family check + `account_status == "active"`.
  - `AdminBearerAuth`: Admin JWT (`aud="decanddash-admin"`) + active `auth_sessions` family check + `is_active == true`.
  - Refresh tokens are accepted from request JSON body (`refresh_token`) **or** scoped `HttpOnly` cookie (`dec_dash_student_refresh` / `dec_dash_admin_refresh`).

---

## 2. Health & System

| Method | Path | Auth | Handler | Frontend Caller |
|---|---|---|---|---|
| `GET` | `/api/v1/health` | Public | `main.health_check` | Unused by UI (monitoring/CLI) |

---

## 3. Student Authentication (`/api/v1/auth/student`)

Rate limited (`25 req / 60s` per IP) on `/register` and `/login`.

| Method | Path | Auth | Request Body | Response `data` | Frontend Caller |
|---|---|---|---|---|---|
| `POST` | `/api/v1/auth/student/register` | Public | `StudentRegisterRequest` | `StudentAuthData` (`201`) | `src/services/authService.js` |
| `POST` | `/api/v1/auth/student/login` | Public | `StudentLoginRequest` | `StudentAuthData` (`200`) | `src/services/authService.js` |
| `POST` | `/api/v1/auth/student/refresh` | Public / Cookie | `RefreshTokenRequest` (opt) | `StudentAuthData` (`200`) | `src/services/apiClient.js` |
| `POST` | `/api/v1/auth/student/logout` | `StudentBearerAuth` | `RefreshTokenRequest` (opt) | `null` (`200`) | `src/services/authService.js` |
| `GET` | `/api/v1/auth/student/me` | `StudentBearerAuth` | — | `StudentMeData` (`200`) | `src/services/authService.js` |

---

## 4. Admin Authentication & RBAC (`/api/v1/auth/admin`)

Rate limited (`25 req / 60s` per IP) on `/login`.

| Method | Path | Auth / Role | Request Body | Response `data` | Frontend Caller |
|---|---|---|---|---|---|
| `POST` | `/api/v1/auth/admin/login` | Public | `AdminLoginRequest` | `AdminAuthData` (`200`) | `src/admin/auth/adminAuthService.js` |
| `POST` | `/api/v1/auth/admin/refresh` | Public / Cookie | `RefreshTokenRequest` (opt) | `AdminAuthData` (`200`) | `src/services/apiClient.js` |
| `POST` | `/api/v1/auth/admin/logout` | `AdminBearerAuth` | `RefreshTokenRequest` (opt) | `null` (`200`) | `src/admin/auth/adminAuthService.js` |
| `GET` | `/api/v1/auth/admin/me` | `AdminBearerAuth` | — | `AdminMeData` (`200`) | `src/admin/auth/adminAuthService.js` |
| `GET` | `/api/v1/auth/admin/rbac/admin-check` | `AdminBearerAuth` | — | `RbacStatusData` (`200`) | Unused by frontend |
| `GET` | `/api/v1/auth/admin/rbac/super-admin-check` | `super_admin` | — | `RbacStatusData` (`200`) | Unused by frontend |
| `GET` | `/api/v1/auth/admin/rbac/permission-adjustments-check` | `PERFORM_POINT_ADJUSTMENTS` | — | `RbacStatusData` (`200`) | Unused by frontend |

---

## 5. Student Competition, Submissions, Leaderboard & Notifications

All routes below require `StudentBearerAuth`.

| Method | Path | Query / Path Params | Request Body | Response `data` | Frontend Caller |
|---|---|---|---|---|---|
| `GET` | `/api/v1/student/competition` | — | — | `StudentCompetitionInfoData` | `ChallengeContext.jsx` |
| `GET` | `/api/v1/student/dashboard` | — | — | `StudentDashboardData` | `ChallengeContext.jsx` |
| `GET` | `/api/v1/student/scoring-config` | — | — | `ScoringConfigItem` | `ChallengeContext.jsx` |
| `GET` | `/api/v1/student/calendar` | — | — | `StudentCalendarData` | `ChallengeContext.jsx` |
| `GET` | `/api/v1/student/challenges` | `page`, `page_size`, `difficulty`, `status`, `order` | — | `PaginatedStudentChallengesData` | `ChallengeContext.jsx` |
| `GET` | `/api/v1/student/challenges/today` | — | — | `TodayChallengeData` | `ChallengeContext.jsx` |
| `GET` | `/api/v1/student/challenges/{challenge_id}` | `challenge_id` | — | `StudentChallengeDetailData` | Unused by frontend |
| `POST` | `/api/v1/student/daily-login` | — | — | `DailyLoginData` | `ChallengeContext.jsx` |
| `POST` | `/api/v1/student/achievements/mark-seen` | — | — | `dict[str, int]` | `ChallengeContext.jsx` |
| `GET` | `/api/v1/student/announcements` | — | — | `list[StudentAnnouncementItem]` | `ChallengeContext.jsx` |
| `GET` | `/api/v1/student/profile` | — | — | `StudentMeData` | Unused (uses `/auth/student/me`) |
| `PATCH` | `/api/v1/student/profile` | — | `StudentProfileUpdateRequest` | `StudentMeData` | `src/services/authService.js` |
| `GET` | `/api/v1/student/submissions` | `page`, `page_size`, `status`, `challenge_date`, `order` | — | `PaginatedStudentSubmissionsData` | `ChallengeContext.jsx` |
| `POST` | `/api/v1/student/submissions` | — | `StudentSubmitRequest` | `StudentSubmissionItem` (`201`) | `ChallengeContext.jsx` |
| `GET` | `/api/v1/student/submissions/{submission_id}` | `submission_id` | — | `StudentSubmissionItem` | Unused by frontend |
| `GET` | `/api/v1/student/leaderboard` | `page`, `page_size`, `department`, `year`, `search` | — | `PaginatedLeaderboardData` | `ChallengeContext.jsx` |
| `GET` | `/api/v1/student/notifications` | `page`, `page_size` | — | `PaginatedNotificationsData` | `NotificationContext.jsx` |
| `POST` | `/api/v1/student/notifications/{notification_id}/read` | `notification_id` | — | `StudentNotificationItem` | `NotificationContext.jsx` |
| `POST` | `/api/v1/student/notifications/read-all` | — | — | `dict[str, int]` | `NotificationContext.jsx` |
| `GET` | `/api/v1/student/point-transactions` | `page`, `page_size` | — | `PaginatedPointTransactionsData` | `ChallengeContext.jsx` |
| `GET` | `/api/v1/student/activities` | `limit` | — | `list[StudentActivityItem]` | `ChallengeContext.jsx` |

---

## 6. Admin Governance Endpoints (`/api/v1/admin/*`)

All routes below require `AdminBearerAuth` plus module permission check via `require_permission(...)` or `require_super_admin`.

### 6.1 Dashboard, Settings & Audit Logs
| Method | Path | Permission / Role | Params / Body | Response `data` | Frontend Caller |
|---|---|---|---|---|---|
| `GET` | `/api/v1/admin/dashboard` | `VIEW_DASHBOARD` | — | `AdminDashboardData` | `AdminDataContext.jsx` |
| `GET` | `/api/v1/admin/settings` | `VIEW_DASHBOARD` | — | `AdminCompetitionSettingsItem` | `AdminDataContext.jsx` |
| `PATCH` | `/api/v1/admin/settings` | `EDIT_COMPETITION_SETTINGS` | `AdminCompetitionSettingsUpdateRequest` | `AdminCompetitionSettingsItem` | `AdminDataContext.jsx` |
| `POST` | `/api/v1/admin/settings/preview-date-change` | `EDIT_COMPETITION_SETTINGS` | `AdminDateChangePreviewRequest` | `AdminDateChangePreviewData` | `AdminDataContext.jsx` |
| `GET` | `/api/v1/admin/audit-logs` | `VIEW_AUDIT_LOGS` | `admin_id`, `action`, `module`, `affected_record`, `date_from`, `date_to`, `order`, `page`, `page_size` | `PaginatedAdminAuditLogsData` | `AdminDataContext.jsx` |
| `GET` | `/api/v1/admin/audit-logs/{audit_log_id}` | `VIEW_AUDIT_LOGS` | `audit_log_id` | `AdminAuditLogItem` | Unused by frontend |

### 6.2 Challenge Schedule & Excel Bulk Upload
| Method | Path | Permission / Role | Params / Body | Response `data` | Frontend Caller |
|---|---|---|---|---|---|
| `GET` | `/api/v1/admin/challenges` | `MANAGE_PROBLEMS` | `day_number` (`1..366`), `challenge_date`, `difficulty`, `schedule_status`, `page`, `page_size` | `PaginatedAdminChallengesData` | `AdminDataContext.jsx` |
| `GET` | `/api/v1/admin/challenges/excel-template` | `MANAGE_PROBLEMS` | — | Binary `.xlsx` download | `AdminDataContext.jsx` |
| `POST` | `/api/v1/admin/challenges/bulk-upload/preview` | `MANAGE_PROBLEMS` | `multipart/form-data`: `file` | `AdminExcelImportPreviewData` | `AdminDataContext.jsx` |
| `POST` | `/api/v1/admin/challenges/bulk-upload/commit` | `MANAGE_PROBLEMS` | `multipart/form-data`: `file`, `conflict_mode`, `skip_invalid_rows` | `AdminExcelImportCommitResult` (`201`) | `AdminDataContext.jsx` |
| `GET` | `/api/v1/admin/challenges/{challenge_id}` | `MANAGE_PROBLEMS` | `challenge_id` | `AdminChallengeItem` | Unused by frontend |
| `POST` | `/api/v1/admin/challenges` | `MANAGE_PROBLEMS` | `AdminChallengeCreateRequest` | `AdminChallengeItem` (`201`) | `AdminDataContext.jsx` |
| `PATCH` | `/api/v1/admin/challenges/{challenge_id}` | `MANAGE_PROBLEMS` (+ override if active/past) | `AdminChallengeUpdateRequest` | `AdminChallengeItem` | `AdminDataContext.jsx` |
| `PUT` | `/api/v1/admin/challenges/{challenge_id}` | `MANAGE_PROBLEMS` (shares handler with `PATCH`) | `AdminChallengeUpdateRequest` | `AdminChallengeItem` | Unused (uses `PATCH`) |
| `DELETE` | `/api/v1/admin/challenges/{challenge_id}` | `MANAGE_PROBLEMS` | `challenge_id` | `null` | `AdminDataContext.jsx` |

### 6.3 Submissions Verification Queue
| Method | Path | Permission / Role | Params / Body | Response `data` | Frontend Caller |
|---|---|---|---|---|---|
| `GET` | `/api/v1/admin/submissions` | `REVIEW_SUBMISSIONS` | `page`, `page_size`, `status`, `challenge_date`, `challenge_id`, `sort` | `PaginatedAdminSubmissionsData` | `AdminDataContext.jsx` |
| `GET` | `/api/v1/admin/submissions/{submission_id}` | `REVIEW_SUBMISSIONS` | `submission_id` | `AdminSubmissionItem` | Unused by frontend |
| `POST` | `/api/v1/admin/submissions/{submission_id}/accept` | `REVIEW_SUBMISSIONS` | Optional accept payload (`Payload`) | `AdminSubmissionItem` | `AdminDataContext.jsx` |
| `POST` | `/api/v1/admin/submissions/{submission_id}/reject` | `REVIEW_SUBMISSIONS` | `AdminRejectSubmissionRequest` | `AdminSubmissionItem` | `AdminDataContext.jsx` |

### 6.4 Students & Leaderboard
| Method | Path | Permission / Role | Params / Body | Response `data` | Frontend Caller |
|---|---|---|---|---|---|
| `GET` | `/api/v1/admin/students` | `VIEW_STUDENTS` | `search`, `department`, `year`, `account_status`, `sort`, `order`, `page`, `page_size` | `PaginatedAdminStudentsData` | `AdminDataContext.jsx` |
| `GET` | `/api/v1/admin/students/{student_id}` | `VIEW_STUDENTS` | `student_id`, `submissions_page`, `submissions_page_size` | `AdminStudentDetailData` | Unused by frontend |
| `PATCH` | `/api/v1/admin/students/{student_id}` | `MANAGE_STUDENT_STATUS` | `AdminStudentUpdateRequest` | `AdminStudentListItem` | Unused by frontend |
| `POST` | `/api/v1/admin/students/{student_id}/suspend` | `MANAGE_STUDENT_STATUS` | `AdminStudentStatusChangeRequest` | `AdminStudentListItem` | `AdminDataContext.jsx` |
| `POST` | `/api/v1/admin/students/{student_id}/reactivate` | `MANAGE_STUDENT_STATUS` | `AdminStudentStatusChangeRequest` | `AdminStudentListItem` | `AdminDataContext.jsx` |
| `GET` | `/api/v1/admin/leaderboard` | `VIEW_LEADERBOARD` | `page`, `page_size`, `department`, `year`, `account_status`, `search` | `PaginatedLeaderboardData` | `AdminDataContext.jsx` |
| `POST` | `/api/v1/admin/leaderboard/freeze` | `FREEZE_LEADERBOARD` | `AdminFreezeLeaderboardRequest` | `PaginatedLeaderboardData` | `AdminDataContext.jsx` |

### 6.5 Scoring Rules, Point Adjustments & Announcements
| Method | Path | Permission / Role | Params / Body | Response `data` | Frontend Caller |
|---|---|---|---|---|---|
| `GET` | `/api/v1/admin/scoring-config` | `VIEW_DASHBOARD` | — | `ScoringConfigItem` | `AdminDataContext.jsx` |
| `POST` | `/api/v1/admin/scoring-config` | `EDIT_SCORING_CONFIG` | `AdminScoringConfigCreateRequest` | `ScoringConfigItem` (`201`) | `AdminDataContext.jsx` |
| `GET` | `/api/v1/admin/scoring-config/versions` | `VIEW_DASHBOARD` | — | `list[ScoringConfigItem]` | Unused by frontend |
| `GET` | `/api/v1/admin/scoring-config/{version}` | `VIEW_DASHBOARD` | `version` | `ScoringConfigItem` | Unused by frontend |
| `POST` | `/api/v1/admin/scoring-config/{version}/activate` | `EDIT_SCORING_CONFIG` | `version` | `ScoringConfigItem` | Unused by `ScoringConfiguration.jsx` (`AdminDataContext` exposes method) |
| `POST` | `/api/v1/admin/scoring-config/recalculate/preview` | `EDIT_SCORING_CONFIG` | — | `AdminScoringRecalculatePreviewData` | Unused by `ScoringConfiguration.jsx` |
| `POST` | `/api/v1/admin/scoring-config/recalculate` | `EDIT_SCORING_CONFIG` | `AdminScoringRecalculateRequest` | `AdminScoringRecalculatePreviewData` | `AdminDataContext.jsx` |
| `GET` | `/api/v1/admin/point-adjustments` | `VIEW_DASHBOARD` | `student_id`, `page`, `page_size` | `PaginatedAdminPointAdjustmentsData` | `AdminDataContext.jsx` |
| `GET` | `/api/v1/admin/point-adjustments/{adjustment_id}` | `VIEW_DASHBOARD` | `adjustment_id` | `AdminPointAdjustmentItem` | Unused by frontend |
| `POST` | `/api/v1/admin/point-adjustments` | `PERFORM_POINT_ADJUSTMENTS` | `AdminPointAdjustmentCreateRequest` | `AdminPointAdjustmentItem` (`201`) | `AdminDataContext.jsx` |
| `GET` | `/api/v1/admin/announcements` | `MANAGE_ANNOUNCEMENTS` | `status`, `page`, `page_size` | `PaginatedAdminAnnouncementsData` | `AdminDataContext.jsx` |
| `GET` | `/api/v1/admin/announcements/{announcement_id}` | `MANAGE_ANNOUNCEMENTS` | `announcement_id` | `AdminAnnouncementItem` | Unused by frontend |
| `POST` | `/api/v1/admin/announcements` | `MANAGE_ANNOUNCEMENTS` | `AdminAnnouncementCreateRequest` | `AdminAnnouncementItem` (`201`) | `AdminDataContext.jsx` |
| `PATCH` | `/api/v1/admin/announcements/{announcement_id}` | `MANAGE_ANNOUNCEMENTS` | `AdminAnnouncementUpdateRequest` | `AdminAnnouncementItem` | `AdminDataContext.jsx` |
| `POST` | `/api/v1/admin/announcements/{announcement_id}/publish` | `MANAGE_ANNOUNCEMENTS` | `announcement_id` | `AdminAnnouncementItem` | `AdminDataContext.jsx` |
| `POST` | `/api/v1/admin/announcements/{announcement_id}/archive` | `MANAGE_ANNOUNCEMENTS` | `announcement_id` | `AdminAnnouncementItem` | Unused by `Announcements.jsx` |
| `DELETE` | `/api/v1/admin/announcements/{announcement_id}` | `MANAGE_ANNOUNCEMENTS` | `announcement_id` | `null` | `AdminDataContext.jsx` |

---

## 7. Unmounted Endpoint & Known API Contract Mismatches

1. **Unmounted Router (`backend/app/api/v1/endpoints/admin_dev_clock.py`):** Defines `GET /api/v1/admin/dev-clock` and `POST /api/v1/admin/dev-clock`, but is **not** included in `backend/app/api/v1/router.py` (requests return `404`).
2. **`GET /api/v1/student/point-transactions` Serialization Bug:** `StudentPointTransactionItem.scoring_config_version` (`backend/app/schemas/notifications.py:32`) is typed as `int` instead of `int | None`, causing HTTP `500` when a student has a manual adjustment transaction (`scoring_config_version=None`).
3. **`AdminChallengeItem` vs `ProblemManagement.jsx`:** `ProblemManagement.jsx` reads `item.submissionCount` and `item.isLockedNormalEdit`, whereas `AdminDataContext.mapChallengeDto` creates `submissionStats` and does not set either field.
4. **`AdminSubmissionItem` vs `AdminDataContext.jsx`:** `AdminSubmissionItem` omits `student_department`; `mapSubmissionDto` reads `dto.student_department` (`undefined`).
5. **`AdminAuthData` / `AdminMeData` vs `adminAuthService.js`:** Backend places `permissions` on `res.data.permissions`; `adminAuthService.js` calls `mapAdminDto(res?.data?.admin)`, leaving `adminUser.permissions` as `[]`.
6. **`Announcements.jsx` vs `AdminDataContext`:** `Announcements.jsx` collects `scheduledFor` and renders `ann.createdBy`, but `AdminDataContext` omits `scheduled_for` on create/update and backend returns `created_by_admin_id` without creator name.
7. **`CompetitionSettings` vs `LeaderboardManagement.jsx`:** Backend `AdminCompetitionSettingsItem` has no `frozen_by` / `frozen_at`, causing `Finalized by undefined on — IST`.
8. **`ScoringConfigItem.time_bonus_intervals` vs `Rules.jsx`:** Interval items use `id` (`startTime`, `endTime`, `label`, `bonus`) with no `hour` field; `Rules.jsx:142` uses `key={slot.hour}` (`undefined`).
9. **Page-1 Only Fetches:** Most list calls in `ChallengeContext.jsx` and `AdminDataContext.jsx` fetch only `page=1` (`page_size=50` or `100`), truncating data once entity counts exceed 100.
