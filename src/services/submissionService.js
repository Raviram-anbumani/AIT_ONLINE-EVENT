/**
 * Submission & daily login persistence service.
 * Enforces window deadlines and duplicate-prevention rules via `submissionRules.js`.
 */

import {
  INITIAL_ACTIVITIES,
  INITIAL_LOGIN_DAYS_BY_DAY,
  INITIAL_SUBMISSIONS_BY_DAY,
} from '../data/mockSubmissions';
import { DEMO_STUDENT } from '../data/mockStudents';
import { readStorage, STORAGE_KEYS, writeStorage } from '../utils/storage';
import { validateSubmissionPayload } from '../utils/submissionRules';

export { isValidLeetCodeSubmissionUrl } from '../utils/submissionRules';

export function loadUserSubmissions(userId) {
  const store = readStorage(STORAGE_KEYS.SUBMISSIONS, {});
  if (store[userId]) {
    return store[userId];
  }
  const initial = userId === DEMO_STUDENT.id ? INITIAL_SUBMISSIONS_BY_DAY : {};
  store[userId] = initial;
  writeStorage(STORAGE_KEYS.SUBMISSIONS, store);
  return initial;
}

export function saveUserSubmissions(userId, submissionsByDay) {
  const store = readStorage(STORAGE_KEYS.SUBMISSIONS, {});
  store[userId] = submissionsByDay;
  writeStorage(STORAGE_KEYS.SUBMISSIONS, store);
}

export function loadUserLoginDays(userId) {
  const store = readStorage(STORAGE_KEYS.LOGIN_DAYS, {});
  if (store[userId]) {
    return store[userId];
  }
  const initial = userId === DEMO_STUDENT.id ? INITIAL_LOGIN_DAYS_BY_DAY : {};
  store[userId] = initial;
  writeStorage(STORAGE_KEYS.LOGIN_DAYS, store);
  return initial;
}

export function saveUserLoginDays(userId, loginDaysByDay) {
  const store = readStorage(STORAGE_KEYS.LOGIN_DAYS, {});
  store[userId] = loginDaysByDay;
  writeStorage(STORAGE_KEYS.LOGIN_DAYS, store);
}

/**
 * Records daily login credit (+2 pts) at most once per competition day (1..30).
 * Returns { updatedMap, newlyAwarded }.
 */
export function recordDailyLoginOnce(userId, dayNumber, timestampIso) {
  if (!userId || dayNumber < 1 || dayNumber > 30) {
    return { updatedMap: loadUserLoginDays(userId), newlyAwarded: false };
  }
  const current = loadUserLoginDays(userId);
  if (current[dayNumber]) {
    return { updatedMap: current, newlyAwarded: false };
  }
  const updatedMap = { ...current, [dayNumber]: timestampIso };
  saveUserLoginDays(userId, updatedMap);
  return { updatedMap, newlyAwarded: true };
}

export function loadUserActivities(userId) {
  const store = readStorage(STORAGE_KEYS.ACTIVITIES, {});
  if (store[userId]) {
    return store[userId];
  }
  const initial =
    userId === DEMO_STUDENT.id
      ? INITIAL_ACTIVITIES
      : [
          {
            id: `act-welcome-${Date.now()}`,
            type: 'quest',
            title: 'Joined Dec&Dash December 2026',
            detail: 'Account ready. Solve today’s quest before 11:59 PM IST!',
            points: 0,
            timestamp: new Date().toISOString(),
          },
        ];
  store[userId] = initial;
  writeStorage(STORAGE_KEYS.ACTIVITIES, store);
  return initial;
}

export function saveUserActivities(userId, activities) {
  const store = readStorage(STORAGE_KEYS.ACTIVITIES, {});
  store[userId] = activities;
  writeStorage(STORAGE_KEYS.ACTIVITIES, store);
}

export function validateSubmissionInput({
  day,
  now,
  existingSubmission,
  leetcodeUsername,
  submissionUrl,
}) {
  return validateSubmissionPayload({
    day,
    now,
    existingSubmission,
    leetcodeUsername,
    submissionUrl,
  });
}
