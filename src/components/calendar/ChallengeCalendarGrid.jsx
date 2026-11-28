import { motion } from 'framer-motion';
import { CheckCircle2, Clock, Flame, Lock, Sparkles, TimerOff, XCircle } from 'lucide-react';
import { SUBMISSION_STATUS } from '../../utils/calendarStatus';
import { getDecemberFirstWeekdayOffset } from '../../utils/dates';

const WEEKDAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];

const CELL_STYLES = {
  [SUBMISSION_STATUS.ACCEPTED]: {
    bg: 'bg-[#E5F8F0] hover:bg-[#D5F3E7]',
    border: 'border-[#8ADCB9]',
    badge: 'bg-[#45CDA0] text-white',
    text: 'text-[#1A6F52]',
    icon: CheckCircle2,
  },
  [SUBMISSION_STATUS.MISSED]: {
    bg: 'bg-[#FFEBE9] hover:bg-[#FFDFDC]',
    border: 'border-[#FFB5B1]',
    badge: 'bg-[#FF8B86] text-white',
    text: 'text-[#9F332F]',
    icon: XCircle,
  },
  [SUBMISSION_STATUS.CLOSED]: {
    bg: 'bg-[#FFEBE9] hover:bg-[#FFDFDC]',
    border: 'border-[#FF8B86]',
    badge: 'bg-[#FF8B86] text-white',
    text: 'text-[#9F332F]',
    icon: TimerOff,
  },
  [SUBMISSION_STATUS.REJECTED]: {
    bg: 'bg-[#FFEBE9] hover:bg-[#FFDFDC]',
    border: 'border-[#FF8B86]',
    badge: 'bg-[#FF8B86] text-white',
    text: 'text-[#9F332F]',
    icon: XCircle,
  },
  [SUBMISSION_STATUS.PENDING]: {
    bg: 'bg-[#FFF5D9] hover:bg-[#FFEDBC]',
    border: 'border-[#FCD36A]',
    badge: 'bg-[#FFD166] text-[#252640]',
    text: 'text-[#8A5D00]',
    icon: Clock,
  },
  [SUBMISSION_STATUS.NOT_SUBMITTED]: {
    bg: 'bg-[#EEE9FF] hover:bg-[#E4DCFF]',
    border: 'border-[#7357E8]',
    badge: 'bg-[#7357E8] text-white',
    text: 'text-[#5741C8]',
    icon: Flame,
  },
  [SUBMISSION_STATUS.LOCKED]: {
    bg: 'bg-[#F6F7FC] hover:bg-[#F0F1FA]',
    border: 'border-[#E9E9F2]',
    badge: 'bg-[#E3E5F2] text-[#777B98]',
    text: 'text-[#777B98]',
    icon: Lock,
  },
  [SUBMISSION_STATUS.FINALE]: {
    bg: 'bg-gradient-to-br from-[#EEE9FF] to-[#FFF5D9] hover:brightness-98',
    border: 'border-[#D6CBFF]',
    badge: 'bg-[#5741C8] text-white',
    text: 'text-[#5741C8]',
    icon: Sparkles,
  },
};

export function ChallengeCalendarGrid({ calendarEntries, onSelectDay }) {
  const leadingEmptyDays = getDecemberFirstWeekdayOffset();

  return (
    <div>
      <div className="mb-2 grid grid-cols-7 gap-2 text-center text-[11px] font-extrabold uppercase tracking-wider text-[#777B98]">
        {WEEKDAYS.map((wd) => (
          <div key={wd} className="py-1">
            {wd}
          </div>
        ))}
      </div>

      <div className="grid grid-cols-7 gap-1.5 sm:gap-2.5">
        {Array.from({ length: leadingEmptyDays }).map((_, idx) => (
          <div
            key={`empty-${idx}`}
            className="hidden min-h-[72px] rounded-2xl bg-[#F6F7FC]/40 sm:block sm:min-h-[108px]"
          />
        ))}
        {Array.from({ length: leadingEmptyDays }).map((_, idx) => (
          <div key={`empty-sm-${idx}`} className="h-16 rounded-xl bg-[#F6F7FC]/40 sm:hidden" />
        ))}

        {calendarEntries.map((entry) => {
          const style = CELL_STYLES[entry.status] || CELL_STYLES[SUBMISSION_STATUS.LOCKED];
          const Icon = style.icon;

          return (
            <motion.button
              key={entry.day}
              type="button"
              whileHover={{ y: -2, scale: 1.01 }}
              whileTap={{ scale: 0.98 }}
              onClick={() => onSelectDay(entry)}
              aria-label={
                entry.isLocked
                  ? `December ${entry.day}: Locked challenge`
                  : entry.isFinale
                  ? 'December 31: Event Finale'
                  : `December ${entry.day}: ${entry.problem?.title}`
              }
              className={`group relative flex min-h-[64px] flex-col justify-between rounded-xl border p-2 text-left transition sm:min-h-[108px] sm:rounded-2xl sm:p-3 ${
                style.bg
              } ${style.border} ${
                entry.isToday ? 'ring-2 ring-[#7357E8] ring-offset-2 ring-offset-white' : ''
              }`}
            >
              <div className="flex w-full items-center justify-between gap-1">
                <span className={`text-xs font-extrabold sm:text-sm ${style.text}`}>
                  {entry.day}
                </span>
                <span
                  className={`flex h-5 w-5 items-center justify-center rounded-full sm:h-6 sm:w-6 ${style.badge}`}
                >
                  <Icon className="h-3 w-3" />
                </span>
              </div>

              <div className="hidden sm:block">
                {entry.isLocked ? (
                  <>
                    <p className="text-[11px] font-bold text-[#777B98]">
                      {entry.isFinale ? 'Season Finale' : 'Locked'}
                    </p>
                    <p className="mt-0.5 text-[10px] font-medium text-[#777B98]/80">
                      Coming soon
                    </p>
                  </>
                ) : entry.isFinale ? (
                  <p className="text-[11px] font-bold text-[#5741C8]">Event Finale</p>
                ) : (
                  <>
                    <p className={`line-clamp-2 text-[11px] font-bold leading-tight ${style.text}`}>
                      {entry.problem?.title || `Day ${entry.day} Challenge`}
                    </p>
                    <p className="mt-1 text-[10px] font-semibold text-[#777B98]">
                      {entry.status === SUBMISSION_STATUS.ACCEPTED
                        ? `+${Number(entry.earnedPoints ?? 0)} pts`
                        : entry.problem?.difficulty || 'Challenge'}
                    </p>
                  </>
                )}
              </div>
            </motion.button>
          );
        })}
      </div>
    </div>
  );
}
