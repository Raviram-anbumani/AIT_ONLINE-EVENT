/**
 * Centralized submission window & URL validation rules.
 * Enforces:
 * - Only today's active challenge is submittable.
 * - Full-day IST submission window: 12:00 AM to 11:59:59 PM IST (Asia/Kolkata).
 * - Previous missed/expired problems and closed windows reject submissions.
 * - Duplicate submissions for Pending or Accepted days are blocked.
 */

import { getCompetitionDayFromIST, getSubmissionWindowState } from './dates';

export function isValidLeetCodeSubmissionUrl(url) {
  if (!url || typeof url !== 'string') return false;
  const trimmed = url.trim();
  try {
    const parsed = new URL(trimmed);
    const validHost =
      parsed.hostname === 'leetcode.com' || parsed.hostname === 'www.leetcode.com';
    const validPath =
      /^\/problems\/[a-z0-9-]+\/submissions\/\d+\/?$/i.test(parsed.pathname) ||
      /^\/submissions\/detail\/\d+\/?$/i.test(parsed.pathname);
    return parsed.protocol === 'https:' && validHost && validPath;
  } catch {
    return false;
  }
}

export function evaluateSubmissionEligibility({
  day,
  now,
  existingSubmission,
}) {
  const currentCompDay = getCompetitionDayFromIST(now);
  const windowState = getSubmissionWindowState(now);

  if (windowState === 'pre_season' || day > currentCompDay) {
    return {
      allowed: false,
      reasonCode: 'locked',
      message: 'This challenge has not unlocked yet. Come back at 12:00 AM IST.',
    };
  }

  if (windowState === 'finale' || day === 31) {
    return {
      allowed: false,
      reasonCode: 'finale',
      message: 'The 30-day challenge period has concluded.',
    };
  }

  if (day < currentCompDay) {
    return {
      allowed: false,
      reasonCode: 'expired',
      message: "This challenge's submission window has ended. You can still practice it on LeetCode.",
    };
  }

  if (existingSubmission?.status === 'accepted') {
    return {
      allowed: false,
      reasonCode: 'accepted',
      message: 'Duplicate submission blocked: your solution has already been accepted.',
    };
  }

  if (existingSubmission?.status === 'pending') {
    return {
      allowed: false,
      reasonCode: 'pending',
      message: 'Your submission is already pending coding club verification.',
    };
  }

  if (windowState !== 'open') {
    return {
      allowed: false,
      reasonCode: 'window_closed',
      message: 'Submission window closed for today. Late submissions cannot earn points.',
    };
  }

  return {
    allowed: true,
    reasonCode: 'open',
    message: 'Submission window is open until 11:59 PM IST.',
  };
}

export function validateSubmissionPayload({
  day,
  now,
  existingSubmission,
  leetcodeUsername,
  submissionUrl,
}) {
  const eligibility = evaluateSubmissionEligibility({
    day,
    now,
    existingSubmission,
  });

  if (!eligibility.allowed) {
    return { ok: false, error: eligibility.message, reasonCode: eligibility.reasonCode };
  }

  const trimmedUser = (leetcodeUsername || '').trim();
  if (trimmedUser.length < 2 || /\s/.test(trimmedUser)) {
    return {
      ok: false,
      error: 'Please enter a valid LeetCode username (minimum 2 characters, no spaces).',
    };
  }

  if (!isValidLeetCodeSubmissionUrl(submissionUrl)) {
    return {
      ok: false,
      error:
        'Enter a valid LeetCode submission URL, e.g. https://leetcode.com/problems/rotting-oranges/submissions/1476543210/',
    };
  }

  return { ok: true };
}
