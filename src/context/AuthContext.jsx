import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import {
  fetchCurrentStudent,
  getStoredAuthSession,
  loginAsDemoStudent,
  loginWithCredentials,
  logoutStudent,
  registerStudent,
  updateStudentProfile,
} from '../services/authService';
import { setDevSimulatedTimeOverride } from '../utils/dates';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    const session = getStoredAuthSession();
    return session?.user || null;
  });
  const [isBootLoading, setIsBootLoading] = useState(true);

  useEffect(() => {
    let active = true;
    (async () => {
      const verified = await fetchCurrentStudent();
      if (active) {
        setUser(verified);
        setIsBootLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  const login = useCallback(async (credentials) => {
    const result = await loginWithCredentials(credentials);
    if (result.ok) {
      setUser(result.user);
    }
    return result;
  }, []);

  const loginDemo = useCallback(async () => {
    const result = await loginAsDemoStudent();
    if (result.ok) {
      setUser(result.user);
    }
    return result;
  }, []);

  const register = useCallback(async (payload) => {
    const result = await registerStudent(payload);
    if (result.ok) {
      setUser(result.user);
    }
    return result;
  }, []);

  const updateProfile = useCallback(
    async (updates) => {
      if (!user) return { ok: false, error: 'Not authenticated' };
      const result = await updateStudentProfile(user.id, updates);
      if (result.ok) {
        setUser(result.user);
      }
      return result;
    },
    [user]
  );

  const logout = useCallback(async () => {
    await logoutStudent();
    setUser(null);
  }, []);

  const resetDemoAll = useCallback(async () => {
    setDevSimulatedTimeOverride(null);
    return loginDemo();
  }, [loginDemo]);

  const value = useMemo(
    () => ({
      user,
      isAuthenticated: Boolean(user),
      isBootLoading,
      login,
      loginDemo,
      register,
      updateProfile,
      logout,
      resetDemoAll,
    }),
    [user, isBootLoading, login, loginDemo, register, updateProfile, logout, resetDemoAll]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
