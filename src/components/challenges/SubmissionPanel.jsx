import {
  AlertTriangle,
  Code2,
  History,
  Lock,
  Maximize2,
  ShieldCheck,
} from 'lucide-react';
import { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useChallenges } from '../../context/ChallengeContext';
import {
  CODING_ASSESSMENT_RULES,
  formatDurationClock,
  getLanguageMeta,
  MAX_ARENA_EXITS,
  SUPPORTED_LANGUAGES,
} from '../../utils/arenaConstants';
import { SUBMISSION_STATUS } from '../../utils/calendarStatus';
import { formatISTTimeString } from '../../utils/dates';
import { InstructionsModal } from '../arena/InstructionsModal';
import { ArenaStatusBadge, StatusBadge } from '../common/StatusBadge';
import { SubmissionStatus } from './SubmissionStatus';

export function SubmissionPanel({ problem }) {
  const navigate = useNavigate();
  const {
    todayArenaSummary,
    submissionsList,
    acceptArenaRules,
    competitionInfo,
  } = useChallenges();

  const [instructionsOpen, setInstructionsOpen] = useState(false);
  const [startingArena, setStartingArena] = useState(false);
  const [startError, setStartError] = useState('');
  const [expandedSubId, setExpandedSubId] = useState(null);

  const challengeSubmissions = useMemo(() => {
    return (submissionsList || [])
      .filter((s) => s.challengeId === problem.id || s.day === problem.day)
      .sort((a, b) => b.attemptNumber - a.attemptNumber);
  }, [submissionsList, problem.id, problem.day]);

  const exitsUsed = todayArenaSummary?.exitsUsed ?? 0;
  const maxExits = todayArenaSummary?.maxExits ?? MAX_ARENA_EXITS;
  const exitsRemaining = todayArenaSummary?.exitsRemaining ?? Math.max(0, maxExits - exitsUsed);
  const arenaStatus = todayArenaSummary?.arenaStatus || 'NOT_STARTED';
  const attemptsExhausted = exitsRemaining <= 0;

  const isAccepted = problem.status === SUBMISSION_STATUS.ACCEPTED || arenaStatus === 'COMPLETED_ACCEPTED';
  const isClosed =
    !problem.isWindowOpen ||
    problem.status === SUBMISSION_STATUS.CLOSED ||
    problem.status === SUBMISSION_STATUS.MISSED ||
    arenaStatus === 'WINDOW_CLOSED';

  const canEnterArena = !isAccepted && !isClosed && !attemptsExhausted;

  const enabledLanguages = useMemo(() => {
    const allowedIds =
      problem.supportedLanguages?.length > 0
        ? problem.supportedLanguages
        : competitionInfo?.supported_languages || SUPPORTED_LANGUAGES.map((l) => l.id);
    const filtered = SUPPORTED_LANGUAGES.filter((l) => allowedIds.includes(l.id));
    return filtered.length > 0 ? filtered : SUPPORTED_LANGUAGES;
  }, [problem.supportedLanguages, competitionInfo]);

  const handleConfirmInstructions = async ({ selectedLanguage }) => {
    if (startingArena) return;
    setStartingArena(true);
    setStartError('');

    // Attempt fullscreen right inside user-gesture handler before async call
    try {
      if (document.documentElement?.requestFullscreen && !document.fullscreenElement) {
        await document.documentElement.requestFullscreen();
      }
    } catch {
      // CodingArena shows fullscreen-required prompt if browser deferred fullscreen
    }

    const res = await acceptArenaRules(problem.id, {
      consentConfirmed: true,
      selectedLanguage,
    });
    setStartingArena(false);

    if (!res.ok) {
      setStartError(res.error || 'Failed to enter Coding Arena.');
      return;
    }

    setInstructionsOpen(false);
    navigate(`/arena/${problem.id}`);
  };

  const buttonLabel = useMemo(() => {
    if (arenaStatus === 'IN_PROGRESS') return 'Resume Coding Session';
    if (challengeSubmissions.length > 0 || exitsUsed > 0) return 'Re-enter Coding Arena';
    return 'Start Coding';
  }, [arenaStatus, challengeSubmissions.length, exitsUsed]);

  return (
    <div className="space-y-5">
      <div className="card-surface rounded-3xl p-6 sm:p-7">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E9E9F2] pb-4">
          <div>
            <h2 className="text-lg font-extrabold text-[#252640]">Proctored Coding Arena</h2>
            <p className="mt-0.5 text-xs text-[#777B98]">
              Write and submit your solution in the integrated arena (12:00 AM – 11:59:59 PM IST)
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <ArenaStatusBadge arenaStatus={arenaStatus} />
            <StatusBadge status={problem.status} size="sm" />
          </div>
        </div>

        {/* Exit Attempts Meter */}
        <div className="mt-4 rounded-2xl border border-[#E9E9F2] bg-[#F6F7FC] p-4">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
            <span className="font-extrabold text-[#252640]">
              Coding Arena Exit Allowance
            </span>
            <span
              className={`font-extrabold ${
                attemptsExhausted
                  ? 'text-[#C8433E]'
                  : exitsRemaining === 1
                  ? 'text-[#A26E00]'
                  : 'text-[#5741C8]'
              }`}
            >
              Exits Used: {exitsUsed} / {maxExits} • {exitsRemaining} Remaining
            </span>
          </div>

          <div className="mt-2.5 flex items-center gap-1.5">
            {Array.from({ length: maxExits }, (_, i) => {
              const consumed = i < exitsUsed;
              return (
                <div
                  key={i}
                  className={`h-2 flex-1 rounded-full ${
                    consumed ? 'bg-[#C8433E]' : 'bg-[#D6CBFF]'
                  }`}
                />
              );
            })}
          </div>

          <p className="mt-2 text-[11px] font-medium text-[#777B98]">
            Submitting code, replacing a pending submission, or receiving a rejection never consumes an exit attempt. Only explicitly exiting the arena consumes 1 of {maxExits} attempts.
          </p>
        </div>

        <div className="mt-4 flex items-start gap-2.5 rounded-2xl border border-[#D6CBFF] bg-[#EEE9FF]/60 p-3.5 text-xs text-[#5741C8]">
          <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0" />
          <p className="font-semibold leading-relaxed">
            <strong>Latest Submission Is Considered for Review:</strong> You may submit updated versions within the daily window before acceptance. Administrators review only your latest submission (replacing prior pending versions in the active queue while retaining earlier snapshots for record-keeping). Accepted solutions complete and lock the challenge.
          </p>
        </div>

        <div className="mt-5 space-y-4">
          <SubmissionStatus problem={problem} />

          {/* Exhausted Notice */}
          {!isAccepted && attemptsExhausted && (
            <div className="flex items-start gap-2.5 rounded-2xl border border-[#FFC7C4] bg-[#FFEBE9] p-4 text-xs text-[#9F332F]">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[#C8433E]" />
              <div>
                <p className="font-extrabold text-[#C8433E]">
                  Maximum Coding Arena Exit Attempts Reached ({maxExits} / {maxExits})
                </p>
                <p className="mt-1">
                  You have exhausted all {maxExits} unsuccessful exits for today&apos;s challenge. Any previously submitted code versions remain visible to administrators for review.
                </p>
              </div>
            </div>
          )}

          {/* Start / Resume Coding Arena Action Button */}
          {!isAccepted && (
            <div className="pt-1">
              <button
                type="button"
                disabled={!canEnterArena}
                onClick={() => {
                  setStartError('');
                  setInstructionsOpen(true);
                }}
                className="flex w-full items-center justify-center gap-2 rounded-2xl btn-primary-gradient px-6 py-3.5 text-sm font-extrabold text-white shadow-sm transition disabled:cursor-not-allowed disabled:opacity-50"
              >
                {attemptsExhausted || isClosed ? (
                  <Lock className="h-4 w-4" />
                ) : (
                  <Maximize2 className="h-4 w-4" />
                )}
                <span>
                  {attemptsExhausted
                    ? `Arena Locked (${maxExits}/${maxExits} Exits Used)`
                    : isClosed
                    ? 'Assessment Window Closed'
                    : buttonLabel}
                </span>
              </button>
              {canEnterArena && (
                <p className="mt-2 text-center text-[11px] font-semibold text-[#777B98]">
                  Active Solving Time Recorded: {formatDurationClock(todayArenaSummary?.accumulatedActiveSeconds || 0)} • Languages: {enabledLanguages.map((l) => l.label).join(', ')}
                </p>
              )}
            </div>
          )}

          {/* Submitted Code Versions History */}
          {challengeSubmissions.length > 0 && (
            <div className="rounded-2xl border border-[#E9E9F2] bg-[#F6F7FC] p-4">
              <div className="flex items-center gap-2 text-xs font-extrabold text-[#252640]">
                <History className="h-4 w-4 text-[#7357E8]" />
                <span>Submitted Versions ({challengeSubmissions.length})</span>
              </div>
              <div className="mt-3 space-y-2">
                {challengeSubmissions.map((sub) => {
                  const isOpen = expandedSubId === sub.id;
                  const langLabel = sub.programmingLanguage
                    ? getLanguageMeta(sub.programmingLanguage).label
                    : 'Code Snapshot';
                  return (
                    <div
                      key={sub.id}
                      className="rounded-xl border border-[#E9E9F2] bg-white p-3 text-xs"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <Code2 className="h-3.5 w-3.5 text-[#7357E8]" />
                          <span className="font-extrabold text-[#252640]">
                            Version #{sub.attemptNumber} • {langLabel}
                          </span>
                          {sub.isLatest && (
                            <span className="rounded-full bg-[#EEE9FF] px-2 py-0.5 text-[10px] font-extrabold text-[#5741C8]">
                              Latest
                            </span>
                          )}
                          <span className="text-[#777B98]">
                            {formatISTTimeString(sub.submittedAt)} IST
                          </span>
                        </div>
                        <div className="flex items-center gap-2">
                          <StatusBadge status={sub.status} size="sm" />
                          {sub.sourceCode && (
                            <button
                              type="button"
                              onClick={() => setExpandedSubId(isOpen ? null : sub.id)}
                              className="text-[11px] font-bold text-[#5741C8] hover:underline"
                            >
                              {isOpen ? 'Hide Code' : 'View Code'}
                            </button>
                          )}
                        </div>
                      </div>
                      {isOpen && sub.sourceCode && (
                        <pre className="mt-2.5 max-h-56 overflow-auto rounded-lg bg-[#1B1D2C] p-3 font-mono text-[11px] text-[#E4E7F5]">
                          {sub.sourceCode}
                        </pre>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </div>
      </div>

      <InstructionsModal
        isOpen={instructionsOpen}
        challengeTitle={problem.title}
        dayNumber={problem.day}
        exitsUsed={exitsUsed}
        exitsRemaining={exitsRemaining}
        maxExits={maxExits}
        hasActiveSession={arenaStatus === 'IN_PROGRESS'}
        supportedLanguages={enabledLanguages}
        initialLanguage={enabledLanguages[0]?.id || 'python3'}
        rulesList={competitionInfo?.competition_rules?.length ? undefined : CODING_ASSESSMENT_RULES}
        isSubmitting={startingArena}
        errorMessage={startError}
        onClose={() => setInstructionsOpen(false)}
        onEnterArena={handleConfirmInstructions}
      />
    </div>
  );
}
