import { motion } from 'framer-motion';
import { AlertCircle, ArrowRight, CheckCircle2, Flame, Sparkles, TimerOff } from 'lucide-react';
import { Link } from 'react-router-dom';
import { useChallenges } from '../../context/ChallengeContext';
import { SUBMISSION_STATUS } from '../../utils/calendarStatus';
import { calculateCodingActiveTimeBonus, getMatchingCodingTimeTier } from '../../utils/scoring';
import { MarkdownContent } from '../common/MarkdownContent';
import { DifficultyBadge, StatusBadge } from '../common/StatusBadge';
import { SubmissionCountdown } from '../common/SubmissionCountdown';
import { LockedChallenge } from './LockedChallenge';

export function DailyQuestCard() {
  const { todayProblem, todayArenaSummary, scoringConfig, windowState, currentCompDay } =
    useChallenges();

  if (windowState === 'pre_season' || !todayProblem) {
    return (
      <section className="card-surface rounded-3xl p-6">
        <LockedChallenge
          dayNumber={currentCompDay === 0 ? 1 : currentCompDay + 1}
          message="Today's challenge is not yet available."
          subMessage="Challenges open at 12:00 AM IST. Your next challenge is waiting!"
        />
      </section>
    );
  }

  if (todayProblem.status === SUBMISSION_STATUS.MISSING || todayProblem.isMissing) {
    return (
      <section className="card-surface rounded-3xl border border-[#E9E9F2] p-6 sm:p-7">
        <div className="flex items-start gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[#FFF5D9] text-[#A26E00]">
            <AlertCircle className="h-5 w-5" />
          </div>
          <div>
            <h3 className="text-lg font-extrabold text-[#252640]">
              Day {todayProblem.day} Challenge Not Assigned Yet
            </h3>
            <p className="mt-1 text-sm text-[#525573]">
              No problem has been scheduled for today&apos;s competition slot yet. Check back soon or reach out to the club coordinator.
            </p>
          </div>
        </div>
      </section>
    );
  }

  const isAccepted = todayProblem.status === SUBMISSION_STATUS.ACCEPTED;
  const isClosed = todayProblem.status === SUBMISSION_STATUS.CLOSED;
  const activeSeconds = todayArenaSummary?.accumulatedActiveSeconds ?? 0;
  const projectedTimeBonus = scoringConfig?.codingTimeBonusEnabled
    ? calculateCodingActiveTimeBonus(activeSeconds, scoringConfig)
    : 0;
  const activeTier = scoringConfig?.codingTimeBonusEnabled
    ? getMatchingCodingTimeTier(activeSeconds, scoringConfig)
    : null;

  return (
    <motion.section
      whileHover={{ y: -2 }}
      className={`card-surface relative overflow-hidden rounded-3xl p-6 sm:p-7 ${
        isAccepted ? 'border-[#B9EBD7] bg-gradient-to-br from-white to-[#E5F8F0]/40' : ''
      }`}
    >
      <div className="pointer-events-none absolute -top-12 -right-12 h-36 w-36 rounded-full bg-[#EEE9FF]/60" />

      <div className="relative z-10 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-[#7357E8] px-3 py-1 text-xs font-bold text-white">
            <Flame className="h-3.5 w-3.5 text-[#FFD166]" />
            Today&apos;s Quest • Day {todayProblem.day}
          </span>
          <DifficultyBadge difficulty={todayProblem.difficulty} />
          <span className="inline-flex items-center gap-1 rounded-full bg-[#FFF5D9] px-3 py-1 text-xs font-extrabold text-[#A26E00]">
            <Sparkles className="h-3.5 w-3.5" />+{todayProblem.points} base
            {scoringConfig?.codingTimeBonusEnabled
              ? ` (+${projectedTimeBonus} active-time bonus tier${
                  activeTier?.label ? `: ${activeTier.label}` : ''
                })`
              : ''}
          </span>
        </div>

        <StatusBadge status={todayProblem.status} />
      </div>

      <div className="relative z-10 mt-5">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h3 className="text-xl font-extrabold text-[#252640] sm:text-2xl">
            {todayProblem.title}
          </h3>
          <span className="text-xs font-bold text-[#7357E8]">{todayProblem.topic}</span>
        </div>
        <div className="mt-2.5">
          <MarkdownContent
            content={todayProblem.summary || todayProblem.description}
            className="line-clamp-3 text-sm"
          />
        </div>
      </div>

      {/* Countdown or Status Banner */}
      <div className="relative z-10 mt-5">
        {isAccepted ? (
          <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-[#B9EBD7] bg-[#E5F8F0] px-4 py-3.5">
            <div className="flex items-center gap-3">
              <CheckCircle2 className="h-5 w-5 shrink-0 text-[#1E8E68]" />
              <div>
                <p className="text-sm font-extrabold text-[#1E8E68]">
                  Mission Complete! +{todayProblem.earnedPoints} points awarded
                </p>
                <p className="text-xs font-medium text-[#256D55]">
                  +{todayProblem.earnedDifficultyPoints} problem + +{todayProblem.earnedTimeBonus} active-time bonus
                </p>
              </div>
            </div>
            <Link
              to="/today"
              className="inline-flex items-center gap-1.5 rounded-xl bg-white px-4 py-2 text-xs font-bold text-[#1E8E68] shadow-xs transition hover:bg-[#F6F7FC]"
            >
              View Submission <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        ) : isClosed ? (
          <div className="space-y-4">
            <div className="flex items-start gap-3 rounded-2xl border border-[#FFC7C4] bg-[#FFEBE9] p-4">
              <TimerOff className="mt-0.5 h-5 w-5 shrink-0 text-[#C8433E]" />
              <div>
                <p className="text-sm font-extrabold text-[#C8433E]">
                  Today&apos;s submission window has closed.
                </p>
                <p className="mt-0.5 text-xs font-medium text-[#9F332F]">
                  The 11:59 PM IST deadline passed. You can still review the problem brief inside Today&apos;s Quest.
                </p>
              </div>
            </div>
            <div className="flex flex-wrap items-center justify-end gap-2.5">
              <Link
                to="/today"
                className="inline-flex items-center gap-1.5 rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-4 py-2.5 text-xs font-bold text-[#252640] transition hover:bg-[#F0F1FA]"
              >
                <span>View Problem Brief</span>
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
          </div>
        ) : (
          <div className="space-y-4">
            <SubmissionCountdown compact />
            <div className="flex flex-wrap items-center justify-end gap-2.5">
              <Link
                to="/today"
                className="inline-flex items-center gap-1.5 rounded-xl btn-primary-gradient px-5 py-2.5 text-xs font-bold text-white shadow-md shadow-[#7357E8]/25 transition hover:opacity-95"
              >
                <span>
                  {todayProblem.status === SUBMISSION_STATUS.PENDING
                    ? 'Check Review Status'
                    : todayProblem.status === SUBMISSION_STATUS.REJECTED
                    ? 'Retry in Coding Arena'
                    : 'Open Coding Arena'}
                </span>
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
          </div>
        )}
      </div>
    </motion.section>
  );
}
