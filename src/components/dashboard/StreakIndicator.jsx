import { Flame } from 'lucide-react';
import { useChallenges } from '../../context/ChallengeContext';

export function StreakIndicator() {
  const { stats, scoringConfig } = useChallenges();
  const milestones = scoringConfig?.streakMilestones || [];
  const sortedMilestones = [...milestones].sort((a, b) => a.days - b.days);
  const nextMilestone = sortedMilestones.find((m) => m.days > stats.currentStreak);
  const maxMilestoneDays =
    sortedMilestones.length > 0 ? sortedMilestones[sortedMilestones.length - 1].days : null;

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
              ? `${nextMilestone.days - stats.currentStreak} more ${
                  nextMilestone.days - stats.currentStreak === 1 ? 'day' : 'days'
                } to +${nextMilestone.bonus} milestone`
              : maxMilestoneDays
              ? `Max ${maxMilestoneDays}-day streak milestone achieved!`
              : 'All streak milestones achieved!'}
          </p>
        </div>
      </div>
      <span className="rounded-xl bg-white px-2.5 py-1 text-[11px] font-extrabold text-[#A26E00]">
        Best: {stats.longestStreak}d
      </span>
    </div>
  );
}
