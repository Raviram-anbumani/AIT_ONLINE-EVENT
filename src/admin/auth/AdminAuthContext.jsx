import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import {
  fetchCurrentAdmin,
  getStoredAdminSession,
  loginAdminWithCredentials,
  logoutAdminSession,
} from './adminAuthService';

const AdminAuthContext = createContext(null);

export function AdminAuthProvider({ children }) {
  const [adminUser, setAdminUser] = useState(() => {
    const session = getStoredAdminSession();
    return session?.admin || null;
  });
  const [isAdminBootLoading, setIsAdminBootLoading] = useState(true);

  useEffect(() => {
    let active = true;
    (async () => {
      const verified = await fetchCurrentAdmin();
      if (active) {
        setAdminUser(verified);
        setIsAdminBootLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  const login = useCallback(async (credentials) => {
    const result = await loginAdminWithCredentials(credentials);
    if (result.ok) {
      setAdminUser(result.admin);
    }
    return result;
  }, []);

  const logout = useCallback(async () => {
    await logoutAdminSession();
    setAdminUser(null);
  }, []);

  const value = useMemo(
    () => ({
      adminUser,
      isAdminAuthenticated: Boolean(adminUser),
      isAdminBootLoading,
      login,
      logout,
    }),
    [adminUser, isAdminBootLoading, login, logout]
  );

  return <AdminAuthContext.Provider value={value}>{children}</AdminAuthContext.Provider>;
}

export function useAdminAuth() {
  const ctx = useContext(AdminAuthContext);
  if (!ctx) throw new Error('useAdminAuth must be used inside AdminAuthProvider');
  return ctx;
}
