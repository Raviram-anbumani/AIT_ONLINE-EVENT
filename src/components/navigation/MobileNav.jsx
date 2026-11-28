import { AnimatePresence, motion } from 'framer-motion';
import { LogOut, Menu, Sparkles, X } from 'lucide-react';
import { NavLink } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import { useChallenges } from '../../context/ChallengeContext';
import { formatCalendarCardDate, formatCompetitionCountdownText } from '../../utils/dates';
import { BrandLogo } from '../common/BrandLogo';
import { StudentAvatar } from '../common/StudentAvatar';
import { NAV_ITEMS } from './navConfig';

export function MobileDrawer({ open, onClose }) {
  const { user, logout } = useAuth();
  const { competitionInfo, totalDays, competitionCountdown } = useChallenges();
  const isEnded = Boolean(competitionCountdown?.isEnded || competitionInfo?.status === 'completed');
  const seasonLabel =
    competitionInfo?.start_date && competitionInfo?.end_date
      ? `${formatCalendarCardDate(competitionInfo.start_date)} – ${formatCalendarCardDate(
          competitionInfo.end_date
        )}`
      : `${totalDays || 30}-Day Season`;

  return (
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
            className="fixed inset-0 bg-[#252640]/35 backdrop-blur-xs"
          />
          <motion.aside
            initial={{ x: '-100%' }}
            animate={{ x: 0 }}
            exit={{ x: '-100%' }}
            transition={{ type: 'spring', stiffness: 320, damping: 32 }}
            className="relative flex h-full w-76 max-w-[85vw] flex-col bg-white shadow-2xl"
          >
            <div className="flex h-16 items-center justify-between border-b border-[#E9E9F2] px-4">
              <BrandLogo size="sm" />
              <button
                type="button"
                onClick={onClose}
                aria-label="Close navigation menu"
                className="rounded-xl p-1.5 text-[#777B98] hover:bg-[#F0F1FA]"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="px-4 pt-4">
              <div className="flex items-center gap-2 rounded-xl bg-[#EEE9FF] px-3 py-2 text-xs font-bold text-[#5741C8]">
                <Sparkles className="h-3.5 w-3.5 text-[#7357E8]" />
                <span>{seasonLabel}</span>
              </div>
            </div>

            <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-3">
              {NAV_ITEMS.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.path}
                    to={item.path}
                    onClick={onClose}
                    className={({ isActive }) =>
                      `flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-semibold transition ${
                        isActive
                          ? 'bg-[#7357E8] text-white shadow-sm'
                          : 'text-[#777B98] hover:bg-[#F0F1FA] hover:text-[#252640]'
                      }`
                    }
                  >
                    <Icon className="h-4.5 w-4.5" />
                    <span>{item.label}</span>
                  </NavLink>
                );
              })}
            </nav>

            <div className="border-t border-[#E9E9F2] p-4 space-y-3">
              <div className="rounded-xl bg-[#F6F7FC] px-3 py-2 text-xs">
                {isEnded ? (
                  <span className="font-bold text-[#5741C8]">Competition Ended</span>
                ) : (
                  <>
                    <span className="font-semibold text-[#777B98]">
                      {competitionCountdown?.phase === 'upcoming'
                        ? 'Competition starts in '
                        : 'Competition ends in '}
                    </span>
                    <span className="font-bold text-[#5741C8] tabular-nums">
                      {formatCompetitionCountdownText(competitionCountdown)}
                    </span>
                  </>
                )}
              </div>

              <div className="flex items-center gap-3">
                <StudentAvatar name={user?.name} color={user?.avatarColor} size="sm" />
                <div className="min-w-0 flex-1">
                  <p className="truncate text-xs font-bold text-[#252640]">{user?.name}</p>
                  <p className="truncate text-[11px] text-[#777B98]">{user?.regNo}</p>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    onClose();
                    logout();
                  }}
                  className="inline-flex items-center gap-1 rounded-xl border border-[#E9E9F2] px-2.5 py-1.5 text-xs font-semibold text-[#C8433E] hover:bg-[#FFEBE9]"
                >
                  <LogOut className="h-3.5 w-3.5" />
                  Logout
                </button>
              </div>
            </div>
          </motion.aside>
        </div>
      )}
    </AnimatePresence>
  );
}

export function MobileBottomNav({ onOpenMore }) {
  const quickItems = NAV_ITEMS.filter((item) => item.mobileQuick);

  return (
    <nav
      aria-label="Mobile quick navigation"
      className="fixed right-0 bottom-0 left-0 z-30 flex items-center justify-around border-t border-[#E9E9F2] bg-white/95 px-2 py-1.5 backdrop-blur-md lg:hidden"
    >
      {quickItems.map((item) => {
        const Icon = item.icon;
        const shortLabel =
          item.path === '/today'
            ? 'Today'
            : item.path === '/calendar'
            ? 'Calendar'
            : item.path === '/leaderboard'
            ? 'Ranks'
            : 'Home';
        return (
          <NavLink
            key={item.path}
            to={item.path}
            className={({ isActive }) =>
              `flex flex-col items-center gap-0.5 rounded-xl px-3 py-1 text-[11px] font-semibold transition ${
                isActive ? 'text-[#7357E8]' : 'text-[#777B98]'
              }`
            }
          >
            {({ isActive }) => (
              <>
                <span
                  className={`flex h-7 w-10 items-center justify-center rounded-full transition ${
                    isActive ? 'bg-[#EEE9FF] text-[#7357E8]' : ''
                  }`}
                >
                  <Icon className="h-4 w-4" />
                </span>
                <span>{shortLabel}</span>
              </>
            )}
          </NavLink>
        );
      })}
      <button
        type="button"
        onClick={onOpenMore}
        className="flex flex-col items-center gap-0.5 rounded-xl px-3 py-1 text-[11px] font-semibold text-[#777B98]"
      >
        <span className="flex h-7 w-10 items-center justify-center rounded-full">
          <Menu className="h-4 w-4" />
        </span>
        <span>More</span>
      </button>
    </nav>
  );
}
