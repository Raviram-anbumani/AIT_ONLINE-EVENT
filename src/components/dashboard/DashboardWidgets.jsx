import { motion } from 'framer-motion';
import { ArrowRight, CheckCircle2, Clock, Lock, Sparkles, XCircle } from 'lucide-react';
import { Link } from 'react-router-dom';
import { useChallenges } from '../../context/ChallengeContext';
import { SUBMISSION_STATUS } from '../../utils/calendarStatus';
import { formatCalendarCardDate, formatISTTimeString } from '../../utils/dates';
import { StudentAvatar } from '../common/StudentAvatar';

export function CompetitionProgressCard() {
  const { calendarEntries, stats, totalDays } = useChallenges();
  const challengeSlots = calendarEntries.filter((e) => !e.isFinale);

  const solved = challengeSlots.filter((e) => e.status === SUBMISSION_STATUS.ACCEPTED).length;
  const missed = challengeSlots.filter(
    (e) =>
      e.status === SUBMISSION_STATUS.MISSED ||
      e.status === SUBMISSION_STATUS.CLOSED ||
      e.status === SUBMISSION_STATUS.REJECTED
  ).length;
  const pending = challengeSlots.filter((e) => e.status === SUBMISSION_STATUS.PENDING).length;
  const denom = Math.max(1, totalDays || challengeSlots.length || 1);
  const pct = Math.round((solved / denom) * 100);

  return (
    <section className="card-surface rounded-3xl p-6">
      <div className="flex items-center justify-between gap-2">
        <div>
          <h3 className="text-base font-extrabold text-[#252640]">Challenge Progress</h3>
          <p className="mt-0.5 text-xs text-[#777B98]">
            Pending submissions do not count as solved until accepted
          </p>
        </div>
        <span className="rounded-xl bg-[#EEE9FF] px-3 py-1.5 text-sm font-extrabold text-[#5741C8] tabular-nums">
          {pct}%
        </span>
      </div>

      <div className="mt-4 h-3.5 w-full overflow-hidden rounded-full bg-[#F0F1FA]">
        <motion.div
          initial={{ width: 0 }}
          animate={{ width: `${pct}%` }}
          transition={{ duration: 0.75, ease: 'easeOut' }}
          className="h-full rounded-full progress-gradient"
        />
      </div>

      <div className="mt-3 flex items-center justify-between text-xs font-semibold text-[#525573]">
        <span>
          <strong>
            {solved}/{denom}
          </strong>{' '}
          verified solves
        </span>
        <span>
          Easy {stats.easySolved} • Med {stats.mediumSolved} • Hard {stats.hardSolved}
        </span>
      </div>

      <div className="mt-4 grid grid-cols-3 gap-2.5 border-t border-[#E9E9F2] pt-4 text-center">
        <div className="rounded-xl bg-[#E5F8F0]/80 py-2.5">
          <p className="text-base font-extrabold text-[#1E8E68]">{solved}</p>
          <p className="text-[11px] font-semibold text-[#256D55]">Solved</p>
        </div>
        <div className="rounded-xl bg-[#FFEBE9]/85 py-2.5">
          <p className="text-base font-extrabold text-[#C8433E]">{missed}</p>
          <p className="text-[11px] font-semibold text-[#9F332F]">Missed</p>
        </div>
        <div className="rounded-xl bg-[#FFF5D9]/85 py-2.5">
          <p className="text-base font-extrabold text-[#A26E00]">{pending}</p>
          <p className="text-[11px] font-semibold text-[#8A5D00]">Pending</p>
        </div>
      </div>
    </section>
  );
}

const DAY_TILE_STYLES = {
  [SUBMISSION_STATUS.ACCEPTED]: 'bg-[#45CDA0] text-white border-[#45CDA0]',
  [SUBMISSION_STATUS.MISSED]: 'bg-[#FF8B86] text-white border-[#FF8B86]',
  [SUBMISSION_STATUS.CLOSED]: 'bg-[#FF8B86] text-white border-[#FF8B86]',
  [SUBMISSION_STATUS.REJECTED]: 'bg-[#FF8B86] text-white border-[#FF8B86]',
  [SUBMISSION_STATUS.PENDING]: 'bg-[#FFD166] text-[#252640] border-[#FFD166]',
  [SUBMISSION_STATUS.NOT_SUBMITTED]:
    'bg-[#EEE9FF] text-[#5741C8] border-[#7357E8] ring-2 ring-[#7357E8]/35',
  [SUBMISSION_STATUS.LOCKED]: 'bg-[#F0F1FA] text-[#777B98] border-[#E9E9F2]',
  [SUBMISSION_STATUS.FINALE]: 'bg-[#EEE9FF] text-[#5741C8] border-[#D6CBFF]',
};

