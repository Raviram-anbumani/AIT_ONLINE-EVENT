/**
 * Student-facing Challenge Service (Authoritative API Response Filtering Layer).
 *
 * CRITICAL CONFIDENTIALITY GUARANTEE:
 * Only this service touches the simulated backend schedule (`_internalReadFullSchedule`).
 * It strictly strips every challenge where `day > currentCompetitionDay` so future
 * problem titles, difficulties, descriptions, and URLs are NEVER returned to student state.
 */

import { DECEMBER_SEASON_META } from '../data/mockProblems';
import { _internalReadFullSchedule } from '../serverMock/adminChallengeSchedule';
import {
  isSubmissionAcceptedAndValid,
  resolveCalendarDayStatus,
  SUBMISSION_STATUS,
} from '../utils/calendarStatus';
import {
  buildLockedCalendarSlot,
  filterVisibleChallenges,
} from '../utils/challengeVisibility';
import {
  getCompetitionDayFromIST,
  getDecDateString,
  getSubmissionWindowState,
} from '../utils/dates';
import { calculateTimeBonus, getDifficultyPoints } from '../utils/scoring';

export function getVisibleProblemsByDayMap(now) {
  const currentCompDay = getCompetitionDayFromIST(now);
  const visible = filterVisibleChallenges(_internalReadFullSchedule(), currentCompDay);
  return visible.reduce((acc, item) => {
    acc[item.day] = item;
    return acc;
  }, {});
}

export function getVisibleProblemsWithStatus(submissionsByDay, now) {
  const currentCompDay = getCompetitionDayFromIST(now);
  const windowState = getSubmissionWindowState(now);
  const visible = filterVisibleChallenges(_internalReadFullSchedule(), currentCompDay);

  return visible.map((problem) => {
    const submission = submissionsByDay[problem.day] || null;
    const status = resolveCalendarDayStatus({
      dayNumber: problem.day,
      submission,
      currentCompetitionDay: currentCompDay,
      windowState,
    });

    const isAccepted = isSubmissionAcceptedAndValid(submission, problem.day);
    const earnedDifficultyPoints = isAccepted ? getDifficultyPoints(problem.difficulty) : 0;
    const earnedTimeBonus = isAccepted
      ? calculateTimeBonus(submission.submittedAt, problem.day)
      : 0;

    return {
      ...problem,
      status,
      submission,
      earnedDifficultyPoints,
      earnedTimeBonus,
      earnedPoints: earnedDifficultyPoints + earnedTimeBonus,
      isToday: problem.day === currentCompDay && currentCompDay <= 30,
      isWindowOpen: problem.day === currentCompDay && windowState === 'open',
      isMissed:
        status === SUBMISSION_STATUS.MISSED ||
        (problem.day === currentCompDay && status === SUBMISSION_STATUS.CLOSED),
    };
  });
}

export function getVisibleCalendarSlots(submissionsByDay, now) {
  const currentCompDay = getCompetitionDayFromIST(now);
  const windowState = getSubmissionWindowState(now);
  const visibleMap = getVisibleProblemsWithStatus(submissionsByDay, now).reduce((acc, item) => {
    acc[item.day] = item;
    return acc;
  }, {});

  const slots = [];

  for (let day = 1; day <= 31; day += 1) {
    const date = getDecDateString(day);

    // Future day (> currentCompDay): strictly locked placeholder with ZERO problem info
    if (day > currentCompDay) {
      slots.push(buildLockedCalendarSlot(day, date, day === 31));
      continue;
    }

    // Day 31 Event Finale when reached
    if (day === 31) {
      slots.push({
        day: 31,
        date,
        isFinale: true,
        isLocked: false,
        isToday: currentCompDay === 31,
        status: SUBMISSION_STATUS.FINALE,
        title: DECEMBER_SEASON_META.finaleTitle,
        summary: DECEMBER_SEASON_META.finaleSummary,
      });
      continue;
    }

    const visibleChallenge = visibleMap[day];
    slots.push({
      day,
      date,
      isFinale: false,
      isLocked: false,
      isToday: day === currentCompDay,
      isWindowOpen: day === currentCompDay && windowState === 'open',
      status: visibleChallenge.status,
      problem: visibleChallenge,
      submission: visibleChallenge.submission,
      earnedDifficultyPoints: visibleChallenge.earnedDifficultyPoints,
      earnedTimeBonus: visibleChallenge.earnedTimeBonus,
      earnedPoints: visibleChallenge.earnedPoints,
    });
  }

  return slots;
}
