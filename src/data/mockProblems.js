/**
 * Public non-confidential season metadata only.
 * Actual daily challenge entries are fetched strictly through `src/services/challengeService.js`,
 * which enforces future problem confidentiality (never returning days > currentDay).
 */

export const DECEMBER_SEASON_META = {
  seasonLabel: 'December 2026',
  totalChallengeDays: 30,
  totalCalendarDays: 31,
  dailySubmissionWindow: '12:00 AM – 11:59:59 PM IST',
  finaleTitle: 'Event Conclusion & Final Verification',
  finaleSummary:
    'Dec&Dash concludes on December 31, 2026! Final leaderboard audit finishes before winners are announced in the first week of January 2027.',
};
