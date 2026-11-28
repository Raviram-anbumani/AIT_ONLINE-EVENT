/**
 * Isolated Admin authentication service backed by FastAPI `/api/v1/auth/admin/*`.
 * Strictly separated from student authService and `decdash_student_tokens_v1`.
 */

import {
  apiRequest,
  clearStoredTokens,
  getStoredTokens,
  setStoredTokens,
} from '../../services/apiClient';
import { removeStorage, STORAGE_KEYS, writeStorage } from '../../utils/storage';

export function mapAdminDto(dto) {
  if (!dto) return null;
  return {
    id: dto.id,
    name: dto.name,
    email: dto.email,
    role: dto.role,
    title: dto.title,
    department: dto.department,
    avatarColor: dto.avatar_color ?? dto.avatarColor ?? '#5741C8',
    isActive: dto.is_active ?? true,
    permissions: dto.permissions || [],
  };
}

export function getStoredAdminSession() {
  const tokens = getStoredTokens('admin');
  if (!tokens?.accessToken) return null;
  try {
    const raw = window.localStorage.getItem(STORAGE_KEYS.ADMIN_AUTH);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    return parsed?.admin ? parsed : null;
  } catch {
    return null;
  }
}

export async function fetchCurrentAdmin() {
  const tokens = getStoredTokens('admin');
  if (!tokens?.accessToken) {
    removeStorage(STORAGE_KEYS.ADMIN_AUTH);
    return null;
  }
  try {
    const res = await apiRequest('/auth/admin/me', { scope: 'admin' });
    const admin = mapAdminDto(res?.data?.admin);
    if (admin) {
      writeStorage(STORAGE_KEYS.ADMIN_AUTH, { admin, remember: tokens.remember });
    }
    return admin;
  } catch {
    clearStoredTokens('admin');
    removeStorage(STORAGE_KEYS.ADMIN_AUTH);
    return null;
  }
}

export async function loginAdminWithCredentials({ email, password, remember = false }) {
  try {
    const res = await apiRequest('/auth/admin/login', {
      scope: 'admin',
      method: 'POST',
      auth: false,
      body: {
        email: (email || '').trim().toLowerCase(),
        password,
        remember: Boolean(remember),
      },
    });
    const tokens = res?.data?.tokens;
    const admin = mapAdminDto(res?.data?.admin);
    if (!tokens?.access_token || !admin) {
      return { ok: false, error: 'Invalid server response during admin login.' };
    }
    setStoredTokens('admin', tokens, remember);
    writeStorage(STORAGE_KEYS.ADMIN_AUTH, { admin, remember });
    return { ok: true, admin };
  } catch (err) {
    return {
      ok: false,
      error:
        err?.message ||
        'Invalid administrator credentials. Please verify your email and password.',
    };
  }
}

export async function logoutAdminSession() {
  const tokens = getStoredTokens('admin');
  try {
    if (tokens?.accessToken) {
      await apiRequest('/auth/admin/logout', {
        scope: 'admin',
        method: 'POST',
        body: tokens.refreshToken ? { refresh_token: tokens.refreshToken } : {},
      });
    }
  } catch {
    // Best-effort server revocation
  } finally {
    clearStoredTokens('admin');
    removeStorage(STORAGE_KEYS.ADMIN_AUTH);
  }
}
