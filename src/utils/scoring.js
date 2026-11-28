/**
 * Centralized automated scoring engine for Dec&Dash.
 * Supports full 24-hour competition days (00:00:00 to 23:59:59 IST) with 24 hourly
 * time-bonus levels (+24 pts at 12 AM down to +1 pt at 11 PM IST), while keeping
 * difficulty, daily login, streak milestones, and time intervals configurable.
 */

import { getISTParts, isTimestampWithinSubmissionWindow } from './dates';
import { extractAcceptedRuns } from './streaks';

export const DEFAULT_TIME_BONUS_INTERVALS = Array.from({ length: 24 }, (_, hour) => {
  const hh = String(hour).padStart(2, '0');
  const displayHour =
    hour === 0 ? '12 AM' : hour < 12 ? `${hour} AM` : hour === 12 ? '12 PM' : `${hour - 12} PM`;
  return {
    id: `slot-${hour}`,
    startTime: `${hh}:00`,
    endTime: `${hh}:59`,
    label: `${displayHour} Slot`,
    bonus: 24 - hour, // 24 down to 1 across all 24 hours
  };
});

export const DEFAULT_SCORING_CONFIG = {
  submissionWindowStart: '00:00:00',
  submissionWindowEnd: '23:59:59',
  submissionWindowStartHour: 0,
  submissionWindowEndHour: 24,
  timeBonusMode: 'configurable_24h_intervals',
  timeBonusIntervals: DEFAULT_TIME_BONUS_INTERVALS,
  timeBonusSchedule: Array.from({ length: 24 }, (_, hour) => ({
    hour,
    label: `${hour === 0 ? 12 : hour > 12 ? hour - 12 : hour}:00 ${hour < 12 ? 'AM' : 'PM'}`,
    bonus: 24 - hour,
    fullDayReferenceBonus: 24 - hour,
  })),
  loginPoints: 2,
  easyPoints: 10,
  mediumPoints: 20,
  hardPoints: 30,
  difficultyPoints: {
    Easy: 10,
    Medium: 20,
    Hard: 30,
  },
  streakMilestones: [
    { days: 3, bonus: 5, label: '3-day streak milestone' },
    { days: 7, bonus: 15, label: '7-day streak milestone' },
    { days: 15, bonus: 30, label: '15-day streak milestone' },
    { days: 30, bonus: 100, label: '30-day streak milestone' },
  ],
  allProblemsBonus: {
    requiredCount: 30,
    bonus: 50,
    label: 'All 30 problems solved',
  },
};

export function timeStringToMinutes(hhmm) {
  if (!hhmm || typeof hhmm !== 'string') return -1;
  const [hStr, mStr] = hhmm.split(':');
  const h = Number(hStr);
  const m = Number(mStr);
  if (Number.isNaN(h) || Number.isNaN(m) || h < 0 || h > 23 || m < 0 || m > 59) {
    return -1;
  }
  return h * 60 + m;
}

export function validateTimeBonusIntervals(intervals) {
  if (!Array.isArray(intervals)) {
    return { ok: false, error: 'Intervals must be a list.' };
  }

  const parsed = [];
  for (const item of intervals) {
    const start = timeStringToMinutes(item.startTime);
    const end = timeStringToMinutes(item.endTime);
    const bonus = Number(item.bonus);

    if (start < 0 || end < 0) {
      return { ok: false, error: `Invalid time format in interval "${item.label || item.startTime}".` };
    }
    if (start > end) {
      return {
        ok: false,
        error: `Start time (${item.startTime}) must not be after end time (${item.endTime}).`,
      };
    }
    if (Number.isNaN(bonus) || bonus < 0) {
      return { ok: false, error: 'Bonus values must be non-negative numbers.' };
    }
    parsed.push({ ...item, start, end, bonus });
  }

  parsed.sort((a, b) => a.start - b.start);
  for (let i = 1; i < parsed.length; i += 1) {
    if (parsed[i].start <= parsed[i - 1].end) {
      return {
        ok: false,
        error: `Overlapping time intervals: ${parsed[i - 1].startTime}–${parsed[i - 1].endTime} and ${parsed[i].startTime}–${parsed[i].endTime}.`,
      };
    }
  }

  return { ok: true };
}

