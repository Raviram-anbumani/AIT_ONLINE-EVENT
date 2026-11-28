import { SUBMISSION_STATUS } from '../utils/calendarStatus';

/**
 * Initial submission history for Raviram Anbumani as of Day 12 (Dec 12, 2026).
 * Every accepted submission timestamp falls inside the full-day IST window (12:00 AM – 11:59:59 PM IST).
 *
 * Day 3 = Missed (logged in on Day 3 for +2 login pts, did not submit before 11:59 PM IST)
 * Days 1, 2, 4..11 = Accepted (10 solved, current streak 8 days)
 * Day 12 = Open today (8:30 AM IST default clock)
 */
export const INITIAL_SUBMISSIONS_BY_DAY = {
  1: {
    day: 1,
    status: SUBMISSION_STATUS.ACCEPTED,
    leetcodeUsername: 'raviram',
    submissionUrl: 'https://leetcode.com/problems/group-anagrams/submissions/1467201104/',
    submittedAt: '2026-12-01T08:14:00+05:30', // +16 time bonus (8 AM)
    reviewedAt: '2026-12-01T13:10:00+05:30',
    reviewerNote: 'Clean O(NK) frequency-key solution verified.',
  },
  2: {
    day: 2,
    status: SUBMISSION_STATUS.ACCEPTED,
    leetcodeUsername: 'raviram',
    submissionUrl: 'https://leetcode.com/problems/product-of-array-except-self/submissions/1468049218/',
    submittedAt: '2026-12-02T09:05:00+05:30', // +15 time bonus (9 AM)
    reviewedAt: '2026-12-02T14:15:00+05:30',
    reviewerNote: 'O(1) extra space prefix-suffix pass confirmed.',
  },
  4: {
    day: 4,
    status: SUBMISSION_STATUS.ACCEPTED,
    leetcodeUsername: 'raviram',
    submissionUrl: 'https://leetcode.com/problems/container-with-most-water/submissions/1469711042/',
    submittedAt: '2026-12-04T07:32:00+05:30', // +17 time bonus (7 AM)
    reviewedAt: '2026-12-04T12:45:00+05:30',
    reviewerNote: 'Verified accepted LeetCode submission.',
  },
  5: {
    day: 5,
    status: SUBMISSION_STATUS.ACCEPTED,
    leetcodeUsername: 'raviram',
    submissionUrl: 'https://leetcode.com/problems/trapping-rain-water/submissions/1470528810/',
    submittedAt: '2026-12-05T10:18:00+05:30', // +14 time bonus (10 AM)
    reviewedAt: '2026-12-05T13:50:00+05:30',
    reviewerNote: 'Hard mode cleared! Two-pointer pass verified.',
  },
  6: {
    day: 6,
    status: SUBMISSION_STATUS.ACCEPTED,
    leetcodeUsername: 'raviram',
    submissionUrl: 'https://leetcode.com/problems/minimum-window-substring/submissions/1471394025/',
    submittedAt: '2026-12-06T08:40:00+05:30', // +16 time bonus (8 AM)
    reviewedAt: '2026-12-06T12:30:00+05:30',
    reviewerNote: '3-day streak reached! Sliding window accepted.',
  },
  7: {
    day: 7,
    status: SUBMISSION_STATUS.ACCEPTED,
    leetcodeUsername: 'raviram',
    submissionUrl: 'https://leetcode.com/problems/median-of-two-sorted-arrays/submissions/1472219331/',
    submittedAt: '2026-12-07T09:02:00+05:30', // +15 time bonus (9 AM)
    reviewedAt: '2026-12-07T14:20:00+05:30',
    reviewerNote: 'Logarithmic binary partition verified.',
  },
  8: {
    day: 8,
    status: SUBMISSION_STATUS.ACCEPTED,
    leetcodeUsername: 'raviram',
    submissionUrl: 'https://leetcode.com/problems/merge-k-sorted-lists/submissions/1473098874/',
    submittedAt: '2026-12-08T06:55:00+05:30', // +18 time bonus (6 AM)
    reviewedAt: '2026-12-08T12:40:00+05:30',
    reviewerNote: 'Min-heap merge solution verified.',
  },
  9: {
    day: 9,
    status: SUBMISSION_STATUS.ACCEPTED,
    leetcodeUsername: 'raviram',
    submissionUrl: 'https://leetcode.com/problems/best-time-to-buy-and-sell-stock/submissions/1473920144/',
    submittedAt: '2026-12-09T07:45:00+05:30', // +17 time bonus (7 AM)
    reviewedAt: '2026-12-09T13:15:00+05:30',
    reviewerNote: 'Single-pass greedy solution accepted.',
  },
  10: {
    day: 10,
    status: SUBMISSION_STATUS.ACCEPTED,
    leetcodeUsername: 'raviram',
    submissionUrl: 'https://leetcode.com/problems/binary-tree-level-order-traversal/submissions/1474802190/',
    submittedAt: '2026-12-10T08:22:00+05:30', // +16 time bonus (8 AM)
    reviewedAt: '2026-12-10T12:35:00+05:30',
    reviewerNote: '7-day streak milestone achieved! BFS traversal accepted.',
  },
  11: {
    day: 11,
    status: SUBMISSION_STATUS.ACCEPTED,
    leetcodeUsername: 'raviram',
    submissionUrl: 'https://leetcode.com/problems/course-schedule-ii/submissions/1475610429/',
    submittedAt: '2026-12-11T09:10:00+05:30', // +15 time bonus (9 AM)
    reviewedAt: '2026-12-11T13:48:00+05:30',
    reviewerNote: 'Topological ordering solution verified.',
  },
};

