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
    description: 'Build momentum by solving three verified daily challenges.',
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
    description: 'Complete five consecutive accepted challenges without missing a deadline.',
    requirement: '5-day solving streak',
    iconName: 'Award',
    accent: 'purple',
    pointsHint: '+15 Streak Bonus',
    target: 5,
    metric: 'longestStreak',
  },
  {
    id: 'unstoppable',
    name: 'Unstoppable',
    description: 'Maintain an unbroken seven-day verified submission streak.',
    requirement: '7-day solving streak',
    iconName: 'Crown',
    accent: 'purple',
    pointsHint: '+25 Streak Bonus',
    target: 7,
    metric: 'longestStreak',
  },
  {
    id: 'perfect-month',
    name: 'Perfect Season',
    description: 'Complete every single competition day across the 11-day season.',
    requirement: 'All 11 problems solved',
    iconName: 'Trophy',
    accent: 'yellow',
    pointsHint: '+50 Completion Bonus',
    target: 11,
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
    description: 'Complete every single day from start to finish without breaking your streak.',
    requirement: '11-day consecutive streak',
    iconName: 'Sparkles',
    accent: 'mint',
    pointsHint: '+100 Streak Bonus',
    target: 11,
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
