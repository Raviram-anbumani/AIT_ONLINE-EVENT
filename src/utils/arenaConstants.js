export const MAX_ARENA_EXITS = 5;
export const RULES_VERSION = '2026.1';

export const ARENA_CONSENT_STATEMENT =
  'I have read and understood the instructions and agree to follow the assessment rules.';

export const SUPPORTED_LANGUAGES = [
  {
    id: 'c',
    label: 'C',
    monacoLanguage: 'c',
    fileExt: 'c',
    defaultTemplate: `#include <stdio.h>\n\nint main(void) {\n    // Write your C solution here\n    return 0;\n}\n`,
  },
  {
    id: 'cpp',
    label: 'C++',
    monacoLanguage: 'cpp',
    fileExt: 'cpp',
    defaultTemplate: `#include <bits/stdc++.h>\nusing namespace std;\n\nclass Solution {\npublic:\n    // Implement your C++ solution here\n};\n`,
  },
  {
    id: 'java',
    label: 'Java',
    monacoLanguage: 'java',
    fileExt: 'java',
    defaultTemplate: `class Solution {\n    // Implement your Java solution here\n}\n`,
  },
  {
    id: 'python3',
    label: 'Python 3',
    monacoLanguage: 'python',
    fileExt: 'py',
    defaultTemplate: `class Solution:\n    def solve(self):\n        # Implement your Python 3 solution here\n        pass\n`,
  },
  {
    id: 'javascript',
    label: 'JavaScript',
    monacoLanguage: 'javascript',
    fileExt: 'js',
    defaultTemplate: `/**\n * Implement your JavaScript solution here\n */\nvar solve = function () {\n    \n};\n`,
  },
];

export const LANGUAGE_BY_ID = Object.fromEntries(
  SUPPORTED_LANGUAGES.map((lang) => [lang.id, lang])
);

export function getLanguageMeta(languageId) {
  return LANGUAGE_BY_ID[String(languageId || '').toLowerCase()] || SUPPORTED_LANGUAGES[3];
}

export const LATEST_SUBMISSION_RULE_TITLE = 'Latest Submission Is Considered for Review';
export const LATEST_SUBMISSION_RULE_BODY =
  'Students may submit updated versions of their solution for the same daily challenge, subject to the existing competition rules and submission window. Only the most recently submitted version will be considered for admin verification. Earlier versions are retained for record-keeping but will not appear as separate active review items. Before every submission, carefully review your code and confirm that you want to replace your previous submission for review.';

export const CODING_ASSESSMENT_RULES = [
  'Students must solve the assigned daily problem inside the Decade Dash coding arena.',
  'Students must read and accept the assessment instructions before starting.',
  'Students must remain in fullscreen during the coding assessment.',
  'Students must solve problems independently.',
  'Unauthorized external assistance and copying or pasting solutions are prohibited.',
  'Students must submit their source code through the Submit for Verification option.',
  'Latest Submission Is Considered for Review: Submitting an updated version replaces any prior pending submission in the active review queue; earlier snapshots are preserved for record-keeping.',
  'Before every submission, carefully review your code and language and confirm replacement of any prior submission for review.',
  'Submitted solutions are manually evaluated by event administrators.',
  'Submitting code, replacing a pending submission, or receiving a rejection never consumes an exit attempt.',
  'An attempt is consumed only when the student confirms exiting the coding arena without an Accepted result (maximum 5 unsuccessful exits per daily challenge).',
  'An Accepted admin verification completes and locks the challenge.',
  'The daily challenge must be completed within its applicable competition-day window.',
];

export const CODING_TIME_BONUS_RULES = [
  'Bonus points are calculated using accumulated active coding time, not the clock time at which code is submitted.',
  'Active coding time is accumulated across permitted coding sessions.',
  'Time spent outside the coding arena and time spent waiting for admin verification are excluded.',
  'The applicable bonus is awarded only after the admin accepts the submitted solution.',
  'Faster active solving time receives a higher configured bonus.',
  'The coding-time bonus tiers and points are controlled by the competition scoring configuration.',
  'The old hour-based submission bonus has been discontinued.',
];

export const ADMIN_VERIFICATION_RULES = [
  'Admins review only the student’s latest submission per challenge in the main Verification Queue (earlier replaced versions are marked Superseded and viewable on demand via Submission History).',
  'Admins copy the complete submitted code from the Submission Review drawer.',
  'Admins open the configured LeetCode problem URL (visible strictly in the Admin interface).',
  'Admins execute and inspect the solution against LeetCode.',
  'Admins record Accepted or Rejected in Decade Dash along with an optional review comment.',
  'Acceptance triggers the scoring engine automatically (difficulty points + coding active-time bonus + streak milestones) once per challenge.',
  'The Admin dashboard displays student active coding time, attempts used/remaining, submission history, and scoring breakdowns.',
  'Duplicate point awards are prevented across refreshes and concurrent admin reviews.',
  'All admin verification actions are permanently recorded in Audit Logs.',
];