export function normalizeScoringConfig(raw) {
  const src = raw && typeof raw === 'object' ? raw : {};
  const easyPoints = Number(src.easyPoints ?? src.easy_points ?? DEFAULT_SCORING_CONFIG.easyPoints);
  const mediumPoints = Number(src.mediumPoints ?? src.medium_points ?? DEFAULT_SCORING_CONFIG.mediumPoints);
  const hardPoints = Number(src.hardPoints ?? src.hard_points ?? DEFAULT_SCORING_CONFIG.hardPoints);
  const loginPoints = Number(src.loginPoints ?? src.login_points ?? DEFAULT_SCORING_CONFIG.loginPoints);
  const dp = src.difficultyPoints && typeof src.difficultyPoints === 'object' ? src.difficultyPoints : {};
  const milestones = Array.isArray(src.streakMilestones)
    ? src.streakMilestones
    : Array.isArray(src.streak_milestones)
    ? src.streak_milestones
    : DEFAULT_SCORING_CONFIG.streakMilestones;
  const intervals = Array.isArray(src.timeBonusIntervals)
    ? src.timeBonusIntervals
    : Array.isArray(src.time_bonus_intervals)
    ? src.time_bonus_intervals
    : DEFAULT_TIME_BONUS_INTERVALS;
  const completionEnabled = Boolean(
    src.completionBonusEnabled ?? src.completion_bonus_enabled ?? src.allProblemsBonus?.enabled ?? false
  );
  const completionBonusVal = Number(
    src.completionBonus ?? src.completion_bonus ?? (completionEnabled ? src.allProblemsBonus?.bonus ?? 0 : 0)
  );

  return {
    ...DEFAULT_SCORING_CONFIG,
    ...src,
    easyPoints,
    mediumPoints,
    hardPoints,
    loginPoints,
    completionBonus: completionBonusVal,
    completionBonusEnabled: completionEnabled,
    difficultyPoints: {
      Easy: Number(dp.Easy ?? easyPoints),
      Medium: Number(dp.Medium ?? mediumPoints),
      Hard: Number(dp.Hard ?? hardPoints),
    },
    timeBonusIntervals: intervals,
    timeBonusSchedule: intervals,
    streakMilestones: milestones,
    allProblemsBonus: {
      enabled: completionEnabled,
      requiredCount: Number(src.allProblemsBonus?.requiredCount ?? 30),
      bonus: completionBonusVal,
      label: src.allProblemsBonus?.label || 'All problems solved',
    },
  };
}

export function getActiveScoringConfig() {
  return normalizeScoringConfig(DEFAULT_SCORING_CONFIG);
}

export function saveScoringConfig(configUpdates) {
  return normalizeScoringConfig({
    ...DEFAULT_SCORING_CONFIG,
    ...(configUpdates || {}),
  });
}

export const SCORING_CONFIG = DEFAULT_SCORING_CONFIG;

export function getDifficultyPoints(difficulty, config = DEFAULT_SCORING_CONFIG) {
  const cfg = config || DEFAULT_SCORING_CONFIG;
  const dp = cfg.difficultyPoints;
  if (dp && dp[difficulty] !== undefined && dp[difficulty] !== null) {
    return Number(dp[difficulty]) || 0;
  }
  if (difficulty === 'Easy') return Number(cfg.easyPoints ?? DEFAULT_SCORING_CONFIG.easyPoints) || 0;
  if (difficulty === 'Medium') return Number(cfg.mediumPoints ?? DEFAULT_SCORING_CONFIG.mediumPoints) || 0;
  if (difficulty === 'Hard') return Number(cfg.hardPoints ?? DEFAULT_SCORING_CONFIG.hardPoints) || 0;
  return 0;
}

/**
 * Calculates solving-time bonus from the ORIGINAL submission timestamp (`submittedAt`)
 * across all 24 hours of the competition day using configured intervals.
 */
export function calculateTimeBonus(
  submittedAtIso,
  targetDay,
  config = DEFAULT_SCORING_CONFIG
) {
  if (!submittedAtIso) return 0;
  if (typeof targetDay === 'number' && !isTimestampWithinSubmissionWindow(submittedAtIso, targetDay)) {
    return 0;
  }

  const cfg = normalizeScoringConfig(config);
  const { hour, minute } = getISTParts(new Date(submittedAtIso));
  const totalMinutes = hour * 60 + minute;

  const matched = (cfg.timeBonusIntervals || []).find((interval) => {
    const start = timeStringToMinutes(interval.startTime);
    const end = timeStringToMinutes(interval.endTime);
    return start >= 0 && end >= 0 && totalMinutes >= start && totalMinutes <= end;
  });

  if (matched) {
    return Math.max(0, Number(matched.bonus) || 0);
  }
  return 0;
}

export function calculateStreakMilestonesBreakdown(
  longestStreak,
  config = DEFAULT_SCORING_CONFIG
) {
  const cfg = normalizeScoringConfig(config);
  const awardedMilestones = (cfg.streakMilestones || []).filter(
    (m) => longestStreak >= m.days
  );
  const totalStreakBonus = awardedMilestones.reduce(
    (sum, m) => sum + (Number(m.bonus) || 0),
    0
  );
  return {
    awardedMilestones,
    totalStreakBonus,
  };
}

