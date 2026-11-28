/**
 * SIMULATED PRIVATE BACKEND CHALLENGE SCHEDULE (FastAPI + MySQL Phase 2 placeholder).
 *
 * CRITICAL CONFIDENTIALITY RULE:
 * Never import this module directly in React components, pages, or student contexts.
 * Only `src/services/challengeService.js` accesses this simulated server table and strictly
 * filters out every day > currentCompetitionDay before returning data to the student frontend.
 */

import { getDecDateString } from '../utils/dates';
import { getDifficultyPoints } from '../utils/scoring';
import { readStorage, removeStorage, STORAGE_KEYS, writeStorage } from '../utils/storage';

const INITIAL_CLUB_SCHEDULE = [
  {
    day: 1,
    title: 'Group Anagrams',
    leetcodeNumber: 49,
    slug: 'group-anagrams',
    difficulty: 'Medium',
    topic: 'Arrays & Hashing',
    estimatedTime: '20 min',
    summary:
      'Given an array of strings, group words that are anagrams of each other together using canonical character signatures or frequency keys.',
    hint: 'Use a 26-letter frequency tuple or sorted string as a hash map key.',
  },
  {
    day: 2,
    title: 'Product of Array Except Self',
    leetcodeNumber: 238,
    slug: 'product-of-array-except-self',
    difficulty: 'Medium',
    topic: 'Prefix & Suffix',
    estimatedTime: '20 min',
    summary:
      'Compute an array where each element equals the product of all other elements without using division and in O(n) time.',
    hint: 'Maintain running prefix products left-to-right, then multiply by suffix products right-to-left.',
  },
  {
    day: 3,
    title: 'Valid Parentheses',
    leetcodeNumber: 20,
    slug: 'valid-parentheses',
    difficulty: 'Easy',
    topic: 'Stack',
    estimatedTime: '15 min',
    summary:
      'Determine whether an input bracket string containing (), {}, and [] is properly balanced and nested in the correct order.',
    hint: 'Push opening brackets onto a stack and verify every closing bracket matches the stack top.',
  },
  {
    day: 4,
    title: 'Container With Most Water',
    leetcodeNumber: 11,
    slug: 'container-with-most-water',
    difficulty: 'Medium',
    topic: 'Two Pointers',
    estimatedTime: '20 min',
    summary:
      'Find two vertical lines that together with the x-axis form a container holding the maximum possible amount of water.',
    hint: 'Start two pointers at both ends and move the pointer pointing to the shorter line inward.',
  },
  {
    day: 5,
    title: 'Trapping Rain Water',
    leetcodeNumber: 42,
    slug: 'trapping-rain-water',
    difficulty: 'Hard',
    topic: 'Two Pointers',
    estimatedTime: '35 min',
    summary:
      'Calculate how many units of rainwater can be trapped between elevation bars of varying heights after rainfall.',
    hint: 'Water above index i depends on min(maxLeft, maxRight) - height[i]; optimize with two pointers.',
  },
  {
    day: 6,
    title: 'Minimum Window Substring',
    leetcodeNumber: 76,
    slug: 'minimum-window-substring',
    difficulty: 'Hard',
    topic: 'Sliding Window',
    estimatedTime: '35 min',
    summary:
      'Return the shortest substring of string s that contains every character of string t including duplicates.',
    hint: 'Expand right to satisfy character counts, then greedily shrink left while all target characters remain covered.',
  },
  {
    day: 7,
    title: 'Median of Two Sorted Arrays',
    leetcodeNumber: 4,
    slug: 'median-of-two-sorted-arrays',
    difficulty: 'Hard',
    topic: 'Binary Search',
    estimatedTime: '40 min',
    summary:
      'Find the median of two sorted arrays in O(log(min(m, n))) runtime complexity without merging the full arrays.',
    hint: 'Binary search the partition index on the smaller array so left-half elements are all <= right-half elements.',
  },
  {
    day: 8,
    title: 'Merge k Sorted Lists',
    leetcodeNumber: 23,
    slug: 'merge-k-sorted-lists',
    difficulty: 'Hard',
    topic: 'Heap & Linked List',
    estimatedTime: '30 min',
    summary:
      'Merge k ascending sorted linked lists into a single sorted linked list efficiently.',
    hint: 'Use a min-heap of size k or pairwise divide-and-conquer merging.',
  },
  {
    day: 9,
    title: 'Best Time to Buy and Sell Stock',
    leetcodeNumber: 121,
    slug: 'best-time-to-buy-and-sell-stock',
    difficulty: 'Easy',
    topic: 'Greedy',
    estimatedTime: '15 min',
    summary:
      'Maximize profit from a single buy-then-sell stock transaction given daily closing prices.',
    hint: 'Track the minimum price seen so far while scanning forward for maximum profit.',
  },
  {
    day: 10,
    title: 'Binary Tree Level Order Traversal',
    leetcodeNumber: 102,
    slug: 'binary-tree-level-order-traversal',
    difficulty: 'Medium',
    topic: 'Trees & BFS',
    estimatedTime: '20 min',
    summary:
      'Return node values of a binary tree grouped level by level from top to bottom and left to right.',
    hint: 'Process nodes in a queue, capturing queue length at the start of each level.',
  },
  {
    day: 11,
    title: 'Course Schedule II',
    leetcodeNumber: 210,
    slug: 'course-schedule-ii',
    difficulty: 'Medium',
    topic: 'Topological Sort',
    estimatedTime: '25 min',
    summary:
      'Find a valid course ordering to finish all courses given prerequisite pairs, or return empty if a cycle exists.',
    hint: 'Run Kahn’s BFS algorithm using in-degree counts to detect cycles and build the order.',
  },
  {
    day: 12,
    title: 'Rotting Oranges',
    leetcodeNumber: 994,
    slug: 'rotting-oranges',
    difficulty: 'Medium',
    topic: 'Multi-Source BFS',
    estimatedTime: '25 min',
    summary:
      'Determine the minimum number of minutes until no fresh orange remains in a grid where rot spreads orthogonally every minute.',
    hint: 'Enqueue all initially rotten oranges at minute 0 and run level-by-level multi-source BFS.',
  },
  {
    day: 13,
    title: 'Koko Eating Bananas',
    leetcodeNumber: 875,
    slug: 'koko-eating-bananas',
    difficulty: 'Medium',
    topic: 'Binary Search on Answer',
    estimatedTime: '25 min',
    summary:
      'Find the minimum integer eating speed k so all banana piles can be finished within h hours.',
    hint: 'Binary search speed k between 1 and max(piles) and verify total hours per candidate speed.',
  },
  {
    day: 14,
    title: 'Two Sum',
    leetcodeNumber: 1,
    slug: 'two-sum',
    difficulty: 'Easy',
    topic: 'Hash Map',
    estimatedTime: '10 min',
    summary:
      'Return indices of two numbers in an array that add up to a given target value.',
    hint: 'Store previously visited values and their indices in a hash map to check complements in O(1).',
  },
  {
    day: 15,
    title: 'LRU Cache',
    leetcodeNumber: 146,
    slug: 'lru-cache',
    difficulty: 'Medium',
    topic: 'Design & Linked List',
    estimatedTime: '30 min',
    summary:
      'Design a data structure supporting O(1) get and put operations with Least Recently Used eviction.',
    hint: 'Combine a hash map for key lookup with a doubly linked list to move and evict nodes in O(1).',
  },
  {
    day: 16,
    title: 'Number of Islands',
    leetcodeNumber: 200,
    slug: 'number-of-islands',
    difficulty: 'Medium',
    topic: 'Graph DFS / BFS',
    estimatedTime: '20 min',
    summary:
      'Count connected land components in a 2D binary grid surrounded by water.',
    hint: 'Trigger DFS or BFS from each unvisited land cell and mark connected land cells visited.',
  },
  {
    day: 17,
    title: 'Daily Temperatures',
    leetcodeNumber: 739,
    slug: 'daily-temperatures',
    difficulty: 'Medium',
    topic: 'Monotonic Stack',
    estimatedTime: '20 min',
    summary:
      'For each day, compute how many days you must wait until a warmer temperature occurs.',
    hint: 'Keep a decreasing stack of day indices; pop indices whenever the current day is warmer.',
  },
  {
    day: 18,
    title: 'Word Search II',
    leetcodeNumber: 212,
    slug: 'word-search-ii',
    difficulty: 'Hard',
    topic: 'Trie & Backtracking',
    estimatedTime: '40 min',
    summary:
      'Return all words from a dictionary that can be formed by sequentially adjacent cells on a character board.',
    hint: 'Build a Trie of dictionary words first and prune Trie branches once words are matched.',
  },
  {
    day: 19,
    title: 'Climbing Stairs',
    leetcodeNumber: 70,
    slug: 'climbing-stairs',
    difficulty: 'Easy',
    topic: 'Dynamic Programming',
    estimatedTime: '15 min',
    summary:
      'Count distinct ways to climb to the top of an n-step staircase taking 1 or 2 steps at a time.',
    hint: 'Each step equals the sum of ways to reach the two preceding steps (Fibonacci recurrence).',
  },
  {
    day: 20,
    title: 'Coin Change',
    leetcodeNumber: 322,
    slug: 'coin-change',
    difficulty: 'Medium',
    topic: 'Dynamic Programming',
    estimatedTime: '25 min',
    summary:
      'Compute the fewest number of coins needed to make up a target amount, or -1 if impossible.',
    hint: 'Use bottom-up 1D DP where dp[x] = min(dp[x], dp[x - coin] + 1).',
  },
  {
    day: 21,
    title: 'Longest Increasing Subsequence',
    leetcodeNumber: 300,
    slug: 'longest-increasing-subsequence',
    difficulty: 'Medium',
    topic: 'DP / Binary Search',
    estimatedTime: '25 min',
    summary:
      'Find the length of the longest strictly increasing subsequence inside an integer array.',
    hint: 'Maintain a tails array with binary search (patience sorting) for O(n log n) time.',
  },
  {
    day: 22,
    title: 'Validate Binary Search Tree',
    leetcodeNumber: 98,
    slug: 'validate-binary-search-tree',
    difficulty: 'Medium',
    topic: 'Trees & DFS',
    estimatedTime: '20 min',
    summary:
      'Verify whether a binary tree satisfies the strict left-less-than and right-greater-than BST invariant everywhere.',
    hint: 'Pass valid (minBound, maxBound) intervals recursively down each subtree.',
  },
  {
    day: 23,
    title: 'Top K Frequent Elements',
    leetcodeNumber: 347,
    slug: 'top-k-frequent-elements',
    difficulty: 'Medium',
    topic: 'Bucket Sort / Heap',
    estimatedTime: '20 min',
    summary:
      'Return the k most frequent integers in an array in better than O(n log n) time complexity.',
    hint: 'Count frequencies and place numbers into frequency-indexed buckets from 1 to n.',
  },
  {
    day: 24,
    title: 'Maximum Subarray',
    leetcodeNumber: 53,
    slug: 'maximum-subarray',
    difficulty: 'Medium',
    topic: 'Kadane’s Algorithm',
    estimatedTime: '15 min',
    summary:
      'Find the contiguous subarray with the largest possible sum and return that maximum sum.',
    hint: 'At each element, either extend the running subarray or start fresh at the current element.',
  },
  {
    day: 25,
    title: 'Serialize and Deserialize Binary Tree',
    leetcodeNumber: 297,
    slug: 'serialize-and-deserialize-binary-tree',
    difficulty: 'Hard',
    topic: 'Trees & Design',
    estimatedTime: '35 min',
    summary:
      'Design an algorithm to encode a binary tree into a string and reconstruct the exact tree structure back.',
    hint: 'Preorder traversal with explicit null markers (#) uniquely encodes any binary tree.',
  },
  {
    day: 26,
    title: 'Invert Binary Tree',
    leetcodeNumber: 226,
    slug: 'invert-binary-tree',
    difficulty: 'Easy',
    topic: 'Trees',
    estimatedTime: '10 min',
    summary:
      'Mirror a binary tree around its root by recursively swapping every node’s left and right children.',
    hint: 'Swap node.left and node.right, then recurse on both subtrees.',
  },
  {
    day: 27,
    title: 'Subarray Sum Equals K',
    leetcodeNumber: 560,
    slug: 'subarray-sum-equals-k',
    difficulty: 'Medium',
    topic: 'Prefix Sum',
    estimatedTime: '20 min',
    summary:
      'Count the total number of contiguous subarrays whose element sum equals an integer target k.',
    hint: 'Store prefix sum frequencies in a hash map and check occurrences of (currentSum - k).',
  },
  {
    day: 28,
    title: 'Edit Distance',
    leetcodeNumber: 72,
    slug: 'edit-distance',
    difficulty: 'Medium',
    topic: '2D Dynamic Programming',
    estimatedTime: '30 min',
    summary:
      'Compute the minimum number of insert, delete, or replace operations to convert word1 into word2.',
    hint: 'Define dp[i][j] as the edit distance between prefixes word1[:i] and word2[:j].',
  },
  {
    day: 29,
    title: 'House Robber',
    leetcodeNumber: 198,
    slug: 'house-robber',
    difficulty: 'Medium',
    topic: 'Dynamic Programming',
    estimatedTime: '20 min',
    summary:
      'Find the maximum amount you can collect from houses along a street without choosing two adjacent houses.',
    hint: 'Track rob1 and rob2 variables in O(1) space: max(rob1 + num, rob2).',
  },
  {
    day: 30,
    title: 'Burst Balloons',
    leetcodeNumber: 312,
    slug: 'burst-balloons',
    difficulty: 'Hard',
    topic: 'Interval DP',
    estimatedTime: '40 min',
    summary:
      'Maximize coins collected by bursting balloons wisely where each burst multiplies left, current, and right neighbor values.',
    hint: 'Think backwards: choose the LAST balloon k to burst inside open interval (left, right).',
  },
];

