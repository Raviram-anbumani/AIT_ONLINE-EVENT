import { AlertCircle, Calendar, Clock, Flame, Lightbulb, Sparkles, Tag } from 'lucide-react';
import { useState } from 'react';
import { LockedChallenge } from '../components/challenges/LockedChallenge';
import { SubmissionPanel } from '../components/challenges/SubmissionPanel';
import { MarkdownContent } from '../components/common/MarkdownContent';
import { DifficultyBadge, StatusBadge } from '../components/common/StatusBadge';
import { SubmissionCountdown } from '../components/common/SubmissionCountdown';
import { useChallenges } from '../context/ChallengeContext';
import { SUBMISSION_STATUS } from '../utils/calendarStatus';
import { formatDurationClock, MAX_ARENA_EXITS } from '../utils/arenaConstants';
import { formatDecDisplayDate } from '../utils/dates';
import { calculateCodingActiveTimeBonus, getMatchingCodingTimeTier } from '../utils/scoring';

export default function TodaysQuest() {
  const { todayProblem, todayArenaSummary, scoringConfig, windowState, currentCompDay, stats } =
    useChallenges();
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

  if (todayProblem.status === SUBMISSION_STATUS.MISSING || todayProblem.isMissing) {
    return (
      <div className="space-y-6">
        <SubmissionCountdown />
        <section className="card-surface rounded-3xl border border-[#E9E9F2] p-8 text-center">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-[#FFF5D9] text-[#A26E00]">
            <AlertCircle className="h-6 w-6" />
          </div>
          <h2 className="mt-4 text-xl font-extrabold text-[#252640]">
            Day {todayProblem.day} Challenge Not Assigned Yet
          </h2>
          <p className="mx-auto mt-2 max-w-lg text-sm text-[#525573]">
            The administrator has not scheduled a coding problem for{' '}
            <strong>{formatDecDisplayDate(todayProblem.day, {}, todayProblem.challengeDate)}</strong>{' '}
            yet. Please check back later or contact your coordinator.
          </p>
        </section>
      </div>
    );
  }

  const activeSeconds = todayArenaSummary?.accumulatedActiveSeconds ?? 0;
  const projectedTimeBonus = scoringConfig?.codingTimeBonusEnabled
    ? calculateCodingActiveTimeBonus(activeSeconds, scoringConfig)
    : 0;
  const activeTier = scoringConfig?.codingTimeBonusEnabled
    ? getMatchingCodingTimeTier(activeSeconds, scoringConfig)
    : null;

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
                {formatDecDisplayDate(todayProblem.day, {}, todayProblem.challengeDate)}
              </span>
              <StatusBadge status={todayProblem.status} />
            </div>

            <h2 className="mt-4 text-2xl font-extrabold text-[#252640] sm:text-3xl">
              {todayProblem.title}
            </h2>

            <div className="mt-3 flex flex-wrap items-center gap-2.5">
              <DifficultyBadge difficulty={todayProblem.difficulty} />
              <span className="inline-flex items-center gap-1 rounded-full bg-[#FFF5D9] px-3 py-1 text-xs font-extrabold text-[#A26E00]">
                <Sparkles className="h-3.5 w-3.5" />+{todayProblem.points} problem pts
                {scoringConfig?.codingTimeBonusEnabled
                  ? ` • Up to +${projectedTimeBonus} active-time bonus (${activeTier?.label || 'Active Timer'})`
                  : ''}
              </span>
              <span className="inline-flex items-center gap-1 rounded-full bg-white/80 px-3 py-1 text-xs font-semibold text-[#525573]">
                <Tag className="h-3.5 w-3.5 text-[#54A9F5]" />
                {todayProblem.topic} • ~{todayProblem.estimatedTime}
              </span>
              {activeSeconds > 0 && (
                <span className="inline-flex items-center gap-1 rounded-full bg-[#EAF4FE] px-3 py-1 text-xs font-bold text-[#1D5FA8]">
                  <Clock className="h-3.5 w-3.5" />
                  Active Coding Time: {formatDurationClock(activeSeconds)}
                </span>
              )}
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
          <div className="space-y-4">
            <div>
              <h3 className="text-lg font-extrabold text-[#252640]">Mission Brief</h3>
              <div className="mt-2.5">
                <MarkdownContent content={todayProblem.description || todayProblem.summary} />
              </div>
            </div>

            {todayProblem.inputFormat && (
              <div className="rounded-2xl border border-[#E9E9F2] bg-[#F6F7FC] p-4">
                <p className="text-xs font-extrabold uppercase tracking-wide text-[#777B98]">
                  Input Format
                </p>
                <div className="mt-1.5">
                  <MarkdownContent content={todayProblem.inputFormat} className="text-xs" />
                </div>
              </div>
            )}

            {todayProblem.outputFormat && (
              <div className="rounded-2xl border border-[#E9E9F2] bg-[#F6F7FC] p-4">
                <p className="text-xs font-extrabold uppercase tracking-wide text-[#777B98]">
                  Output Format
                </p>
                <div className="mt-1.5">
                  <MarkdownContent content={todayProblem.outputFormat} className="text-xs" />
                </div>
              </div>
            )}

            {Array.isArray(todayProblem.examples) && todayProblem.examples.length > 0 && (
              <div className="space-y-2.5">
                <p className="text-xs font-extrabold uppercase tracking-wide text-[#777B98]">
                  Examples
                </p>
                {todayProblem.examples.map((ex, i) => (
                  <div
                    key={i}
                    className="rounded-2xl border border-[#E9E9F2] bg-[#F6F7FC] p-3.5 text-xs"
                  >
                    <p className="font-extrabold text-[#5741C8]">Example {i + 1}</p>
                    {ex.input !== undefined && ex.input !== '' && (
                      <p className="mt-1.5">
                        <strong className="text-[#252640]">Input: </strong>
                        <code className="rounded bg-white px-2 py-0.5 font-mono text-[#252640]">
                          {ex.input}
                        </code>
                      </p>
                    )}
                    {ex.output !== undefined && ex.output !== '' && (
                      <p className="mt-1">
                        <strong className="text-[#252640]">Output: </strong>
                        <code className="rounded bg-white px-2 py-0.5 font-mono text-[#1E8E68]">
                          {ex.output}
                        </code>
                      </p>
                    )}
                    {ex.explanation && (
                      <p className="mt-1 text-[11px] text-[#525573]">
                        <strong>Explanation:</strong> {ex.explanation}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            )}

            {todayProblem.constraintsText && (
              <div className="rounded-2xl border border-[#E9E9F2] bg-[#F6F7FC] p-4">
                <p className="text-xs font-extrabold uppercase tracking-wide text-[#777B98]">
                  Constraints
                </p>
                <pre className="mt-1.5 whitespace-pre-wrap font-mono text-xs text-[#252640]">
                  {todayProblem.constraintsText}
                </pre>
              </div>
            )}

            <div className="rounded-2xl bg-[#F6F7FC] p-4">
              <p className="text-xs font-extrabold uppercase tracking-wide text-[#777B98]">
                Daily Assessment &amp; Arena Rules
              </p>
              <ol className="mt-2.5 space-y-2 text-xs font-medium text-[#525573]">
                <li>
                  1. Write and submit your code inside the Proctored Coding Arena (12:00 AM – 11:59:59 PM IST).
                </li>
                <li>
                  2. Fullscreen mode is required; maximum {todayArenaSummary?.maxExits ?? MAX_ARENA_EXITS} unsuccessful arena exits are allowed per challenge.
                </li>
                <li>
                  3. Copy, cut, paste, and drag-and-drop are strictly disabled inside the Coding Arena editor.
                </li>
                <li>
                  4. Time bonus depends strictly on your active coding timer inside the arena — admin review wait time does not reduce it.
                </li>
                <li>
                  5. Current streak: <strong>{stats.currentStreak} days</strong> (Best: {stats.longestStreak} days).
                </li>
              </ol>
            </div>

            {todayProblem.hint && (
              <div>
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
            )}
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
