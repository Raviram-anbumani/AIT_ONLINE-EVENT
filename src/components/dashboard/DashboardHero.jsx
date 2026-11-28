import { motion } from 'framer-motion';
import { Calendar, Clock, Code2, Sparkles, Trophy } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useChallenges } from '../../context/ChallengeContext';
import {
  formatCalendarCardDate,
  formatCompetitionCountdownText,
  formatDecDisplayDate,
  formatISTClockOnly,
} from '../../utils/dates';

export function DashboardHero() {
  const { user } = useAuth();
  const {
    now,
    currentCompDay,
    totalDays,
    competitionInfo,
    competitionCountdown,
  } = useChallenges();
  const firstName = user?.name?.split(' ')[0] || 'Coder';
  const maxDays = Math.max(1, totalDays || 30);
  const displayDay = Math.min(Math.max(currentCompDay, 1), maxDays);
  const isEnded = Boolean(competitionCountdown?.isEnded || competitionInfo?.status === 'completed');
  const endDateLabel = competitionInfo?.end_date
    ? formatCalendarCardDate(competitionInfo.end_date)
    : formatCalendarCardDate(maxDays);
  const countdownTitle = isEnded
    ? `Competition Ended (${endDateLabel})`
    : competitionCountdown?.phase === 'upcoming'
    ? `Competition Starts ${competitionCountdown.targetDateFormatted}`
    : `Competition Ends ${endDateLabel}`;
  const countdownValue = isEnded
    ? 'Competition Ended'
    : formatCompetitionCountdownText(competitionCountdown);

  return (
    <section className="hero-gradient relative overflow-hidden rounded-3xl border border-[#D6CBFF]/70 p-6 sm:p-8">
      <div className="pointer-events-none absolute -top-10 right-16 h-40 w-40 rounded-full bg-white/40 blur-2xl" />
      <div className="pointer-events-none absolute -bottom-12 left-1/3 h-36 w-36 rounded-full bg-[#45CDA0]/15 blur-2xl" />
      <div className="pointer-events-none absolute top-6 right-8 hidden h-16 w-16 rotate-12 rounded-2xl border border-white/60 bg-white/35 md:block" />
      <div className="pointer-events-none absolute right-28 bottom-5 hidden h-10 w-10 -rotate-12 rounded-xl bg-[#FFD166]/45 md:block" />

      <div className="relative z-10 flex flex-col justify-between gap-6 lg:flex-row lg:items-center">
        <div className="max-w-2xl">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-white/85 px-3 py-1 text-xs font-bold text-[#5741C8] shadow-xs">
              <Sparkles className="h-3.5 w-3.5 text-[#7357E8]" />
              {competitionInfo?.competition_name || 'Decade Dash'} • {maxDays} Days
            </span>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-[#7357E8] px-3 py-1 text-xs font-bold text-white shadow-xs">
              {currentCompDay === 0 ? 'Opening Soon' : `Day ${displayDay} of ${maxDays}`}
            </span>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-white/75 px-3 py-1 text-xs font-semibold text-[#252640]">
              <Calendar className="h-3.5 w-3.5 text-[#54A9F5]" />
              {currentCompDay === 0
                ? formatCalendarCardDate(competitionInfo?.start_date || 1)
                : formatDecDisplayDate(displayDay)}{' '}
              • {formatISTClockOnly(now)} IST
            </span>
          </div>

          <h2 className="mt-4 text-2xl font-extrabold tracking-tight text-[#252640] sm:text-3xl">
            Hey, {firstName}! Ready for today&apos;s challenge?
          </h2>
          <p className="mt-2 text-sm font-medium text-[#525573] sm:text-base">
            Submit between 12:00 AM and 11:59:59 PM IST (Submission Deadline: 11:59 PM IST) to earn solving points, time bonuses, and streak rewards!
          </p>
        </div>

        <motion.div
          whileHover={{ y: -2 }}
          className="flex items-center gap-4 self-start rounded-2xl border border-white/80 bg-white/85 p-4 shadow-md shadow-[#7357E8]/10 backdrop-blur-xs lg:self-center"
        >
          <div className="relative flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br from-[#7357E8] to-[#5741C8] text-white shadow-md">
            <Trophy className="h-7 w-7 text-[#FFD166]" />
            <span className="absolute -right-1.5 -bottom-1.5 flex h-6 w-6 items-center justify-center rounded-lg bg-[#E5F8F0] text-[#1E8E68] shadow-xs">
              <Code2 className="h-3.5 w-3.5" />
            </span>
          </div>
          <div>
            <p className="inline-flex items-center gap-1 text-[11px] font-bold uppercase tracking-wider text-[#777B98]">
              <Clock className="h-3 w-3 text-[#7357E8]" />
              {countdownTitle}
            </p>
            <p className="mt-0.5 text-lg font-extrabold text-[#252640] tabular-nums">
              {countdownValue}
            </p>
            <p className="text-[11px] font-semibold text-[#5741C8]">
              {competitionInfo?.winner_announcement_period || 'Winner announcement after conclusion'}
            </p>
          </div>
        </motion.div>
      </div>
    </section>
  );
}
