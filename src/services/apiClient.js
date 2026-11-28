/**
 * Centralized HTTP API client for Dec&Dash FastAPI backend.
 * Keeps student and admin JWT token storage strictly isolated.
 */

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/+$/, '') || '/api/v1';

const STUDENT_TOKEN_KEY = 'decdash_student_tokens_v1';
const ADMIN_TOKEN_KEY = 'decdash_admin_tokens_v1';

const refreshPromises = {
  student: null,
  admin: null,
};

export class ApiError extends Error {
  constructor(message, status = 500, payload = null) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.payload = payload;
  }
}

function getTokenStorageKey(scope) {
  return scope === 'admin' ? ADMIN_TOKEN_KEY : STUDENT_TOKEN_KEY;
}

export function getStoredTokens(scope) {
  try {
    const raw = window.localStorage.getItem(getTokenStorageKey(scope));
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    return parsed?.accessToken ? parsed : null;
  } catch {
    return null;
  }
}

export function setStoredTokens(scope, tokens, remember = true) {
  try {
    if (!tokens?.access_token && !tokens?.accessToken) {
      window.localStorage.removeItem(getTokenStorageKey(scope));
      return;
    }
    const payload = {
      accessToken: tokens.access_token || tokens.accessToken,
      refreshToken: tokens.refresh_token || tokens.refreshToken || null,
      remember: Boolean(remember),
    };
    window.localStorage.setItem(getTokenStorageKey(scope), JSON.stringify(payload));
  } catch {
    // Ignore storage quota errors
  }
}

export function clearStoredTokens(scope) {
  try {
    window.localStorage.removeItem(getTokenStorageKey(scope));
  } catch {
    // Ignore storage errors
  }
}

export function extractErrorMessage(payload, fallback = 'Request failed. Please try again.') {
  if (!payload) return fallback;
  if (typeof payload === 'string') return payload;
  if (typeof payload.detail === 'string') return payload.detail;
  if (Array.isArray(payload.detail) && payload.detail.length > 0) {
    const first = payload.detail[0];
    if (typeof first?.msg === 'string') return first.msg;
  }
  if (typeof payload.message === 'string' && payload.message) return payload.message;
  return fallback;
}

async function performRefresh(scope) {
  if (refreshPromises[scope]) {
    return refreshPromises[scope];
  }

  const run = (async () => {
    const tokens = getStoredTokens(scope);
    const refreshEndpoint =
      scope === 'admin' ? '/auth/admin/refresh' : '/auth/student/refresh';

    const res = await fetch(`${API_BASE_URL}${refreshEndpoint}`, {
      method: 'POST',
      credentials: 'include',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(
        tokens?.refreshToken ? { refresh_token: tokens.refreshToken } : {}
      ),
    });

    if (!res.ok) {
      clearStoredTokens(scope);
      return null;
    }

    const json = await res.json().catch(() => null);
    const newTokens = json?.data?.tokens || json?.data;
    if (!newTokens?.access_token) {
      clearStoredTokens(scope);
      return null;
    }

    setStoredTokens(scope, newTokens, tokens?.remember ?? true);
    return newTokens.access_token;
  })();

  refreshPromises[scope] = run;
  try {
    return await run;
  } finally {
    refreshPromises[scope] = null;
  }
}

export async function apiRequest(
  path,
  {
    scope = 'student',
    method = 'GET',
    body = undefined,
    auth = true,
    retryOn401 = true,
    responseType = 'json',
    headers = {},
  } = {}
) {
  const url = path.startsWith('http')
    ? path
    : `${API_BASE_URL}${path.startsWith('/') ? path : `/${path}`}`;

  const reqHeaders = {
    Accept: responseType === 'blob' ? '*/*' : 'application/json',
    ...headers,
  };

  if (body !== undefined && !(body instanceof FormData)) {
    reqHeaders['Content-Type'] = 'application/json';
  }

  if (auth) {
    const tokens = getStoredTokens(scope);
    if (tokens?.accessToken) {
      reqHeaders.Authorization = `Bearer ${tokens.accessToken}`;
    }
  }

  const res = await fetch(url, {
    method,
    credentials: 'include',
    headers: reqHeaders,
    body:
      body === undefined
        ? undefined
        : body instanceof FormData
        ? body
        : JSON.stringify(body),
  });

  if (res.status === 401 && auth && retryOn401) {
    const refreshedToken = await performRefresh(scope);
    if (refreshedToken) {
      return apiRequest(path, {
        scope,
        method,
        body,
        auth,
        retryOn401: false,
        responseType,
        headers,
      });
    }
  }

  if (!res.ok) {
    const errJson = await res.json().catch(() => null);
    throw new ApiError(
      extractErrorMessage(errJson, `Request failed with status ${res.status}.`),
      res.status,
      errJson
    );
  }

  if (responseType === 'blob') {
    return res.blob();
  }

  return res.json().catch(() => null);
}
