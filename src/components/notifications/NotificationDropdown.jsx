import { AnimatePresence, motion } from 'framer-motion';
import { Award, Bell, CheckCheck, CheckCircle2, Clock, Sparkles, XCircle } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useNotifications } from '../../context/NotificationContext';
import { formatTimestamp } from '../../utils/dates';

const NOTIF_ICON_MAP = {
  quest: { icon: Sparkles, bg: 'bg-[#EEE9FF]', color: 'text-[#7357E8]' },
  accepted: { icon: CheckCircle2, bg: 'bg-[#E5F8F0]', color: 'text-[#1E8E68]' },
  points: { icon: Sparkles, bg: 'bg-[#FFF5D9]', color: 'text-[#A26E00]' },
  pending: { icon: Clock, bg: 'bg-[#FFF5D9]', color: 'text-[#A26E00]' },
  achievement: { icon: Award, bg: 'bg-[#EEE9FF]', color: 'text-[#7357E8]' },
  rejected: { icon: XCircle, bg: 'bg-[#FFEBE9]', color: 'text-[#C8433E]' },
};

export function NotificationDropdown() {
  const { notifications, unreadCount, markAsRead, markAllAsRead } = useNotifications();
  const [open, setOpen] = useState(false);
  const containerRef = useRef(null);
  const navigate = useNavigate();

  useEffect(() => {
    const handleOutside = (e) => {
      if (containerRef.current && !containerRef.current.contains(e.target)) {
        setOpen(false);
      }
    };
    document.addEventListener('mousedown', handleOutside);
    return () => document.removeEventListener('mousedown', handleOutside);
  }, []);

  const handleSelect = (item) => {
    markAsRead(item.id);
    setOpen(false);
    if (item.link) {
      navigate(item.link);
    }
  };

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        aria-label="Open notifications"
        className="relative flex h-10 w-10 items-center justify-center rounded-xl border border-[#E9E9F2] bg-white text-[#252640] transition hover:border-[#7357E8]/40 hover:bg-[#F6F7FC]"
      >
        <Bell className="h-4.5 w-4.5 text-[#5741C8]" />
        {unreadCount > 0 && (
          <span className="absolute -top-1 -right-1 flex h-5 min-w-5 items-center justify-center rounded-full bg-[#FF8B86] px-1 text-[10px] font-extrabold text-white shadow-sm">
            {unreadCount > 9 ? '9+' : unreadCount}
          </span>
        )}
      </button>

      <AnimatePresence>
        {open && (
          <motion.div
            initial={{ opacity: 0, y: 8, scale: 0.97 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 6, scale: 0.97 }}
            transition={{ duration: 0.16 }}
            className="absolute right-0 z-40 mt-2 w-80 sm:w-96 overflow-hidden rounded-2xl border border-[#E9E9F2] bg-white shadow-xl shadow-[#252640]/10"
          >
            <div className="flex items-center justify-between border-b border-[#E9E9F2] bg-[#F6F7FC] px-4 py-3">
              <div>
                <h3 className="text-sm font-bold text-[#252640]">Notifications</h3>
                <p className="text-[11px] text-[#777B98]">
                  {unreadCount > 0 ? `${unreadCount} unread updates` : 'All caught up!'}
                </p>
              </div>
              {unreadCount > 0 && (
                <button
                  type="button"
                  onClick={markAllAsRead}
                  className="inline-flex items-center gap-1 rounded-lg bg-white px-2.5 py-1 text-xs font-semibold text-[#7357E8] border border-[#E9E9F2] transition hover:bg-[#EEE9FF]"
                >
                  <CheckCheck className="h-3.5 w-3.5" />
                  Mark all read
                </button>
              )}
            </div>

            <div className="max-h-88 divide-y divide-[#E9E9F2] overflow-y-auto">
              {notifications.length === 0 ? (
                <div className="p-6 text-center text-sm text-[#777B98]">
                  No notifications yet.
                </div>
              ) : (
                notifications.map((item) => {
                  const style = NOTIF_ICON_MAP[item.type] || NOTIF_ICON_MAP.quest;
                  const Icon = style.icon;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => handleSelect(item)}
                      className={`flex w-full items-start gap-3 px-4 py-3 text-left transition hover:bg-[#F6F7FC] ${
                        !item.read ? 'bg-[#EEE9FF]/30' : 'bg-white'
                      }`}
                    >
                      <div
                        className={`mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl ${style.bg} ${style.color}`}
                      >
                        <Icon className="h-4 w-4" />
                      </div>
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center justify-between gap-2">
                          <p className="truncate text-xs font-bold text-[#252640]">
                            {item.title}
                          </p>
                          {!item.read && (
                            <span className="h-2 w-2 shrink-0 rounded-full bg-[#7357E8]" />
                          )}
                        </div>
                        <p className="mt-0.5 text-xs leading-relaxed text-[#777B98]">
                          {item.message}
                        </p>
                        <p className="mt-1 text-[10px] font-medium text-[#777B98]/80">
                          {formatTimestamp(item.timestamp)}
                        </p>
                      </div>
                    </button>
                  );
                })
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