function extractSlugFromUrl(url, fallbackSlug) {
  try {
    const parsed = new URL(url);
    const match = parsed.pathname.match(/\/problems\/([a-z0-9-]+)/i);
    return match ? match[1] : fallbackSlug;
  } catch {
    return fallbackSlug;
  }
}

function hydrateEntry(item) {
  const slug =
    item.slug ||
    extractSlugFromUrl(
      item.leetcodeUrl,
      (item.title || `day-${item.day}`).toLowerCase().replace(/[^a-z0-9]+/g, '-')
    );
  const leetcodeUrl = item.leetcodeUrl || `https://leetcode.com/problems/${slug}/`;
  return {
    ...item,
    slug,
    id: `dec-day-${item.day}`,
    date: item.date || getDecDateString(item.day),
    points: getDifficultyPoints(item.difficulty),
    leetcodeUrl,
    deadlineLabel: `Dec ${item.day}, 2026 • 11:59 PM IST`,
    scheduleStatus: item.scheduleStatus || null, // null -> auto-resolved from competition clock
    internalNotes: item.internalNotes || '',
    updatedAt: item.updatedAt || '2026-11-28T10:00:00+05:30',
    updatedBy: item.updatedBy || 'Arjun Balasubramanian',
  };
}

let inMemorySeed = null;

