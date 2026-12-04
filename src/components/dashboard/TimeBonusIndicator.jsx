import { Clock, TimerOff } from 'lucide-react';
import { useChallenges } from '../../context/ChallengeContext';
import { formatDurationClock } from '../../utils/arenaConstants';
import { calculateCodingActiveTimeBonus, getMatchingCodingTimeTier } from '../../utils/scoring';

export function TimeBonusIndicator() {
  const { windowState, stats, scoringConfig, todayArenaSummary } = useChallenges();
  const isEnabled = Boolean(scoringConfig?.codingTimeBonusEnabled);
  const activeSeconds = todayArenaSummary?.accumulatedActiveSeconds ?? 0;
  const currentBonus = isEnabled
    ? calculateCodingActiveTimeBonus(activeSeconds, scoringConfig)
    : 0;
  const activeTier = isEnabled ? getMatchingCodingTimeTier(activeSeconds, scoringConfig) : null;

  return (
    <div className="flex items-center justify-between gap-3 rounded-2xl border border-[#C5E3FC] bg-[#E8F4FE]/80 px-4 py-3 text-xs">
      <div className="flex items-center gap-2.5">
        <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-white text-[#2F84D6] shadow-2xs">
          {windowState === 'open' && isEnabled ? (
            <Clock className="h-4 w-4" />
          ) : (
            <TimerOff className="h-4 w-4 text-[#777B98]" />
          )}
        </div>
        <div>
          <p className="font-extrabold text-[#252640]">
            {!isEnabled
              ? 'Coding Active-Time Bonus Disabled'
              : windowState === 'open'
              ? `Active Coding Bonus Tier: +${currentBonus} pts`
              : 'Coding Active-Time Bonus Window Closed'}
          </p>
          <p className="text-[11px] font-medium text-[#3B6D9C]">
            {!isEnabled
              ? 'Disabled by administrator in scoring configuration.'
              : windowState === 'open'
              ? activeSeconds > 0
                ? `Active arena timer: ${formatDurationClock(activeSeconds)} (${activeTier?.label || 'Tier active'}) — admin review wait time excluded`
                : `Measured strictly from active Coding Arena solve time (${activeTier?.label || '0–15 min = +10 pts'})`
              : 'Earned active-time bonuses remain safely recorded'}
          </p>
        </div>
      </div>
      <span className="rounded-xl bg-white px-2.5 py-1 text-[11px] font-extrabold text-[#2F84D6] tabular-nums">
        Total: +{stats.timeBonusPoints}
      </span>
    </div>
  );
}
