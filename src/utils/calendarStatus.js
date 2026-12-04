/**
 * Centralized calendar day status resolution.
 * Distinguishes: accepted (green), missed (red), pending (amber),
 * active/open or closed today (purple/blue outline), locked future (grey + lock), finale.
 */

import { isTimestampWithinSubmissionWindow } from './dates';

export const SUBMISSION_STATUS = {
  NOT_SUBMITTED: 'not_submitted',
  PENDING: 'pending',
  ACCEPTED: 'accepted',
  REJECTED: 'rejected',
  SUPERSEDED: 'superseded',
  MISSED: 'missed',
  MISSING: 'missing',
  CLOSED: 'closed',
  LOCKED: 'locked',
  FINALE: 'finale',
};

export function resolveCalendarDayStatus({
  dayNumber,
  submission,
  currentCompetitionDay,
  windowState,
}) {
  if (dayNumber > currentCompetitionDay) {
    return dayNumber === 31 ? SUBMISSION_STATUS.FINALE : SUBMISSION_STATUS.LOCKED;
  }

  if (dayNumber === 31) {
    return SUBMISSION_STATUS.FINALE;
  }

  if (submission) {
    if (submission.status === SUBMISSION_STATUS.ACCEPTED) {
      return SUBMISSION_STATUS.ACCEPTED;
    }
    if (submission.status === SUBMISSION_STATUS.PENDING) {
      return SUBMISSION_STATUS.PENDING;
    }
    if (submission.status === SUBMISSION_STATUS.REJECTED) {
      if (dayNumber < currentCompetitionDay) {
        return SUBMISSION_STATUS.MISSED;
      }
      // On today: if window closed, student can no longer resubmit -> missed/closed
      return windowState === 'open' ? SUBMISSION_STATUS.REJECTED : SUBMISSION_STATUS.CLOSED;
    }
  }

  if (dayNumber < currentCompetitionDay) {
    return SUBMISSION_STATUS.MISSED;
  }

  // dayNumber === currentCompetitionDay
  if (windowState === 'open') {
    return SUBMISSION_STATUS.NOT_SUBMITTED;
  }

  // Submission window closed for today without accepted or pending submission
  return SUBMISSION_STATUS.CLOSED;
}

export function isSubmissionAcceptedAndValid(submission, dayNumber) {
  if (!submission || submission.status !== SUBMISSION_STATUS.ACCEPTED) {
    return false;
  }
  return isTimestampWithinSubmissionWindow(submission.submittedAt, dayNumber);
}