function readScheduleStore() {
  const stored = readStorage(STORAGE_KEYS.CLUB_SCHEDULE, null);
  if (Array.isArray(stored)) {
    return stored.map(hydrateEntry);
  }
  if (!inMemorySeed) {
    inMemorySeed = INITIAL_CLUB_SCHEDULE.map(hydrateEntry);
  }
  writeStorage(STORAGE_KEYS.CLUB_SCHEDULE, inMemorySeed);
  return inMemorySeed;
}

function writeScheduleStore(list) {
  const hydrated = [...list].sort((a, b) => a.day - b.day).map(hydrateEntry);
  inMemorySeed = hydrated;
  writeStorage(STORAGE_KEYS.CLUB_SCHEDULE, hydrated);
  return hydrated;
}

/**
 * Internal server-side schedule accessor.
 * Student services filter out days > currentCompDay and drafts; Admin sees all 30 days.
 */
export function _internalReadFullSchedule() {
  return readScheduleStore();
}

export function _internalCreateScheduleProblem(payload) {
  const current = readScheduleStore();
  if (current.some((item) => item.day === Number(payload.day))) {
    return { ok: false, error: `Day ${payload.day} already has an assigned problem.` };
  }
  const entry = hydrateEntry({ ...payload, day: Number(payload.day) });
  const next = writeScheduleStore([...current, entry]);
  return { ok: true, item: next.find((i) => i.day === entry.day) };
}

/**
 * Updates a scheduled day entry (used by both dev test hooks and Admin Problem Management).
 */
export function _internalUpdateScheduleDay(dayNumber, patch) {
  const current = readScheduleStore();
  const exists = current.some((i) => i.day === Number(dayNumber));
  let next;
  if (exists) {
    next = current.map((item) =>
      item.day === Number(dayNumber) ? hydrateEntry({ ...item, ...patch, day: Number(dayNumber) }) : item
    );
  } else {
    next = [...current, hydrateEntry({ ...patch, day: Number(dayNumber) })];
  }
  const saved = writeScheduleStore(next);
  return saved.find((item) => item.day === Number(dayNumber)) || null;
}

export function _internalDeleteScheduleDay(dayNumber) {
  const current = readScheduleStore();
  const next = current.filter((item) => item.day !== Number(dayNumber));
  writeScheduleStore(next);
  return true;
}

export function _internalResetSchedule() {
  removeStorage(STORAGE_KEYS.CLUB_SCHEDULE);
  inMemorySeed = INITIAL_CLUB_SCHEDULE.map(hydrateEntry);
  writeStorage(STORAGE_KEYS.CLUB_SCHEDULE, inMemorySeed);
  return inMemorySeed;
}
