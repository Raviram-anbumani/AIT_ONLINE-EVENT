/**
 * Centralized automated scoring engine configuration for Decade Dash.
 * Uses Coding Active-Time Bonus tiers based on accumulated active coding time
 * inside the Coding Arena (old hour-of-submission bonus has been removed).
 */

import { isTimestampWithinSubmissionWindow } from './dates';
import { extractAcceptedRuns } from './streaks';

export const DEFAULT_CODING_TIME_BONUS_TIERS = [
  { id: 'tier-15m', min_seconds: 0, max_seconds: 900, bonus: 10, label: '0–15 min' },
  { id: 'tier-30m', min_seconds: 901, max_seconds: 1800, bonus: 8, label: '>15–30 min' },
  { id: 'tier-45m', min_seconds: 1801, max_seconds: 2700, bonus: 6, label: '>30–45 min' },
  { id: 'tier-60m', min_seconds: 2701, max_seconds: 3600, bonus: 4, label: '>45–60 min' },
  { id: 'tier-90m', min_seconds: 3601, max_seconds: 5400, bonus: 2, label: '>60–90 min' },
  { id: 'tier-over', min_seconds: 5401, max_seconds: null, bonus: 0, label: '>90 min' },
];

export const DEFAULT_SCORING_CONFIG = {
  submissionWindowStart: '00:00:00',
  submissionWindowEnd: '23:59:59',
  submissionWindowStartHour: 0,
  submissionWindowEndHour: 24,
  timeBonusMode: 'coding_active_time_tiers',
  codingTimeBonusEnabled: true,
  codingTimeBonusTiers: DEFAULT_CODING_TIME_BONUS_TIERS,
  timeBonusIntervals: [],
  timeBonusSchedule: [],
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
    enabled: false,
    requiredCount: 30,
    bonus: 50,
    label: 'All 30 problems solved',
  },
};

export function validateCodingTimeBonusTiers(tiers) {
  if (!Array.isArray(tiers) || tiers.length === 0) {
    return { ok: false, error: 'Configure at least one coding active-time tier.' };
  }

  const parsed = [];
  for (let i = 0; i < tiers.length; i += 1) {
    const t = tiers[i] || {};
    const minSec = Number(t.min_seconds);
    const hasMax = t.max_seconds !== null && t.max_seconds !== '' && t.max_seconds !== undefined;
    const maxSec = hasMax ? Number(t.max_seconds) : null;
    const bonus = Number(t.bonus);

    if (!Number.isInteger(minSec) || minSec < 0) {
      return { ok: false, error: `Tier ${i + 1}: Start seconds/minutes must be >= 0.` };
    }
    if (hasMax && (!Number.isInteger(maxSec) || maxSec < minSec)) {
      return {
        ok: false,
        error: `Tier ${i + 1}: Upper bound must be >= lower bound (${minSec}s).`,
      };
    }
    if (!Number.isInteger(bonus) || bonus < 0) {
      return { ok: false, error: `Tier ${i + 1}: Bonus points must be a non-negative integer.` };
    }
    parsed.push({
      id: t.id || `tier-${i + 1}`,
      min_seconds: minSec,
      max_seconds: maxSec,
      bonus,
      label: String(t.label || '').trim() || `Tier ${i + 1}`,
    });
  }

  parsed.sort((a, b) => a.min_seconds - b.min_seconds);
  if (parsed[0].min_seconds !== 0) {
    return { ok: false, error: 'First active-time tier must start at 0 minutes (0s).' };
  }

  for (let i = 0; i < parsed.length - 1; i += 1) {
    const cur = parsed[i];
    const nxt = parsed[i + 1];
    if (cur.max_seconds === null) {
      return {
        ok: false,
        error: `Open-ended tier "${cur.label}" cannot be followed by another tier.`,
      };
    }
    const expectedNext = cur.max_seconds + 1;
    if (nxt.min_seconds < expectedNext) {
      return {
        ok: false,
        error: `Overlapping tiers detected between "${cur.label}" and "${nxt.label}".`,
      };
    }
    if (nxt.min_seconds > expectedNext) {
      return {
        ok: false,
        error: `Gap detected between "${cur.label}" and "${nxt.label}". Next tier must start immediately after the previous tier.`,
      };
    }
  }

  return { ok: true, tiers: parsed };
}

