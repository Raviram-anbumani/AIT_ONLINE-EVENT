import { CheckCircle2, Clock } from 'lucide-react';
import { useChallenges } from '../../context/ChallengeContext';
import { SCORING_CONFIG } from '../../utils/scoring';

export function LoginRewardIndicator() {
  const { todayLoginCollected, currentCompDay } = useChallenges();

  if (currentCompDay < 1 || currentCompDay > 30) {
    return null;
  }

  return (
    <div
      className={`flex items-center justify-between gap-3 rounded-2xl border px-4 py-3 text-xs ${
        todayLoginCollected
          ? 'border-[#B9EBD7] bg-[#E5F8F0]/85 text-[#1E8E68]'
          : 'border-[#FDE29B] bg-[#FFF5D9]/85 text-[#A26E00]'
      }`}
    >
      <div className="flex items-center gap-2.5">
        {todayLoginCollected ? (
          <CheckCircle2 className="h-4.5 w-4.5 shrink-0" />
        ) : (
          <Clock className="h-4.5 w-4.5 shrink-0" />
        )}
        <p className="font-bold">
          {todayLoginCollected
            ? `Daily login reward collected: +${SCORING_CONFIG.loginPoints} points`
            : 'Log in today to collect your daily participation points.'}
        </p>
      </div>
      <span className="shrink-0 rounded-full bg-white px-2.5 py-0.5 text-[11px] font-extrabold shadow-2xs">
        Day {currentCompDay}
      </span>
    </div>
  );
}
