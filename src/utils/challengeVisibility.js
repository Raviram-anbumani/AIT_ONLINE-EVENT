/**
 * Future problem confidentiality & sanitization helpers.
 * Student-facing layers must ONLY receive challenges for days <= currentCompetitionDay.
 */

export function sanitizeChallengeForStudent(rawChallenge) {
  if (!rawChallenge) return null;
  return {
    id: rawChallenge.id,
    day: rawChallenge.day,
    date: rawChallenge.date,
    title: rawChallenge.title,
    leetcodeNumber: rawChallenge.leetcodeNumber,
    slug: rawChallenge.slug,
    leetcodeUrl: rawChallenge.leetcodeUrl,
    difficulty: rawChallenge.difficulty,
    points: rawChallenge.points,
    topic: rawChallenge.topic,
    estimatedTime: rawChallenge.estimatedTime,
    summary: rawChallenge.summary,
    hint: rawChallenge.hint,
    deadlineLabel: rawChallenge.deadlineLabel,
  };
}

/**
 * Filters raw backend schedule down to ONLY previous + current competition days.
 * Any challenge with day > currentCompetitionDay is completely excluded.
 */
export function filterVisibleChallenges(rawScheduleList, currentCompetitionDay) {
  if (!Array.isArray(rawScheduleList) || currentCompetitionDay < 1) {
    return [];
  }
  return rawScheduleList
    .filter(
      (item) =>
        item.day <= currentCompetitionDay &&
        item.day <= 30 &&
        item.scheduleStatus !== 'draft'
    )
    .map(sanitizeChallengeForStudent);
}

/**
 * Returns an intentionally minimal locked placeholder containing ZERO secret problem details.
 */
export function buildLockedCalendarSlot(dayNumber, dateString, isFinale = false) {
  return {
    day: dayNumber,
    date: dateString,
    isLocked: true,
    isFinale,
    status: isFinale ? 'finale' : 'locked',
    // Explicitly omit title, difficulty, slug, url, summary, points
  };
}
