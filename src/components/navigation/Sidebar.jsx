import { Calendar, ChevronLeft, ChevronRight, LogOut, Sparkles } from 'lucide-react';
import { NavLink } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import { useChallenges } from '../../context/ChallengeContext';
import { formatCalendarCardDate, formatCompetitionCountdownText } from '../../utils/dates';
import { BrandLogo } from '../common/BrandLogo';
import { StudentAvatar } from '../common/StudentAvatar';
import { NAV_ITEMS } from './navConfig';

export function Sidebar({ collapsed, onToggleCollapse }) {
  const { user, logout } = useAuth();
  const { competitionInfo, totalDays, competitionCountdown } = useChallenges();
  const isEnded = Boolean(competitionCountdown?.isEnded || competitionInfo?.status === 'completed');
  const endLabel = competitionInfo?.end_date
    ? formatCalendarCardDate(competitionInfo.end_date)
    : formatCalendarCardDate(totalDays || 30);
  const statusLabel = isEnded
    ? 'Season Ended'
    : competitionCountdown?.phase === 'upcoming'
    ? 'Starts'
    : 'Season Ends';
  const dateDisplay =
    competitionCountdown?.phase === 'upcoming'
      ? competitionCountdown.targetDateFormatted
      : endLabel;

  return (
    <aside
      className={`hidden lg:flex lg:flex-col lg:shrink-0 border-r border-[#E9E9F2] bg-white transition-all duration-200 ${
        collapsed ? 'w-[84px]' : 'w-[268px]'
      }`}
    >
      {/* Top logo + collapse trigger */}
      <div className="flex h-18 items-center justify-between border-b border-[#E9E9F2] px-4">
        <NavLink to="/dashboard" className="focus:outline-none">
          <BrandLogo compact={collapsed} />
        </NavLink>
        <button
          type="button"
          onClick={onToggleCollapse}
          aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          className="flex h-8 w-8 items-center justify-center rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] text-[#777B98] transition hover:border-[#7357E8]/40 hover:text-[#7357E8]"
        >
          {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
        </button>
      </div>

      {/* Season badge */}
      <div className="px-4 pt-4 pb-2">
        <div
          className={`flex items-center gap-2 rounded-xl bg-[#EEE9FF] px-3 py-2 text-xs font-bold text-[#5741C8] ${
            collapsed ? 'justify-center px-0' : ''
          }`}
          title="December 2026 Season"
        >
          <Sparkles className="h-3.5 w-3.5 shrink-0 text-[#7357E8]" />
          {!collapsed && <span>December 2026 Season</span>}
        </div>
      </div>

      {/* Main Nav Links */}
      <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-2" aria-label="Primary navigation">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.path}
              to={item.path}
              title={collapsed ? item.label : undefined}
              className={({ isActive }) =>
                `group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-semibold transition-all ${
                  collapsed ? 'justify-center px-2' : ''
                } ${
                  isActive
                    ? 'bg-[#7357E8] text-white shadow-md shadow-[#7357E8]/25'
                    : 'text-[#777B98] hover:bg-[#F0F1FA] hover:text-[#252640]'
                }`
              }
            >
              {({ isActive }) => (
                <>
                  <Icon
                    className={`h-4.5 w-4.5 shrink-0 transition-transform group-hover:scale-105 ${
                      isActive ? 'text-white' : 'text-[#777B98] group-hover:text-[#7357E8]'
                    }`}
                  />
                  {!collapsed && <span className="truncate">{item.label}</span>}
                </>
              )}
            </NavLink>
          );
        })}
      </nav>

      {/* Bottom: Countdown + Student card + Logout */}
      <div className="border-t border-[#E9E9F2] p-3 space-y-3">
        {!collapsed && (
          <div className="rounded-2xl border border-[#E9E9F2] bg-[#F6F7FC] px-3.5 py-2.5">
            <div className="flex items-center justify-between text-[11px] font-semibold text-[#777B98]">
              <span className="inline-flex items-center gap-1">
                <Calendar className="h-3.5 w-3.5 text-[#7357E8]" />
                {statusLabel}
              </span>
              <span className="text-[#5741C8] font-bold">{dateDisplay}</span>
            </div>
            <p className="mt-1 text-xs font-extrabold text-[#252640] tabular-nums">
              {isEnded
                ? 'Competition Ended'
                : `${formatCompetitionCountdownText(competitionCountdown)} remaining`}
            </p>
          </div>
        )}

        <div
          className={`flex items-center gap-2.5 rounded-2xl border border-[#E9E9F2] bg-white p-2 ${
            collapsed ? 'justify-center' : ''
          }`}
        >
          <StudentAvatar name={user?.name} color={user?.avatarColor} size="sm" />
          {!collapsed && (
            <div className="min-w-0 flex-1">
              <p className="truncate text-xs font-bold text-[#252640]">{user?.name}</p>
              <p className="truncate text-[11px] font-medium text-[#777B98]">{user?.regNo}</p>
            </div>
          )}
          {!collapsed && (
            <button
              type="button"
              onClick={logout}
              title="Log out"
              aria-label="Log out"
              className="rounded-lg p-1.5 text-[#777B98] transition hover:bg-[#FFEBE9] hover:text-[#C8433E]"
            >
              <LogOut className="h-4 w-4" />
            </button>
          )}
        </div>

        {collapsed && (
          <button
            type="button"
            onClick={logout}
            title="Log out"
            aria-label="Log out"
            className="flex w-full items-center justify-center rounded-xl border border-[#E9E9F2] py-2 text-[#777B98] transition hover:bg-[#FFEBE9] hover:text-[#C8433E]"
          >
            <LogOut className="h-4 w-4" />
          </button>
        )}
      </div>
    </aside>
  );
}
