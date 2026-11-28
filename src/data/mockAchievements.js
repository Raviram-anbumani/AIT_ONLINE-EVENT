/**
 * Achievement definitions and unlock eligibility engine.
 * Never exposes future challenge details or problem titles.
 */

export const MOCK_ACHIEVEMENTS = [
  {
    id: 'first-blood',
    name: 'First Blood',
    description: 'Get your first daily challenge submission accepted within the window.',
    requirement: '1 accepted problem',
    iconName: 'Zap',
    accent: 'mint',
    pointsHint: 'Milestone Badge',
    target: 1,
    metric: 'solvedCount',
  },
  {
    id: 'getting-started',
    name: 'Getting Started',
    description: 'Build momentum by solving three verified December challenges.',
    requirement: '3 accepted problems',
    iconName: 'Rocket',
    accent: 'sky',
    pointsHint: 'Momentum Badge',
    target: 3,
    metric: 'solvedCount',
  },
  {
    id: 'consistency-rookie',
    name: 'Consistency Rookie',
    description: 'Submit and pass three consecutive competition days within the daily deadline.',
    requirement: '3-day solving streak',
    iconName: 'Flame',
    accent: 'yellow',
    pointsHint: '+5 Streak Bonus',
    target: 3,
    metric: 'longestStreak',
  },
  {
    id: 'consistency-pro',
    name: 'Consistency Pro',
    description: 'Complete seven consecutive accepted challenges without missing a deadline.',
    requirement: '7-day solving streak',
    iconName: 'Award',
    accent: 'purple',
    pointsHint: '+15 Streak Bonus',
    target: 7,
    metric: 'longestStreak',
  },
  {
    id: 'unstoppable',
    name: 'Unstoppable',
    description: 'Maintain an unbroken fifteen-day verified submission streak.',
    requirement: '15-day solving streak',
    iconName: 'Crown',
    accent: 'purple',
    pointsHint: '+30 Streak Bonus',
    target: 15,
    metric: 'longestStreak',
  },
  {
    id: 'perfect-month',
    name: 'Perfect Month',
    description: 'Complete every single competition day across the 30-day season.',
    requirement: 'All 30 problems solved',
    iconName: 'Trophy',
    accent: 'yellow',
    pointsHint: '+50 Completion Bonus',
    target: 30,
    metric: 'solvedCount',
  },
  {
    id: 'hard-mode',
    name: 'Hard Mode',
    description: 'Conquer an upper-tier Hard daily challenge and earn 30 base points.',
    requirement: '1 Hard problem solved',
    iconName: 'ShieldCheck',
    accent: 'coral',
    pointsHint: '30 pts Problem Tier',
    target: 1,
    metric: 'hardSolved',
  },
  {
    id: 'challenge-master',
    name: 'Challenge Master',
    description: 'Achieve total perfection: 30 consecutive accepted days from start to finish.',
    requirement: '30-day consecutive streak',
    iconName: 'Sparkles',
    accent: 'mint',
    pointsHint: '+100 Streak Bonus',
    target: 30,
    metric: 'longestStreak',
  },
];

export function evaluateAchievements(stats) {
  return MOCK_ACHIEVEMENTS.map((badge) => {
    const currentValue = stats[badge.metric] ?? 0;
    const unlocked = currentValue >= badge.target;
    const progressPct = Math.min(100, Math.round((currentValue / badge.target) * 100));
    return {
      ...badge,
      unlocked,
      currentValue: Math.min(currentValue, badge.target),
      progressPct,
    };
  });
}
