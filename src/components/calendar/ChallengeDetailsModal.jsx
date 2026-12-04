import { AnimatePresence, motion } from 'framer-motion';
import { AlertCircle, Calendar, CheckCircle2, Clock, Sparkles, TimerOff, X } from 'lucide-react';
import { Link } from 'react-router-dom';
import { SUBMISSION_STATUS } from '../../utils/calendarStatus';
import { formatCalendarCardDate, formatDecDisplayDate, formatISTTimeString, SEASON_CONFIG } from '../../utils/dates';
import { LockedChallenge } from '../challenges/LockedChallenge';
import { MarkdownContent } from '../common/MarkdownContent';
import { DifficultyBadge, StatusBadge } from '../common/StatusBadge';
import { SubmissionCountdown } from '../common/SubmissionCountdown';

export function ChallengeDetailsModal({ entry, onClose }) {
  if (!entry) return null;

  const { day, date, isFinale, isLocked, isToday, isWindowOpen, status, problem, submission } = entry;
  const formattedDate = formatCalendarCardDate(date, day);

  return (
    <AnimatePresence>
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        className="fixed inset-0 z-50 flex items-center justify-center bg-[#252640]/40 p-4 backdrop-blur-xs"
        onClick={onClose}
      >
        <motion.div
          initial={{ opacity: 0, scale: 0.94, y: 12 }}
          animate={{ opacity: 1, scale: 1, y: 0 }}
          exit={{ opacity: 0, scale: 0.95, y: 8 }}
          transition={{ duration: 0.18 }}
          onClick={(e) => e.stopPropagation()}
          className="relative w-full max-w-lg rounded-3xl border border-[#E9E9F2] bg-white p-6 shadow-2xl sm:p-7"
        >
          <button
            type="button"
            onClick={onClose}
            aria-label="Close day details"
            className="absolute top-5 right-5 rounded-xl p-1.5 text-[#777B98] transition hover:bg-[#F0F1FA] hover:text-[#252640]"
          >
            <X className="h-5 w-5" />
          </button>

          {/* Future Locked Day: ZERO problem info exposed */}
          {isLocked ? (
            <div className="pt-2">
              <LockedChallenge
                dayNumber={day}
                dateStr={date}
                message={
                  isFinale
                    ? `Event Finale • ${formattedDate}`
                    : "Challenge locked! Today's problem comes first."
                }
                subMessage={
                  isFinale
                    ? `Decade Dash concludes ${formattedDate}. Winners announced in ${SEASON_CONFIG.winnerAnnouncementWindow}.`
                    : 'Your next challenge is waiting. Come back tomorrow!'
                }
              />
            </div>
          ) : isFinale ? (
            <div className="space-y-4 pt-2">
              <span className="inline-flex items-center gap-1.5 rounded-full bg-[#EEE9FF] px-3 py-1 text-xs font-bold text-[#5741C8]">
                <Calendar className="h-3.5 w-3.5" />
                {formattedDate} • Event Finale
              </span>
              <h3 className="text-xl font-extrabold text-[#252640]">{entry.title}</h3>
              <p className="text-sm leading-relaxed text-[#525573]">{entry.summary}</p>
              <div className="rounded-2xl border border-[#D6CBFF] bg-[#EEE9FF]/50 p-4 text-xs font-semibold text-[#5741C8]">
                <Sparkles className="mr-1.5 inline h-4 w-4" />
                Winners announced: {SEASON_CONFIG.winnerAnnouncementWindow}
              </div>
            </div>
          ) : status === SUBMISSION_STATUS.MISSING || !problem ? (
            <div className="space-y-4 pt-2">
              <div className="flex flex-wrap items-center gap-2 pr-8">
                <span className="inline-flex items-center gap-1.5 rounded-full bg-[#EEE9FF] px-3 py-1 text-xs font-bold text-[#5741C8]">
                  <Calendar className="h-3.5 w-3.5" />
                  Challenge Day {day}
                </span>
                <span className="text-xs font-semibold text-[#777B98]">
                  {formatDecDisplayDate(day, { short: false }, date)}
                </span>
                <StatusBadge status={SUBMISSION_STATUS.MISSING} />
              </div>
              <div className="flex items-start gap-3 rounded-2xl border border-[#FDE29B] bg-[#FFF5D9]/65 p-4 text-xs text-[#8A5D00]">
                <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-[#A26E00]" />
                <div>
                  <p className="font-extrabold">No Challenge Assigned Yet</p>
                  <p className="mt-1">
                    An administrator has not scheduled a coding problem for this competition day.
                  </p>
                </div>
              </div>
            </div>
          ) : (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center gap-2 pr-8">
                <span className="inline-flex items-center gap-1.5 rounded-full bg-[#EEE9FF] px-3 py-1 text-xs font-bold text-[#5741C8]">
                  <Calendar className="h-3.5 w-3.5" />
                  Challenge Day {day}
                </span>
                <span className="text-xs font-semibold text-[#777B98]">
                  {formatDecDisplayDate(day, { short: false }, date)}
                </span>
                {isToday && (
                  <span className="rounded-full bg-[#7357E8] px-2.5 py-0.5 text-[11px] font-bold text-white">
                    Today
                  </span>
                )}
              </div>

              <div>
                <h3 className="text-xl font-extrabold text-[#252640]">
                  {problem?.title || `Day ${day} Challenge`}
                </h3>
                <div className="mt-2.5 flex flex-wrap items-center gap-2">
                  {problem?.difficulty && <DifficultyBadge difficulty={problem.difficulty} />}
                  <StatusBadge status={status} />
                  {status === SUBMISSION_STATUS.ACCEPTED && (
                    <span className="rounded-full bg-[#E5F8F0] px-3 py-1 text-xs font-extrabold text-[#1E8E68]">
                      +{Number(entry.earnedDifficultyPoints ?? 0)} diff • +{Number(entry.earnedTimeBonus ?? 0)} time
                    </span>
                  )}
                </div>
              </div>

              {problem?.summary && (
                <MarkdownContent content={problem.summary} />
              )}

              {/* Today's Countdown when open */}
              {isToday && isWindowOpen && status !== SUBMISSION_STATUS.ACCEPTED && (
                <SubmissionCountdown compact />
              )}

              {/* Accepted Info */}
              {status === SUBMISSION_STATUS.ACCEPTED && submission && (
                <div className="space-y-2 rounded-2xl border border-[#B9EBD7] bg-[#E5F8F0]/75 p-4 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-[#256D55]">Difficulty + Active-Time Bonus</span>
                    <span className="font-extrabold text-[#1E8E68]">+{Number(entry.earnedPoints ?? 0)} pts</span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-[#256D55]">Original Submission</span>
                    <span className="font-semibold text-[#1E8E68]">
                      {formatISTTimeString(submission.submittedAt)} IST
                    </span>
                  </div>
                  {submission.submissionMode === 'coding_arena' && (
                    <div className="border-t border-[#B9EBD7] pt-2 font-bold text-[#1E8E68]">
                      Submitted via Proctored Coding Arena
                      {submission.programmingLanguage
                        ? ` (${submission.programmingLanguage.toUpperCase()})`
                        : ''}
                    </div>
                  )}
                </div>
              )}

              {/* Pending Info */}
              {status === SUBMISSION_STATUS.PENDING && submission && (
                <div className="space-y-1.5 rounded-2xl border border-[#FDE29B] bg-[#FFF5D9]/80 p-4 text-xs text-[#8A5D00]">
                  <p className="flex items-center gap-1.5 font-extrabold">
                    <Clock className="h-4 w-4" /> Pending Verification (0 pts awarded yet)
                  </p>
                  <p>Submitted: {formatISTTimeString(submission.submittedAt)} IST</p>
                  {submission.submissionMode === 'coding_arena' && (
                    <p className="font-bold">
                      Submitted via Coding Arena
                      {submission.programmingLanguage
                        ? ` (${submission.programmingLanguage.toUpperCase()})`
                        : ''}
                    </p>
                  )}
                </div>
              )}

              {/* Missed / Closed Read-Only Info — NEVER shows a submission form */}
              {(status === SUBMISSION_STATUS.MISSED || status === SUBMISSION_STATUS.CLOSED) && (
                <div className="rounded-2xl border border-[#FFC7C4] bg-[#FFEBE9]/85 p-4 text-xs text-[#9F332F]">
                  <p className="flex items-center gap-1.5 font-extrabold text-[#C8433E]">
                    <TimerOff className="h-4 w-4" />
                    This challenge&apos;s submission window has ended.
                  </p>
                  <p className="mt-1">
                    Points and streaks for this competition day are finalized.
                  </p>
                </div>
              )}

              {/* Actions */}
              {isToday && isWindowOpen && status !== SUBMISSION_STATUS.ACCEPTED && (
                <div className="flex flex-wrap items-center gap-2.5 pt-1">
                  <Link
                    to="/today"
                    onClick={onClose}
                    className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl btn-primary-gradient px-4 py-2.5 text-xs font-bold text-white shadow-sm"
                  >
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    <span>Open Today&apos;s Quest</span>
                  </Link>
                </div>
              )}
            </div>
          )}
        </motion.div>
      </motion.div>
    </AnimatePresence>
  );
}
