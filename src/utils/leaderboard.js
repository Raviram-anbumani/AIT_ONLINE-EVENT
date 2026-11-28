/**
 * Deterministic leaderboard sorting & ranking rules.
 *
 * Tie-breaking priority:
 * 1. Higher total points
 * 2. Higher total number of accepted problems
 * 3. Higher cumulative solving-time bonus
 * 4. Higher longest solving streak
 * 5. Earlier accepted submission time
 */

export function compareLeaderboardEntries(a, b) {
  if (b.points !== a.points) return b.points - a.points;
  if (b.solvedCount !== a.solvedCount) return b.solvedCount - a.solvedCount;
  if ((b.timeBonusPoints ?? 0) !== (a.timeBonusPoints ?? 0)) {
    return (b.timeBonusPoints ?? 0) - (a.timeBonusPoints ?? 0);
  }
  if ((b.longestStreak ?? 0) !== (a.longestStreak ?? 0)) {
    return (b.longestStreak ?? 0) - (a.longestStreak ?? 0);
  }
  const aTime = a.earliestAcceptedTimeMs ?? Number.MAX_SAFE_INTEGER;
  const bTime = b.earliestAcceptedTimeMs ?? Number.MAX_SAFE_INTEGER;
  if (aTime !== bTime) return aTime - bTime;
  return a.name.localeCompare(b.name);
}

export function rankLeaderboard(students) {
  const sorted = [...students].sort(compareLeaderboardEntries);
  return sorted.map((student, idx) => ({
    ...student,
    rank: idx + 1,
  }));
}
