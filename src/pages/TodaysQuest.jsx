import { Calendar, ExternalLink, Flame, Lightbulb, Sparkles, Tag } from 'lucide-react';
import { useState } from 'react';
import { LockedChallenge } from '../components/challenges/LockedChallenge';
import { SubmissionPanel } from '../components/challenges/SubmissionPanel';
import { DifficultyBadge, StatusBadge } from '../components/common/StatusBadge';
import { SubmissionCountdown } from '../components/common/SubmissionCountdown';
import { useChallenges } from '../context/ChallengeContext';
import { calculateTimeBonus } from '../utils/scoring';
import { formatDecDisplayDate } from '../utils/dates';

export default function TodaysQuest() {
  const { now, todayProblem, windowState, currentCompDay, stats } = useChallenges();
  const [showHint, setShowHint] = useState(false);

  if (windowState === 'pre_season' || !todayProblem) {
    return (
      <div className="space-y-6">
        <SubmissionCountdown />
        <LockedChallenge
          dayNumber={currentCompDay === 0 ? 1 : currentCompDay + 1}
          message="Today's problem is not yet available."
          subMessage="Your next challenge is waiting. Challenges open daily at 12:00 AM IST!"
        />
      </div>
    );
  }

  const currentHourTimeBonus = windowState === 'open' ? calculateTimeBonus(now.toISOString()) : 0;

  return (
    <div className="space-y-6">
      {/* Mission Banner */}
      <section className="hero-gradient relative overflow-hidden rounded-3xl border border-[#D6CBFF] p-6 sm:p-8">
        <div className="pointer-events-none absolute -top-10 -right-10 h-40 w-40 rounded-full bg-white/45 blur-2xl" />

        <div className="relative z-10 flex flex-col justify-between gap-6 lg:flex-row lg:items-center">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1.5 rounded-full bg-[#7357E8] px-3 py-1 text-xs font-bold text-white">
                <Flame className="h-3.5 w-3.5 text-[#FFD166]" />
                Daily Mission • Day {todayProblem.day}
              </span>
              <span className="inline-flex items-center gap-1.5 rounded-full bg-white/85 px-3 py-1 text-xs font-bold text-[#252640]">
                <Calendar className="h-3.5 w-3.5 text-[#7357E8]" />
                {formatDecDisplayDate(todayProblem.day)}
              </span>
              <StatusBadge status={todayProblem.status} />
            </div>

            <h2 className="mt-4 text-2xl font-extrabold text-[#252640] sm:text-3xl">
              #{todayProblem.leetcodeNumber}. {todayProblem.title}
            </h2>

            <div className="mt-3 flex flex-wrap items-center gap-2.5">
              <DifficultyBadge difficulty={todayProblem.difficulty} />
              <span className="inline-flex items-center gap-1 rounded-full bg-[#FFF5D9] px-3 py-1 text-xs font-extrabold text-[#A26E00]">
                <Sparkles className="h-3.5 w-3.5" />+{todayProblem.points} problem pts
                {currentHourTimeBonus > 0 ? ` + ${currentHourTimeBonus} time bonus now` : ''}
              </span>
              <span className="inline-flex items-center gap-1 rounded-full bg-white/80 px-3 py-1 text-xs font-semibold text-[#525573]">
                <Tag className="h-3.5 w-3.5 text-[#54A9F5]" />
                {todayProblem.topic} • ~{todayProblem.estimatedTime}
              </span>
            </div>
          </div>

          <div className="sm:min-w-[270px]">
            <SubmissionCountdown />
          </div>
        </div>
      </section>

      {/* Two-Column Mission Brief + Submission Panel */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <section className="card-surface flex flex-col justify-between rounded-3xl p-6 sm:p-7 lg:col-span-6">
          <div>
            <h3 className="text-lg font-extrabold text-[#252640]">Mission Brief</h3>
            <p className="mt-3 text-sm leading-relaxed text-[#525573]">
              {todayProblem.summary}
            </p>

            <div className="mt-5 rounded-2xl bg-[#F6F7FC] p-4">
              <p className="text-xs font-extrabold uppercase tracking-wide text-[#777B98]">
                Daily Competition Rules
              </p>
              <ol className="mt-2.5 space-y-2 text-xs font-medium text-[#525573]">
                <li>1. Submission window is 12:00 AM – 11:59:59 PM IST (Submission Deadline: 11:59 PM IST).</li>
                <li>2. Earlier submissions earn higher solving-time bonuses (+24 at 12 AM down to +1 at 11 PM IST).</li>
                <li>3. Submissions accepted by reviewers earn difficulty + time bonus + streak progress.</li>
                <li>4. Current streak: <strong>{stats.currentStreak} days</strong> (Best: {stats.longestStreak} days).</li>
              </ol>
            </div>

            <div className="mt-5">
              <button
                type="button"
                onClick={() => setShowHint((prev) => !prev)}
                className="inline-flex items-center gap-2 rounded-xl border border-[#FDE29B] bg-[#FFF5D9]/80 px-3.5 py-2 text-xs font-bold text-[#A26E00] transition hover:bg-[#FFF5D9]"
              >
                <Lightbulb className="h-4 w-4" />
                <span>{showHint ? 'Hide Strategy Hint' : 'Need a Hint? Reveal Approach'}</span>
              </button>

              {showHint && (
                <div className="mt-3 rounded-2xl border border-[#FDE29B] bg-[#FFF5D9]/45 p-4 text-xs font-medium text-[#525573]">
                  <strong className="text-[#A26E00]">Club Hint:</strong> {todayProblem.hint}
                </div>
              )}
            </div>
          </div>

          <div className="mt-6 border-t border-[#E9E9F2] pt-5">
            <a
              href={todayProblem.leetcodeUrl}
              target="_blank"
              rel="noreferrer"
              className="flex w-full items-center justify-center gap-2 rounded-xl border border-[#7357E8] bg-[#EEE9FF]/50 px-5 py-3 text-sm font-bold text-[#5741C8] transition hover:bg-[#EEE9FF]"
            >
              <span>
                {windowState === 'closed'
                  ? `Practice #${todayProblem.leetcodeNumber} on LeetCode`
                  : `Open #${todayProblem.leetcodeNumber} on LeetCode`}
              </span>
              <ExternalLink className="h-4 w-4" />
            </a>
          </div>
        </section>

        <div className="lg:col-span-6">
          <SubmissionPanel
            key={`${todayProblem.day}-${todayProblem.status}-${todayProblem.submission?.submittedAt || 'new'}`}
            problem={todayProblem}
          />
        </div>
      </div>
    </div>
  );
}
