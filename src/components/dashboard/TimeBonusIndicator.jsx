import { Clock, TimerOff } from 'lucide-react';
import { useChallenges } from '../../context/ChallengeContext';
import { calculateTimeBonus } from '../../utils/scoring';

export function TimeBonusIndicator() {
  const { now, windowState, stats, scoringConfig } = useChallenges();
  const currentSlotBonus =
    windowState === 'open' ? calculateTimeBonus(now.toISOString(), 1, scoringConfig) : 0;

  return (
    <div className="flex items-center justify-between gap-3 rounded-2xl border border-[#C5E3FC] bg-[#E8F4FE]/80 px-4 py-3 text-xs">
      <div className="flex items-center gap-2.5">
        <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-white text-[#2F84D6] shadow-2xs">
          {windowState === 'open' ? (
            <Clock className="h-4.5 w-4.5" />
          ) : (
            <TimerOff className="h-4.5 w-4.5 text-[#C8433E]" />
          )}
        </div>
        <div>
          <p className="font-extrabold text-[#252640]">
            {windowState === 'open'
              ? `Current Hour Bonus: +${currentSlotBonus} pts`
              : 'Time Bonus Window Closed'}
          </p>
          <p className="text-[11px] font-medium text-[#3B6D9C]">
            {windowState === 'open'
              ? 'Earlier submissions earn higher hourly time points (+24 at 12 AM down to +1 at 11 PM IST)'
              : 'Cumulative earned time bonus remains safely recorded'}
          </p>
        </div>
      </div>
      <span className="rounded-xl bg-white px-2.5 py-1 text-[11px] font-extrabold text-[#2F84D6] tabular-nums">
        Total: +{stats.timeBonusPoints}
      </span>
    </div>
  );
}