export function calculateScoreBreakdown({
  submissionsByDay = {},
  loginDaysByDay = {},
  problemsByDay = {},
  maxDay = 30,
  manualAdjustmentPoints = 0,
  config = getActiveScoringConfig(),
}) {
  let problemPoints = 0;
  let loginPoints = 0;
  let timeBonusPoints = 0;
  let solvedCount = 0;
  let easySolved = 0;
  let mediumSolved = 0;
  let hardSolved = 0;
  let earliestAcceptedTimeMs = Number.MAX_SAFE_INTEGER;

  const dailyLedger = [];
  const bound = Math.min(Math.max(maxDay, 0), 30);

  for (let day = 1; day <= bound; day += 1) {
    const sub = submissionsByDay[day];
    const problem = problemsByDay[day];
    const hasLoggedIn = Boolean(loginDaysByDay[day]);
    const dayLoginPts = hasLoggedIn ? config.loginPoints : 0;
    loginPoints += dayLoginPts;

    const isAcceptedValid =
      sub?.status === 'accepted' && isTimestampWithinSubmissionWindow(sub.submittedAt, day);

    let dayProblemPts = 0;
    let dayTimeBonus = 0;

    if (isAcceptedValid && problem) {
      solvedCount += 1;
      dayProblemPts = getDifficultyPoints(problem.difficulty, config);
      dayTimeBonus = calculateTimeBonus(sub.submittedAt, day, config);

      problemPoints += dayProblemPts;
      timeBonusPoints += dayTimeBonus;

      if (problem.difficulty === 'Easy') easySolved += 1;
      if (problem.difficulty === 'Medium') mediumSolved += 1;
      if (problem.difficulty === 'Hard') hardSolved += 1;

      const subMs = new Date(sub.submittedAt).getTime();
      if (!Number.isNaN(subMs) && subMs < earliestAcceptedTimeMs) {
        earliestAcceptedTimeMs = subMs;
      }
    }

    if (hasLoggedIn || sub || day < bound) {
      dailyLedger.push({
        day,
        problemTitle: problem?.title || `Day ${day}`,
        difficulty: problem?.difficulty || null,
        status: isAcceptedValid ? 'accepted' : sub?.status || 'missed',
        problemPoints: dayProblemPts,
        loginPoints: dayLoginPts,
        timeBonus: dayTimeBonus,
        dayTotal: dayProblemPts + dayLoginPts + dayTimeBonus,
        submittedAt: sub?.submittedAt || null,
      });
    }
  }

  const runs = extractAcceptedRuns(submissionsByDay, bound);
  const longestStreak = runs.reduce((max, r) => Math.max(max, r.length), 0);
  const { awardedMilestones, totalStreakBonus } = calculateStreakMilestonesBreakdown(
    longestStreak,
    config
  );

  const completionBonus =
    config.allProblemsBonus?.enabled && solvedCount >= (config.allProblemsBonus?.requiredCount ?? 30)
      ? config.allProblemsBonus.bonus
      : 0;

  const totalPoints =
    problemPoints +
    loginPoints +
    timeBonusPoints +
    totalStreakBonus +
    completionBonus +
    manualAdjustmentPoints;

  return {
    problemPoints,
    loginPoints,
    timeBonusPoints,
    streakBonus: totalStreakBonus,
    awardedMilestones,
    completionBonus,
    manualAdjustmentPoints,
    totalPoints,
    solvedCount,
    easySolved,
    mediumSolved,
    hardSolved,
    longestStreak,
    earliestAcceptedTimeMs,
    dailyLedger,
  };
}

export function calculatePeerTotalPoints(
  {
    easySolved = 0,
    mediumSolved = 0,
    hardSolved = 0,
    loginDaysCount = 0,
    timeBonusPoints = 0,
    longestStreak = 0,
    manualAdjustmentPoints = 0,
  },
  config = getActiveScoringConfig()
) {
  const solvedCount = easySolved + mediumSolved + hardSolved;
  const problemPoints =
    easySolved * config.easyPoints +
    mediumSolved * config.mediumPoints +
    hardSolved * config.hardPoints;
  const loginPoints = loginDaysCount * config.loginPoints;
  const { totalStreakBonus } = calculateStreakMilestonesBreakdown(longestStreak, config);
  const completionBonus =
    config.allProblemsBonus?.enabled && solvedCount >= (config.allProblemsBonus?.requiredCount ?? 30)
      ? config.allProblemsBonus.bonus
      : 0;

  return (
    problemPoints +
    loginPoints +
    timeBonusPoints +
    totalStreakBonus +
    completionBonus +
    manualAdjustmentPoints
  );
}
