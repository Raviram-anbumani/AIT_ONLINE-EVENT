import { Clock, Lock, TimerOff } from 'lucide-react';
import { useChallenges } from '../../context/ChallengeContext';
import { formatCalendarCardDate, formatISTClockOnly } from '../../utils/dates';

const pad = (n) => String(n).padStart(2, '0');

export function SubmissionCountdown({ compact = false }) {
  const {
    now,
    windowState,
    dailyWindowRemaining,
    nextUnlockRemaining,
    currentCompDay,
    totalDays,
    competitionInfo,
  } = useChallenges();
  const maxDays = Math.max(1, totalDays || 30);

  if (windowState === 'pre_season') {
    const startLabel = competitionInfo?.start_date
      ? formatCalendarCardDate(competitionInfo.start_date)
      : formatCalendarCardDate(1);
    return (
      <div className="rounded-2xl border border-[#D6CBFF] bg-white/90 p-4 shadow-xs">
        <div className="flex items-center gap-2 text-xs font-bold text-[#5741C8]">
          <Lock className="h-4 w-4" />
          <span>Season Unlocks {startLabel} • 12:00 AM IST</span>
        </div>
        <div className="mt-2 flex items-center gap-2 font-extrabold text-[#252640] tabular-nums">
          <TimeBlock value={pad(dailyWindowRemaining.hours + dailyWindowRemaining.days * 24)} label="HRS" />
          <span className="text-lg text-[#777B98]">:</span>
          <TimeBlock value={pad(dailyWindowRemaining.minutes)} label="MIN" />
          <span className="text-lg text-[#777B98]">:</span>
          <TimeBlock value={pad(dailyWindowRemaining.seconds)} label="SEC" />
        </div>
      </div>
    );
  }

  if (windowState === 'closed' || windowState === 'finale') {
    return (
      <div className="rounded-2xl border border-[#FFC7C4] bg-[#FFEBE9]/85 p-4 shadow-xs">
        <div className="flex items-center gap-2 text-xs font-extrabold text-[#C8433E]">
          <TimerOff className="h-4 w-4 shrink-0" />
          <span>Submission Window Closed</span>
        </div>
        <p className="mt-1 text-xs font-medium text-[#9F332F]">
          {windowState === 'finale' || competitionInfo?.status === 'completed'
            ? 'Competition Ended — All scheduled challenges have concluded.'
            : `Today's 11:59 PM IST deadline passed (Now: ${formatISTClockOnly(now)} IST).`}
        </p>
        {windowState === 'closed' && currentCompDay < maxDays && (
          <p className="mt-2 text-[11px] font-bold text-[#5741C8] tabular-nums">
            Next challenge unlocks in {pad(nextUnlockRemaining.hours)}:
            {pad(nextUnlockRemaining.minutes)}:{pad(nextUnlockRemaining.seconds)}
          </p>
        )}
      </div>
    );
  }

  // Open window (12:00 AM – 11:59:59 PM IST)
  return (
    <div
      className={`rounded-2xl border border-[#D6CBFF] bg-white/90 shadow-xs ${
        compact ? 'p-3.5' : 'p-4'
      }`}
    >
      <div className="flex items-center justify-between gap-2 text-xs font-bold text-[#5741C8]">
        <span className="inline-flex items-center gap-1.5">
          <Clock className="h-4 w-4 text-[#7357E8]" />
          Submission Deadline: 11:59 PM IST
        </span>
        <span className="rounded-full bg-[#E5F8F0] px-2 py-0.5 text-[10px] font-extrabold text-[#1E8E68]">
          LIVE
        </span>
      </div>

      <div className="mt-2.5 flex items-center gap-2 font-extrabold text-[#252640] tabular-nums">
        <TimeBlock value={pad(dailyWindowRemaining.hours)} label="HOURS" />
        <span className="text-lg text-[#7357E8]">:</span>
        <TimeBlock value={pad(dailyWindowRemaining.minutes)} label="MINUTES" />
        <span className="text-lg text-[#7357E8]">:</span>
        <TimeBlock value={pad(dailyWindowRemaining.seconds)} label="SECONDS" />
      </div>

      <p className="mt-2 text-[11px] font-medium text-[#777B98]">
        Current IST time: <strong className="text-[#252640]">{formatISTClockOnly(now)}</strong>
      </p>
    </div>
  );
}

function TimeBlock({ value, label }) {
  return (
    <div className="flex min-w-[54px] flex-col items-center rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-2.5 py-1.5">
      <span className="text-lg leading-none font-extrabold text-[#252640] sm:text-xl">
        {value}
      </span>
      <span className="mt-1 text-[9px] font-bold tracking-wider text-[#777B98]">{label}</span>
    </div>
  );
}