export const ARENA_STATUS_META = {
  NOT_STARTED: {
    label: 'Not Started',
    shortLabel: 'Not Started',
    classes: 'bg-[#F0F1FA] text-[#525573] border-[#E9E9F2]',
  },
  INSTRUCTIONS_PENDING: {
    label: 'Instructions Pending',
    shortLabel: 'Instructions Pending',
    classes: 'bg-[#EEE9FF] text-[#5741C8] border-[#D6CBFF]',
  },
  IN_PROGRESS: {
    label: 'In Progress',
    shortLabel: 'In Progress',
    classes: 'bg-[#E5F2FF] text-[#1D5FA8] border-[#BBD9FA]',
  },
  PENDING_ADMIN_VERIFICATION: {
    label: 'Pending Admin Verification',
    shortLabel: 'Pending Review',
    classes: 'bg-[#FFF5D9] text-[#A26E00] border-[#FDE29B]',
  },
  REJECTED_RETRY_AVAILABLE: {
    label: 'Rejected – Retry Available',
    shortLabel: 'Retry Available',
    classes: 'bg-[#FFEBE9] text-[#C8433E] border-[#FFC7C4]',
  },
  COMPLETED_ACCEPTED: {
    label: 'Completed – Accepted',
    shortLabel: 'Completed',
    classes: 'bg-[#E5F8F0] text-[#1E8E68] border-[#B9EBD7]',
  },
  ATTEMPTS_EXHAUSTED: {
    label: 'Attempts Exhausted',
    shortLabel: 'Attempts Exhausted',
    classes: 'bg-[#FFEBE9] text-[#C8433E] border-[#FFC7C4]',
  },
  WINDOW_CLOSED: {
    label: 'Assessment Window Closed',
    shortLabel: 'Window Closed',
    classes: 'bg-[#FFEBE9] text-[#C8433E] border-[#FFC7C4]',
  },
};

export function formatDurationClock(totalSeconds) {
  const safe = Math.max(0, Math.floor(Number(totalSeconds) || 0));
  const hrs = Math.floor(safe / 3600);
  const mins = Math.floor((safe % 3600) / 60);
  const secs = safe % 60;
  const mm = String(mins).padStart(2, '0');
  const ss = String(secs).padStart(2, '0');
  if (hrs > 0) {
    return `${String(hrs).padStart(2, '0')}:${mm}:${ss}`;
  }
  return `${mm}:${ss}`;
}

export function formatProctoringEventLabel(eventType) {
  const map = {
    RULES_ACCEPTED: 'Rules accepted',
    ARENA_ENTERED: 'Entered proctored coding arena',
    FULLSCREEN_GRANTED: 'Fullscreen mode granted',
    FULLSCREEN_ENTERED: 'Fullscreen entered',
    FULLSCREEN_EXIT: 'Fullscreen mode exited',
    FULLSCREEN_EXITED: 'Fullscreen mode exited',
    FULLSCREEN_RESTORED: 'Fullscreen restored',
    TAB_HIDDEN: 'Browser tab hidden / switched',
    TAB_VISIBLE: 'Browser tab returned',
    WINDOW_BLUR: 'Window lost focus',
    WINDOW_FOCUS: 'Window regained focus',
    NAVIGATION_ATTEMPT: 'Navigation / restricted shortcut blocked',
    TIMER_PAUSED: 'Active coding timer paused',
    TIMER_RESUMED: 'Active coding timer resumed',
    DRAFT_SAVED: 'Code draft saved',
    SUBMISSION_CREATED: 'Code submitted for verification',
    CODE_SUBMITTED: 'Code submitted for review',
    EXIT_CANCELLED: 'Exit cancelled — continued coding',
    EXIT_CONFIRMED: 'Arena exited (1 attempt consumed)',
    SESSION_EXITED_UNSUCCESSFUL: 'Arena exited (1 attempt consumed)',
    SESSION_DISCONNECTED: 'Session disconnected / page closed',
    ATTEMPTS_EXHAUSTED: 'Maximum exit attempts exhausted',
    COMPLETED_ACCEPTED: 'Challenge accepted & locked',
    ADMIN_ACCEPTED: 'Admin accepted solution',
    ADMIN_REJECTED: 'Admin rejected solution',
  };
  return map[eventType] || String(eventType || 'Event').replace(/_/g, ' ');
}
