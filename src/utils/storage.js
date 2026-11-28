/**
 * LocalStorage persistence keys for Dec&Dash (Student + Admin mock backend layer).
 * Admin and Student authentication states use completely separate storage keys.
 */

export const STORAGE_KEYS = {
  // Student scoped keys
  AUTH_USER: 'dec_dash_auth_user_v2',
  REGISTERED_USERS: 'dec_dash_registered_users_v2',
  SUBMISSIONS: 'dec_dash_submissions_v2',
  LOGIN_DAYS: 'dec_dash_login_days_v2',
  ACTIVITIES: 'dec_dash_activities_v2',
  NOTIFICATIONS: 'dec_dash_notifications_v2',
  UNLOCKED_BADGE_IDS: 'dec_dash_unlocked_badges_v2',
  SIDEBAR_COLLAPSED: 'dec_dash_sidebar_collapsed_v1',

  // Shared mock backend tables (accessed through services)
  DEV_SIMULATED_TIME: 'dec_dash_dev_time_override_v2',
  CLUB_SCHEDULE: 'dec_dash_club_schedule_v1',
  SCORING_CONFIG: 'dec_dash_scoring_config_v1',
  COMPETITION_SETTINGS: 'dec_dash_competition_settings_v1',
  ADMIN_PEER_SUBMISSIONS: 'dec_dash_admin_peer_submissions_v1',
  STUDENT_STATUS_MAP: 'dec_dash_student_status_map_v1',
  POINT_ADJUSTMENTS: 'dec_dash_point_adjustments_v1',
  ANNOUNCEMENTS: 'dec_dash_announcements_v1',
  AUDIT_LOGS: 'dec_dash_audit_logs_v1',

  // Strictly separated Admin session keys
  ADMIN_AUTH: 'dec_dash_admin_auth_v1',
  ADMIN_SIDEBAR_COLLAPSED: 'dec_dash_admin_sidebar_collapsed_v1',
};

export function readStorage(key, fallback = null) {
  try {
    const raw = window.localStorage.getItem(key);
    if (raw === null) return fallback;
    return JSON.parse(raw);
  } catch (error) {
    console.warn(`Failed reading localStorage key "${key}":`, error);
    return fallback;
  }
}

export function writeStorage(key, value) {
  try {
    window.localStorage.setItem(key, JSON.stringify(value));
    return true;
  } catch (error) {
    console.warn(`Failed writing localStorage key "${key}":`, error);
    return false;
  }
}

export function removeStorage(key) {
  try {
    window.localStorage.removeItem(key);
  } catch (error) {
    console.warn(`Failed removing localStorage key "${key}":`, error);
  }
}

export function resetAllDemoStorage() {
  const preserve = new Set([
    STORAGE_KEYS.SIDEBAR_COLLAPSED,
    STORAGE_KEYS.ADMIN_SIDEBAR_COLLAPSED,
    STORAGE_KEYS.ADMIN_AUTH,
  ]);
  Object.values(STORAGE_KEYS).forEach((key) => {
    if (!preserve.has(key)) {
      removeStorage(key);
    }
  });
}
