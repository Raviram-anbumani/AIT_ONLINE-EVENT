/**
 * Student authentication & profile service backed by FastAPI `/api/v1/auth/student/*`.
 * Keeps student tokens strictly isolated from admin tokens.
 */

import {
  apiRequest,
  clearStoredTokens,
  getStoredTokens,
  setStoredTokens,
} from './apiClient';
import { removeStorage, STORAGE_KEYS, writeStorage } from '../utils/storage';

export const DEMO_AUTH_HINT = {
  identifier: 'raviram.23bit@svce.ac.in',
  regNo: '23BITXXX',
  password: 'decdash2026',
};

export function mapStudentDto(dto) {
  if (!dto) return null;
  return {
    id: dto.id,
    name: dto.name,
    regNo: dto.reg_no ?? dto.regNo,
    email: dto.email,
    college: dto.college || 'SVCE',
    department: dto.department,
    year: dto.year,
    leetcodeUsername: dto.leetcode_username ?? dto.leetcodeUsername ?? '',
    avatarColor: dto.avatar_color ?? dto.avatarColor ?? '#7357E8',
    accountStatus: dto.account_status ?? dto.accountStatus ?? 'active',
    isCurrentUser: true,
  };
}

export function getStoredAuthSession() {
  const tokens = getStoredTokens('student');
  if (!tokens?.accessToken) return null;
  try {
    const raw = window.localStorage.getItem(STORAGE_KEYS.AUTH_USER);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    return parsed?.user ? parsed : null;
  } catch {
    return null;
  }
}

export async function fetchCurrentStudent() {
  const tokens = getStoredTokens('student');
  if (!tokens?.accessToken) {
    removeStorage(STORAGE_KEYS.AUTH_USER);
    return null;
  }
  try {
    const res = await apiRequest('/auth/student/me', { scope: 'student' });
    const user = mapStudentDto(res?.data?.student);
    if (user) {
      writeStorage(STORAGE_KEYS.AUTH_USER, { user, remember: tokens.remember });
    }
    return user;
  } catch {
    clearStoredTokens('student');
    removeStorage(STORAGE_KEYS.AUTH_USER);
    return null;
  }
}

export async function loginWithCredentials({ identifier, password, remember = true }) {
  try {
    const res = await apiRequest('/auth/student/login', {
      scope: 'student',
      method: 'POST',
      auth: false,
      body: {
        identifier: (identifier || '').trim(),
        password,
        remember: Boolean(remember),
      },
    });
    const tokens = res?.data?.tokens;
    const user = mapStudentDto(res?.data?.student);
    if (!tokens?.access_token || !user) {
      return { ok: false, error: 'Invalid server response during login.' };
    }
    setStoredTokens('student', tokens, remember);
    writeStorage(STORAGE_KEYS.AUTH_USER, { user, remember });
    return { ok: true, user };
  } catch (err) {
    return {
      ok: false,
      error: err?.message || 'Unable to sign in. Please check your credentials.',
    };
  }
}

export async function loginAsDemoStudent() {
  return loginWithCredentials({
    identifier: DEMO_AUTH_HINT.identifier,
    password: DEMO_AUTH_HINT.password,
    remember: true,
  });
}

export async function registerStudent(payload) {
  try {
    const res = await apiRequest('/auth/student/register', {
      scope: 'student',
      method: 'POST',
      auth: false,
      body: {
        name: payload.name.trim(),
        reg_no: payload.regNo.trim().toUpperCase(),
        email: payload.email.trim().toLowerCase(),
        college: payload.college?.trim() || 'SVCE',
        department: payload.department.trim(),
        year: payload.year.trim(),
        leetcode_username: payload.leetcodeUsername?.trim() || null,
        password: payload.password,
        confirm_password: payload.confirmPassword ?? payload.password,
      },
    });
    const tokens = res?.data?.tokens;
    const user = mapStudentDto(res?.data?.student);
    if (!tokens?.access_token || !user) {
      return { ok: false, error: 'Invalid server response during registration.' };
    }
    setStoredTokens('student', tokens, true);
    writeStorage(STORAGE_KEYS.AUTH_USER, { user, remember: true });
    return { ok: true, user };
  } catch (err) {
    return {
      ok: false,
      error: err?.message || 'Could not complete registration.',
    };
  }
}

export async function updateStudentProfile(_userId, updates) {
  try {
    const res = await apiRequest('/student/profile', {
      scope: 'student',
      method: 'PATCH',
      body: {
        name: updates.name?.trim(),
        college: updates.college?.trim(),
        department: updates.department?.trim(),
        year: updates.year?.trim(),
        leetcode_username: updates.leetcodeUsername?.trim(),
      },
    });
    const user = mapStudentDto(res?.data?.student);
    if (!user) {
      return { ok: false, error: 'Could not update profile.' };
    }
    const tokens = getStoredTokens('student');
    writeStorage(STORAGE_KEYS.AUTH_USER, { user, remember: tokens?.remember ?? true });
    return { ok: true, user };
  } catch (err) {
    return { ok: false, error: err?.message || 'Could not update profile.' };
  }
}

export async function logoutStudent() {
  const tokens = getStoredTokens('student');
  try {
    if (tokens?.accessToken) {
      await apiRequest('/auth/student/logout', {
        scope: 'student',
        method: 'POST',
        body: tokens.refreshToken ? { refresh_token: tokens.refreshToken } : {},
      });
    }
  } catch {
    // Best-effort server revocation; always clear local state
  } finally {
    clearStoredTokens('student');
    removeStorage(STORAGE_KEYS.AUTH_USER);
  }
}
