import { AnimatePresence, motion } from 'framer-motion';
import { Calendar, CheckCircle2, ExternalLink, Sparkles, Tag, TimerOff, X } from 'lucide-react';
import { Link } from 'react-router-dom';
import { SUBMISSION_STATUS } from '../../utils/calendarStatus';
import { formatDecDisplayDate, formatISTTimeString } from '../../utils/dates';
import { DifficultyBadge, StatusBadge } from '../common/StatusBadge';

export function ProblemDetailModal({ problem, onClose }) {
  if (!problem) return null;

  const isMissedOrClosed =
    problem.status === SUBMISSION_STATUS.MISSED || problem.status === SUBMISSION_STATUS.CLOSED;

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
          onClick={(e) => e.stopPropagation()}
          className="relative w-full max-w-xl rounded-3xl border border-[#E9E9F2] bg-white p-6 shadow-2xl sm:p-7"
        >
          <button
            type="button"
            onClick={onClose}
            aria-label="Close problem details"
            className="absolute top-5 right-5 rounded-xl p-1.5 text-[#777B98] hover:bg-[#F0F1FA]"
          >
            <X className="h-5 w-5" />
          </button>

          <div className="flex flex-wrap items-center gap-2 pr-8">
            <span className="inline-flex items-center gap-1 rounded-full bg-[#EEE9FF] px-3 py-1 text-xs font-bold text-[#5741C8]">
              <Calendar className="h-3.5 w-3.5" />
              Day {problem.day} • {formatDecDisplayDate(problem.day, { short: true })}
            </span>
            <DifficultyBadge difficulty={problem.difficulty} />
            <StatusBadge status={problem.status} />
          </div>

          <h3 className="mt-4 text-2xl font-extrabold text-[#252640]">
            #{problem.leetcodeNumber}. {problem.title}
          </h3>

          <div className="mt-2 flex flex-wrap items-center gap-3 text-xs font-semibold text-[#777B98]">
            <span className="inline-flex items-center gap-1 text-[#5741C8]">
              <Tag className="h-3.5 w-3.5" />
              {problem.topic}
            </span>
            <span className="inline-flex items-center gap-1 text-[#A26E00]">
              <Sparkles className="h-3.5 w-3.5" />
              {problem.status === SUBMISSION_STATUS.ACCEPTED
                ? `+${problem.earnedPoints} total earned (+${problem.earnedDifficultyPoints} diff, +${problem.earnedTimeBonus} time)`
                : `${problem.points} base points`}
            </span>
          </div>

          <p className="mt-4 text-sm leading-relaxed text-[#525573]">{problem.summary}</p>

          <div className="mt-4 rounded-2xl bg-[#F6F7FC] p-4 text-xs text-[#525573]">
            <strong className="text-[#252640]">Club Strategy Hint:</strong> {problem.hint}
          </div>

          {problem.submission && (
            <div className="mt-4 rounded-2xl border border-[#E9E9F2] bg-white p-4 text-xs">
              <p className="font-bold text-[#252640]">Your Submission Record</p>
              <p className="mt-1 text-[#777B98]">
                Submitted {formatISTTimeString(problem.submission.submittedAt)} IST
              </p>
              <a
                href={problem.submission.submissionUrl}
                target="_blank"
                rel="noreferrer"
                className="mt-1 inline-flex items-center gap-1 break-all font-bold text-[#7357E8] hover:underline"
              >
                {problem.submission.submissionUrl}
                <ExternalLink className="h-3 w-3 shrink-0" />
              </a>
            </div>
          )}

          {isMissedOrClosed && (
            <div className="mt-4 flex items-start gap-2.5 rounded-xl border border-[#FFC7C4] bg-[#FFEBE9]/75 px-4 py-3 text-xs font-semibold text-[#9F332F]">
              <TimerOff className="mt-0.5 h-4 w-4 shrink-0 text-[#C8433E]" />
              <span>
                This challenge&apos;s submission window has ended. Solve it on LeetCode for independent practice — points and streaks remain locked.
              </span>
            </div>
          )}

          <div className="mt-6 flex flex-wrap items-center gap-3">
            <a
              href={problem.leetcodeUrl}
              target="_blank"
              rel="noreferrer"
              className="inline-flex flex-1 items-center justify-center gap-2 rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-4 py-2.5 text-xs font-bold text-[#252640] transition hover:bg-[#EEE9FF]/60"
            >
              <span>{isMissedOrClosed ? 'Practice on LeetCode' : 'Open on LeetCode'}</span>
              <ExternalLink className="h-3.5 w-3.5 text-[#7357E8]" />
            </a>
            {problem.isToday && problem.isWindowOpen && problem.status !== SUBMISSION_STATUS.ACCEPTED && (
              <Link
                to="/today"
                onClick={onClose}
                className="inline-flex flex-1 items-center justify-center gap-2 rounded-xl btn-primary-gradient px-4 py-2.5 text-xs font-bold text-white shadow-sm"
              >
                <CheckCircle2 className="h-3.5 w-3.5" />
                <span>Open Challenge</span>
              </Link>
            )}
          </div>
        </motion.div>
      </motion.div>
    </AnimatePresence>
  );
}
