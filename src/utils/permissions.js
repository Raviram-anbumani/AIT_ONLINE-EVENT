/**
 * Centralized Role-Based Access Control (RBAC) for Dec&Dash Admin Console.
 * Frontend checks guard UI and demo services; FastAPI enforces permissions server-side in Phase 2.
 */

export const ADMIN_ROLES = {
  SUPER_ADMIN: 'super_admin',
  ADMIN: 'admin',
};

export const ROLE_LABELS = {
  [ADMIN_ROLES.SUPER_ADMIN]: 'Administrator',
  [ADMIN_ROLES.ADMIN]: 'Administrator',
};

export const PERMISSIONS = {
  VIEW_DASHBOARD: 'view_dashboard',
  MANAGE_PROBLEMS: 'manage_problems',
  OVERRIDE_PUBLISHED_PROBLEM: 'override_published_problem',
  REVIEW_SUBMISSIONS: 'review_submissions',
  VIEW_STUDENTS: 'view_students',
  MANAGE_STUDENT_STATUS: 'manage_student_status',
  VIEW_LEADERBOARD: 'view_leaderboard',
  FREEZE_LEADERBOARD: 'freeze_leaderboard',
  EDIT_SCORING_CONFIG: 'edit_scoring_config',
  PERFORM_POINT_ADJUSTMENTS: 'perform_point_adjustments',
  MANAGE_ANNOUNCEMENTS: 'manage_announcements',
  EDIT_COMPETITION_SETTINGS: 'edit_competition_settings',
  VIEW_AUDIT_LOGS: 'view_audit_logs',
  MANAGE_ADMIN_ACCOUNTS: 'manage_admin_accounts',
};

const BASE_ADMIN_PERMISSIONS = new Set([
  PERMISSIONS.VIEW_DASHBOARD,
  PERMISSIONS.MANAGE_PROBLEMS,
  PERMISSIONS.REVIEW_SUBMISSIONS,
  PERMISSIONS.VIEW_STUDENTS,
  PERMISSIONS.VIEW_LEADERBOARD,
  PERMISSIONS.MANAGE_ANNOUNCEMENTS,
]);

export function hasPermission(adminUser, permission, competitionSettings = null) {
  if (!adminUser) return false;
  if (permission === PERMISSIONS.PERFORM_POINT_ADJUSTMENTS) {
    if (competitionSettings && competitionSettings.allowAdminPointAdjustments === false) {
      return false;
    }
  }
  if (adminUser.role === ADMIN_ROLES.SUPER_ADMIN) {
    return true;
  }
  if (adminUser.role === ADMIN_ROLES.ADMIN) {
    if (permission === PERMISSIONS.PERFORM_POINT_ADJUSTMENTS) {
      return Boolean(competitionSettings?.allowAdminPointAdjustments);
    }
    return BASE_ADMIN_PERMISSIONS.has(permission);
  }
  return false;
}

export function getAdminRoleLabel(role) {
  return ROLE_LABELS[role] || 'Admin';
}
