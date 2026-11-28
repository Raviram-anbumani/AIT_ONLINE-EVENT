from enum import StrEnum

from app.models.competition import CompetitionSettings


class AdminRole(StrEnum):
    SUPER_ADMIN = "super_admin"
    ADMIN = "admin"


class Permission(StrEnum):
    VIEW_DASHBOARD = "view_dashboard"
    MANAGE_PROBLEMS = "manage_problems"
    OVERRIDE_PUBLISHED_PROBLEM = "override_published_problem"
    REVIEW_SUBMISSIONS = "review_submissions"
    VIEW_STUDENTS = "view_students"
    MANAGE_STUDENT_STATUS = "manage_student_status"
    VIEW_LEADERBOARD = "view_leaderboard"
    FREEZE_LEADERBOARD = "freeze_leaderboard"
    EDIT_SCORING_CONFIG = "edit_scoring_config"
    PERFORM_POINT_ADJUSTMENTS = "perform_point_adjustments"
    MANAGE_ANNOUNCEMENTS = "manage_announcements"
    EDIT_COMPETITION_SETTINGS = "edit_competition_settings"
    VIEW_AUDIT_LOGS = "view_audit_logs"
    MANAGE_ADMIN_ACCOUNTS = "manage_admin_accounts"


ALL_PERMISSIONS: list[str] = [perm.value for perm in Permission]

BASE_ADMIN_PERMISSIONS: frozenset[str] = frozenset(
    {
        Permission.VIEW_DASHBOARD.value,
        Permission.MANAGE_PROBLEMS.value,
        Permission.REVIEW_SUBMISSIONS.value,
        Permission.VIEW_STUDENTS.value,
        Permission.VIEW_LEADERBOARD.value,
        Permission.MANAGE_ANNOUNCEMENTS.value,
    }
)


def get_admin_permissions(
    role: str,
    competition_settings: CompetitionSettings | None = None,
) -> list[str]:
    """Compute server-authoritative permission list for an admin role."""
    if role == AdminRole.SUPER_ADMIN.value:
        return list(ALL_PERMISSIONS)
    if role == AdminRole.ADMIN.value:
        perms = set(BASE_ADMIN_PERMISSIONS)
        if competition_settings and competition_settings.allow_admin_point_adjustments:
            perms.add(Permission.PERFORM_POINT_ADJUSTMENTS.value)
        return sorted(perms)
    return []


def has_permission(
    role: str,
    permission: str | Permission,
    competition_settings: CompetitionSettings | None = None,
) -> bool:
    """Check whether role is authorized for the given permission."""
    perm_value = permission.value if isinstance(permission, Permission) else permission
    if role == AdminRole.SUPER_ADMIN.value:
        return True
    if role == AdminRole.ADMIN.value:
        if perm_value == Permission.PERFORM_POINT_ADJUSTMENTS.value:
            return bool(
                competition_settings and competition_settings.allow_admin_point_adjustments
            )
        return perm_value in BASE_ADMIN_PERMISSIONS
    return False
