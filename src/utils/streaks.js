/**
 * Solving streak calculation utilities.
 * - Only Accepted submissions within the day's submission window extend streaks.
 * - Pending, Rejected, Closed, and Missed days NEVER extend the streak.
 * - A missed day resets current streak to 0 while preserving longestStreak.
 */

import { isTimestampWithinSubmissionWindow } from './dates';

export { SUBMISSION_STATUS } from './calendarStatus';

export function isAcceptedChallengeDay(submission, dayNumber) {
  if (!submission || submission.status !== 'accepted') {
    return false;
  }
  return isTimestampWithinSubmissionWindow(submission.submittedAt, dayNumber);
}

/**
 * Extracts all contiguous accepted runs across Days 1..30 up to maxDay.
 */
export function extractAcceptedRuns(submissionsByDay, maxDay = 30) {
  const runs = [];
  let runStart = null;
  let runLength = 0;
  const bound = Math.min(Math.max(maxDay, 0), 30);

  for (let day = 1; day <= bound; day += 1) {
    const sub = submissionsByDay[day];
    if (isAcceptedChallengeDay(sub, day)) {
      if (runStart === null) runStart = day;
      runLength += 1;
    } else if (runLength > 0) {
      runs.push({ startDay: runStart, endDay: day - 1, length: runLength });
      runStart = null;
      runLength = 0;
    }
  }

  if (runLength > 0) {
    runs.push({ startDay: runStart, endDay: bound, length: runLength });
  }

  return runs;
}

/**
 * Computes current active streak and longest historical streak.
 * - If today's challenge is accepted, streak runs backward from today.
 * - If today's window is still open (not accepted yet, pending/not_submitted/rejected),
 *   active streak carries through yesterday (currentDay - 1).
 * - If today's window is already closed without an accepted or pending submission,
 *   today counts as missed and currentStreak resets to 0.
 */
export function calculateStreaks(submissionsByDay, currentCompetitionDay = 12, windowState = 'open') {
  const effectiveDay = Math.min(Math.max(currentCompetitionDay, 0), 30);
  const runs = extractAcceptedRuns(submissionsByDay, effectiveDay);
  const longestStreak = runs.reduce((max, r) => Math.max(max, r.length), 0);

  if (effectiveDay === 0) {
    return { currentStreak: 0, longestStreak: 0, runs: [] };
  }

  const todaySub = submissionsByDay[effectiveDay];
  const todayAccepted = isAcceptedChallengeDay(todaySub, effectiveDay);
  const todayPending = todaySub?.status === 'pending';

  // If today's window closed without accepted or pending submission, today is missed -> streak resets to 0
  if (!todayAccepted && !todayPending && windowState === 'closed') {
    return {
      currentStreak: 0,
      longestStreak,
      runs,
    };
  }

  const anchorDay = todayAccepted ? effectiveDay : Math.max(0, effectiveDay - 1);
  let currentStreak = 0;

  for (let day = anchorDay; day >= 1; day -= 1) {
    if (isAcceptedChallengeDay(submissionsByDay[day], day)) {
      currentStreak += 1;
    } else {
      break;
    }
  }

  return {
    currentStreak,
    longestStreak,
    runs,
  };
}