/**
 * Daily login ledger (once per competition day = +2 login points).
 * Day 3 demonstrates that logging in on a missed day still retains +2 login points.
 */
export const INITIAL_LOGIN_DAYS_BY_DAY = {
  1: '2026-12-01T08:02:00+05:30',
  2: '2026-12-02T08:40:00+05:30',
  3: '2026-12-03T16:15:00+05:30', // Logged in on Day 3 without submitting -> +2 login, 0 solving
  4: '2026-12-04T07:10:00+05:30',
  5: '2026-12-05T09:50:00+05:30',
  6: '2026-12-06T08:15:00+05:30',
  7: '2026-12-07T08:45:00+05:30',
  8: '2026-12-08T06:30:00+05:30',
  9: '2026-12-09T07:20:00+05:30',
  10: '2026-12-10T08:05:00+05:30',
  11: '2026-12-11T08:50:00+05:30',
};

export const INITIAL_ACTIVITIES = [
  {
    id: 'act-1',
    type: 'accepted',
    title: 'Day 11 challenge accepted (+20 problem, +15 time bonus)',
    detail: 'Course Schedule II verified • Submitted 9:10 AM IST',
    points: 35,
    timestamp: '2026-12-11T13:48:00+05:30',
  },
  {
    id: 'act-2',
    type: 'login',
    title: 'Daily login reward collected (+2 points)',
    detail: 'Day 11 daily participation credit recorded',
    points: 2,
    timestamp: '2026-12-11T08:50:00+05:30',
  },
  {
    id: 'act-3',
    type: 'streak',
    title: '7-day streak bonus unlocked (+15 points)',
    detail: 'Consistency Pro milestone reached on Day 10',
    points: 15,
    timestamp: '2026-12-10T12:35:00+05:30',
  },
  {
    id: 'act-4',
    type: 'accepted',
    title: 'Day 10 challenge accepted (+20 problem, +16 time bonus)',
    detail: 'Binary Tree Level Order Traversal • Submitted 8:22 AM IST',
    points: 36,
    timestamp: '2026-12-10T12:35:00+05:30',
  },
  {
    id: 'act-5',
    type: 'accepted',
    title: 'Day 9 challenge accepted (+10 problem, +17 time bonus)',
    detail: 'Best Time to Buy and Sell Stock • Submitted 7:45 AM IST',
    points: 27,
    timestamp: '2026-12-09T13:15:00+05:30',
  },
];
