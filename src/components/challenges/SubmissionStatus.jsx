import { CheckCircle2, Clock, ExternalLink, RefreshCw, TimerOff, XCircle } from 'lucide-react';
import { SUBMISSION_STATUS } from '../../utils/calendarStatus';
import { formatISTTimeString } from '../../utils/dates';

export function SubmissionStatus({ problem }) {
  const { status, submission, earnedDifficultyPoints, earnedTimeBonus, earnedPoints } = problem;

  if (status === SUBMISSION_STATUS.ACCEPTED && submission) {
    return (
      <div className="rounded-2xl border border-[#B9EBD7] bg-[#E5F8F0] p-5">
        <div className="flex items-start gap-3">
          <CheckCircle2 className="mt-0.5 h-6 w-6 shrink-0 text-[#1E8E68]" />
          <div className="min-w-0 flex-1">
            <p className="text-base font-extrabold text-[#1E8E68]">
              Accepted &amp; Verified! +{earnedPoints} Points
            </p>
            <p className="mt-1 text-xs font-semibold text-[#256D55]">
              +{earnedDifficultyPoints} {problem.difficulty} problem points • +{earnedTimeBonus} solving-time bonus
            </p>
            <div className="mt-3 space-y-1 text-xs text-[#256D55]">
              <p>
                <strong>Submitted At:</strong> {formatISTTimeString(submission.submittedAt)} IST
              </p>
              <p>
                <strong>Verified At:</strong> {formatISTTimeString(submission.reviewedAt)} IST
              </p>
              <a
                href={submission.submissionUrl}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 font-bold text-[#1E8E68] underline"
              >
                View Submitted LeetCode Link <ExternalLink className="h-3 w-3" />
              </a>
            </div>
          </div>
        </div>
      </div>
    );
  }

  if (status === SUBMISSION_STATUS.PENDING && submission) {
    return (
      <div className="rounded-2xl border border-[#FDE29B] bg-[#FFF5D9] p-5">
        <div className="flex items-start gap-3">
          <Clock className="mt-0.5 h-6 w-6 shrink-0 text-[#A26E00]" />
          <div className="min-w-0 flex-1">
            <p className="text-base font-extrabold text-[#A26E00]">Pending Verification</p>
            <p className="mt-1 text-xs font-medium text-[#8A5D00]">
              Received within today&apos;s submission window. Eligible difficulty + time bonus points will be calculated from your original submission timestamp once accepted.
            </p>
            <div className="mt-3 space-y-1 text-xs text-[#8A5D00]">
              <p>
                <strong>Original Timestamp:</strong> {formatISTTimeString(submission.submittedAt)} IST
              </p>
              <p>
                <strong>LeetCode Handle:</strong> @{submission.leetcodeUsername}
              </p>
              <p className="break-all">
                <strong>Submitted URL:</strong>{' '}
                <a
                  href={submission.submissionUrl}
                  target="_blank"
                  rel="noreferrer"
                  className="font-bold underline"
                >
                  {submission.submissionUrl}
                </a>
              </p>
            </div>
          </div>
        </div>
      </div>
    );
  }

  if (status === SUBMISSION_STATUS.REJECTED && submission) {
    return (
      <div className="rounded-2xl border border-[#FFC7C4] bg-[#FFEBE9] p-4">
        <div className="flex items-start gap-3">
          <XCircle className="mt-0.5 h-5 w-5 shrink-0 text-[#C8433E]" />
          <div>
            <p className="text-sm font-extrabold text-[#C8433E]">Submission Rejected</p>
            <p className="mt-1 text-xs font-medium text-[#9F332F]">
              <strong>Reviewer reason:</strong>{' '}
              {submission.rejectionReason || submission.reviewerNote || 'No reason provided.'}
            </p>
            {problem.isWindowOpen ? (
              <p className="mt-1.5 inline-flex items-center gap-1 text-xs font-bold text-[#C8433E]">
                <RefreshCw className="h-3.5 w-3.5" />
                Resubmit below before 11:59 PM IST.
              </p>
            ) : (
              <p className="mt-1.5 text-xs font-bold text-[#9F332F]">
                Today&apos;s submission window has closed.
              </p>
            )}
          </div>
        </div>
      </div>
    );
  }

  if (status === SUBMISSION_STATUS.CLOSED || status === SUBMISSION_STATUS.MISSED) {
    return (
      <div className="rounded-2xl border border-[#FFC7C4] bg-[#FFEBE9] p-5">
        <div className="flex items-start gap-3">
          <TimerOff className="mt-0.5 h-5 w-5 shrink-0 text-[#C8433E]" />
          <div>
            <p className="text-sm font-extrabold text-[#C8433E]">
              {status === SUBMISSION_STATUS.CLOSED
                ? "Today's submission window has closed."
                : "This challenge's submission window has ended."}
            </p>
            <p className="mt-1 text-xs font-medium text-[#9F332F]">
              Submissions are only accepted between 12:00 AM and 11:59:59 PM IST on the assigned day. You can still solve this problem independently via Practice on LeetCode without affecting Decade Dash points or streaks.
            </p>
          </div>
        </div>
      </div>
    );
  }

  return null;
}