export function DecemberPreviewStrip() {
  const { calendarEntries, totalDays } = useChallenges();

  return (
    <section className="card-surface rounded-3xl p-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-base font-extrabold text-[#252640]">
            Competition Map ({totalDays} Days)
          </h3>
          <p className="mt-0.5 text-xs text-[#777B98]">
            Future challenges stay locked until 12:00 AM IST
          </p>
        </div>
        <Link
          to="/calendar"
          className="inline-flex items-center gap-1 rounded-xl bg-[#EEE9FF] px-3 py-1.5 text-xs font-bold text-[#5741C8] transition hover:bg-[#E2DAFF]"
        >
          View Full Calendar
          <ArrowRight className="h-3.5 w-3.5" />
        </Link>
      </div>

      <div className="mt-4 grid grid-cols-8 gap-1.5 sm:grid-cols-11">
        {calendarEntries.map((entry) => {
          const cardDate = formatCalendarCardDate(entry.date, entry.day);
          return (
            <Link
              key={entry.day}
              to="/calendar"
              title={
                entry.isLocked
                  ? `Day ${entry.day} (${cardDate}): Locked — Come back tomorrow`
                  : `Day ${entry.day} (${cardDate}): ${entry.problem?.title || 'Challenge'}`
              }
              className={`flex h-8 items-center justify-center gap-0.5 rounded-lg border text-xs font-bold transition hover:scale-105 ${
                DAY_TILE_STYLES[entry.status] || DAY_TILE_STYLES[SUBMISSION_STATUS.LOCKED]
              }`}
            >
              {entry.isLocked ? (
                <span className="inline-flex items-center gap-0.5">
                  {entry.day}
                  <Lock className="h-2.5 w-2.5 opacity-70" />
                </span>
              ) : (
                entry.day
              )}
            </Link>
          );
        })}
      </div>

      <div className="mt-4 flex flex-wrap items-center gap-4 text-[11px] font-semibold text-[#777B98]">
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-[#45CDA0]" /> Solved
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-[#FF8B86]" /> Missed / Closed
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-[#FFD166]" /> Pending
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-[#D7D9EA]" /> Locked
        </span>
      </div>
    </section>
  );
}

const ACTIVITY_STYLE = {
  accepted: { icon: CheckCircle2, bg: 'bg-[#E5F8F0]', color: 'text-[#1E8E68]' },
  login: { icon: Sparkles, bg: 'bg-[#E8F4FE]', color: 'text-[#2F84D6]' },
  streak: { icon: Sparkles, bg: 'bg-[#FFF5D9]', color: 'text-[#A26E00]' },
  pending: { icon: Clock, bg: 'bg-[#FFF5D9]', color: 'text-[#A26E00]' },
  rejected: { icon: XCircle, bg: 'bg-[#FFEBE9]', color: 'text-[#C8433E]' },
  quest: { icon: Sparkles, bg: 'bg-[#EEE9FF]', color: 'text-[#7357E8]' },
};

export function RecentActivityCard() {
  const { activities } = useChallenges();
  const recentFive = activities.slice(0, 5);

  return (
    <section className="card-surface rounded-3xl p-6">
      <div>
        <h3 className="text-base font-extrabold text-[#252640]">Recent Activity</h3>
        <p className="mt-0.5 text-xs text-[#777B98]">
          Login rewards, accepted solutions, time bonuses &amp; streaks
        </p>
      </div>

      <div className="mt-5 space-y-4">
        {recentFive.length === 0 ? (
          <div className="rounded-2xl border border-[#E9E9F2] bg-[#F6F7FC] px-4 py-5 text-center text-xs font-medium text-[#777B98]">
            No activity recorded yet. Log in or submit today&apos;s challenge to get started.
          </div>
        ) : (
          recentFive.map((act, index) => {
            const style = ACTIVITY_STYLE[act.type] || ACTIVITY_STYLE.quest;
            const Icon = style.icon;
            return (
              <div key={act.id} className="relative flex items-start gap-3">
                {index < recentFive.length - 1 && (
                  <span className="absolute top-9 left-4.5 h-6 w-px bg-[#E9E9F2]" />
                )}
                <div
                  className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl ${style.bg} ${style.color}`}
                >
                  <Icon className="h-4 w-4" />
                </div>
                <div className="min-w-0 flex-1">
                  <p className="text-xs font-bold text-[#252640]">{act.title}</p>
                  <p className="mt-0.5 truncate text-[11px] text-[#777B98]">{act.detail}</p>
                </div>
                <span className="shrink-0 text-[10px] font-semibold text-[#777B98]">
                  {formatISTTimeString(act.timestamp)}
                </span>
              </div>
            );
          })
        )}
      </div>
    </section>
  );
}

export function LeaderboardPreviewCard() {
  const { leaderboard } = useChallenges();
  const topFive = leaderboard.slice(0, 5);
  const currentStudent = leaderboard.find((s) => s.isCurrentUser);
  const isCurrentInTopFive = topFive.some((s) => s.isCurrentUser);

  const renderRow = (entry) => (
    <div
      key={entry.id}
      className={`flex items-center justify-between gap-3 rounded-2xl px-3 py-2.5 transition ${
        entry.isCurrentUser
          ? 'border border-[#D6CBFF] bg-[#EEE9FF]/75'
          : 'hover:bg-[#F6F7FC]'
      }`}
    >
      <div className="flex min-w-0 items-center gap-3">
        <span
          className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-lg text-xs font-extrabold ${
            entry.rank === 1
              ? 'bg-[#FFF5D9] text-[#A26E00]'
              : entry.rank === 2
              ? 'bg-[#F0F1FA] text-[#525573]'
              : entry.rank === 3
              ? 'bg-[#FFEBE9] text-[#B45309]'
              : 'bg-[#F6F7FC] text-[#777B98]'
          }`}
        >
          #{entry.rank}
        </span>
        <StudentAvatar name={entry.name} color={entry.avatarColor} size="sm" />
        <div className="min-w-0">
          <p className="truncate text-xs font-bold text-[#252640]">
            {entry.name} {entry.isCurrentUser && <span className="text-[#7357E8]">(You)</span>}
          </p>
          <p className="text-[11px] text-[#777B98]">
            {entry.solvedCount} solved • +{entry.timeBonusPoints} time
          </p>
        </div>
      </div>
      <span className="shrink-0 text-xs font-extrabold text-[#5741C8] tabular-nums">
        {entry.points} pts
      </span>
    </div>
  );

  return (
    <section className="card-surface rounded-3xl p-6">
      <div className="flex items-center justify-between gap-2">
        <div>
          <h3 className="text-base font-extrabold text-[#252640]">Top Standings</h3>
          <p className="mt-0.5 text-xs text-[#777B98]">Automated December 2026 rankings</p>
        </div>
        <Link
          to="/leaderboard"
          className="inline-flex items-center gap-1 rounded-xl bg-[#EEE9FF] px-3 py-1.5 text-xs font-bold text-[#5741C8] transition hover:bg-[#E2DAFF]"
        >
          View Leaderboard
          <ArrowRight className="h-3.5 w-3.5" />
        </Link>
      </div>

      <div className="mt-4 space-y-1.5">
        {topFive.length === 0 ? (
          <div className="rounded-2xl border border-[#E9E9F2] bg-[#F6F7FC] px-4 py-5 text-center text-xs font-medium text-[#777B98]">
            No leaderboard standings yet.
          </div>
        ) : (
          topFive.map(renderRow)
        )}
      </div>

      {!isCurrentInTopFive && currentStudent && (
        <div className="mt-3 border-t border-dashed border-[#E9E9F2] pt-3">
          {renderRow(currentStudent)}
        </div>
      )}
    </section>
  );
}
