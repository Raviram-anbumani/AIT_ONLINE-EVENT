import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { apiRequest } from '../services/apiClient';
import { useAuth } from './AuthContext';

const NotificationContext = createContext(null);

function mapNotificationDto(dto) {
  return {
    id: dto.id,
    type: dto.type,
    title: dto.title,
    message: dto.message,
    timestamp: dto.created_at,
    read: Boolean(dto.is_read),
    link: dto.link || '/dashboard',
  };
}

function NotificationProviderInner({ user, children }) {
  const [notifications, setNotifications] = useState([]);

  const refreshNotifications = useCallback(async () => {
    if (!user) {
      setNotifications([]);
      return;
    }
    try {
      const res = await apiRequest('/student/notifications?page=1&page_size=50', {
        scope: 'student',
      });
      const items = res?.data?.items || [];
      setNotifications(items.map(mapNotificationDto));
    } catch {
      // Keep existing list on transient network error
    }
  }, [user]);

  useEffect(() => {
    refreshNotifications();
  }, [refreshNotifications]);

  const addNotification = useCallback(({ type = 'quest', title, message, link = '/dashboard' }) => {
    const nextItem = {
      id: `notif-local-${Date.now()}`,
      type,
      title,
      message,
      timestamp: new Date().toISOString(),
      read: false,
      link,
    };
    setNotifications((prev) => [nextItem, ...prev]);
  }, []);

  const markAsRead = useCallback(async (id) => {
    setNotifications((prev) => prev.map((n) => (n.id === id ? { ...n, read: true } : n)));
    if (String(id).startsWith('notif-local-')) return;
    try {
      await apiRequest(`/student/notifications/${id}/read`, {
        scope: 'student',
        method: 'POST',
      });
    } catch {
      // Ignore if already read or transient failure
    }
  }, []);

  const markAllAsRead = useCallback(async () => {
    setNotifications((prev) => prev.map((n) => ({ ...n, read: true })));
    try {
      await apiRequest('/student/notifications/read-all', {
        scope: 'student',
        method: 'POST',
      });
    } catch {
      // Ignore transient failure
    }
  }, []);

  const unreadCount = useMemo(
    () => notifications.filter((n) => !n.read).length,
    [notifications]
  );

  const value = useMemo(
    () => ({
      notifications,
      unreadCount,
      addNotification,
      markAsRead,
      markAllAsRead,
      refreshNotifications,
    }),
    [notifications, unreadCount, addNotification, markAsRead, markAllAsRead, refreshNotifications]
  );

  return <NotificationContext.Provider value={value}>{children}</NotificationContext.Provider>;
}

export function NotificationProvider({ children }) {
  const { user } = useAuth();
  return (
    <NotificationProviderInner key={user?.id || 'guest'} user={user}>
      {children}
    </NotificationProviderInner>
  );
}

export function useNotifications() {
  const ctx = useContext(NotificationContext);
  if (!ctx) throw new Error('useNotifications must be used inside NotificationProvider');
  return ctx;
}