export function normalizeScoringConfig(raw) {
  const src = raw && typeof raw === 'object' ? raw : {};
  const easyPoints = Number(src.easyPoints ?? src.easy_points ?? DEFAULT_SCORING_CONFIG.easyPoints);
  const mediumPoints = Number(
    src.mediumPoints ?? src.medium_points ?? DEFAULT_SCORING_CONFIG.mediumPoints
  );
  const hardPoints = Number(src.hardPoints ?? src.hard_points ?? DEFAULT_SCORING_CONFIG.hardPoints);
  const loginPoints = Number(
    src.loginPoints ?? src.login_points ?? DEFAULT_SCORING_CONFIG.loginPoints
  );
  const dp = src.difficultyPoints && typeof src.difficultyPoints === 'object' ? src.difficultyPoints : {};
  const milestones = Array.isArray(src.streakMilestones)
    ? src.streakMilestones
    : Array.isArray(src.streak_milestones)
    ? src.streak_milestones
    : DEFAULT_SCORING_CONFIG.streakMilestones;
  const codingTimeBonusEnabled =
    src.codingTimeBonusEnabled ?? src.coding_time_bonus_enabled ?? true;
  const codingTimeBonusTiers = Array.isArray(src.codingTimeBonusTiers)
    ? src.codingTimeBonusTiers
    : Array.isArray(src.coding_time_bonus_tiers)
    ? src.coding_time_bonus_tiers
    : DEFAULT_CODING_TIME_BONUS_TIERS;
  const completionEnabled = Boolean(
    src.completionBonusEnabled ?? src.completion_bonus_enabled ?? src.allProblemsBonus?.enabled ?? false
  );
  const completionBonusVal = Number(
    src.completionBonus ??
      src.completion_bonus ??
      (completionEnabled ? src.allProblemsBonus?.bonus ?? 0 : 0)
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
    codingTimeBonusEnabled: Boolean(codingTimeBonusEnabled),
    codingTimeBonusTiers,
    difficultyPoints: {
      Easy: Number(dp.Easy ?? easyPoints),
      Medium: Number(dp.Medium ?? mediumPoints),
      Hard: Number(dp.Hard ?? hardPoints),
    },
    timeBonusIntervals: [],
    timeBonusSchedule: [],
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
  if (difficulty === 'Medium')
    return Number(cfg.mediumPoints ?? DEFAULT_SCORING_CONFIG.mediumPoints) || 0;
  if (difficulty === 'Hard') return Number(cfg.hardPoints ?? DEFAULT_SCORING_CONFIG.hardPoints) || 0;
  return 0;
}

/**
 * Calculates Coding Active-Time Bonus from accumulated active seconds in the Coding Arena.
 */
export function calculateCodingActiveTimeBonus(
  activeSeconds,
  config = DEFAULT_SCORING_CONFIG
) {
  const cfg = normalizeScoringConfig(config);
  if (!cfg.codingTimeBonusEnabled) return 0;
  const safeSec = Math.max(0, Math.floor(Number(activeSeconds) || 0));
  const tiers = cfg.codingTimeBonusTiers || DEFAULT_CODING_TIME_BONUS_TIERS;
  for (const tier of tiers) {
    const minS = Number(tier.min_seconds ?? 0);
    const maxS = tier.max_seconds === null || tier.max_seconds === undefined ? null : Number(tier.max_seconds);
    if (maxS === null) {
      if (safeSec >= minS) return Math.max(0, Number(tier.bonus) || 0);
    } else if (safeSec >= minS && safeSec <= maxS) {
      return Math.max(0, Number(tier.bonus) || 0);
    }
  }
  return 0;
}

export function getMatchingCodingTimeTier(activeSeconds, config = DEFAULT_SCORING_CONFIG) {
  const cfg = normalizeScoringConfig(config);
  const safeSec = Math.max(0, Math.floor(Number(activeSeconds) || 0));
  const tiers = cfg.codingTimeBonusTiers || DEFAULT_CODING_TIME_BONUS_TIERS;
  for (const tier of tiers) {
    const minS = Number(tier.min_seconds ?? 0);
    const maxS = tier.max_seconds === null || tier.max_seconds === undefined ? null : Number(tier.max_seconds);
    if ((maxS === null && safeSec >= minS) || (maxS !== null && safeSec >= minS && safeSec <= maxS)) {
      return tier;
    }
  }
  return tiers[tiers.length - 1] || null;
}

export function calculateTimeBonus(activeSecondsOrIso, _targetDay, config = DEFAULT_SCORING_CONFIG) {
  if (typeof activeSecondsOrIso === 'number') {
    return calculateCodingActiveTimeBonus(activeSecondsOrIso, config);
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
      dayProblemPts = sub?.awardedDifficultyPoints ?? getDifficultyPoints(problem.difficulty, config);
      dayTimeBonus =
        sub?.awardedTimeBonus ??
        calculateCodingActiveTimeBonus(sub?.activeSolvingSeconds ?? 0, config);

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
