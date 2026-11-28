import { Flame } from 'lucide-react';
import { useChallenges } from '../../context/ChallengeContext';
import { SCORING_CONFIG } from '../../utils/scoring';

export function StreakIndicator() {
  const { stats } = useChallenges();
  const nextMilestone = SCORING_CONFIG.streakMilestones.find(
    (m) => m.days > stats.currentStreak
  );

  return (
    <div className="flex items-center justify-between gap-3 rounded-2xl border border-[#FDE29B] bg-[#FFF5D9]/75 px-4 py-3 text-xs">
      <div className="flex items-center gap-2.5">
        <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-white text-[#D97706] shadow-2xs">
          <Flame className="h-4.5 w-4.5 animate-flame" />
        </div>
        <div>
          <p className="font-extrabold text-[#252640]">
            {stats.currentStreak}-Day Active Streak
          </p>
          <p className="text-[11px] font-medium text-[#8A5D00]">
            {nextMilestone
              ? `${nextMilestone.days - stats.currentStreak} more days to +${nextMilestone.bonus} milestone`
              : 'Max 30-day streak milestone achieved!'}
          </p>
        </div>
      </div>
      <span className="rounded-xl bg-white px-2.5 py-1 text-[11px] font-extrabold text-[#A26E00]">
        Best: {stats.longestStreak}d
      </span>
    </div>
  );
}
