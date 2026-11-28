import { CheckCircle2, Clock } from 'lucide-react';
import { useChallenges } from '../../context/ChallengeContext';

export function LoginRewardIndicator() {
  const {
    todayLoginCollected,
    todayLoginPoints,
    currentCompDay,
    totalDays,
    scoringConfig,
    isLoadingData,
  } = useChallenges();

  const maxDays = Math.max(1, totalDays || 30);
  if (currentCompDay < 1 || currentCompDay > maxDays) {
    return null;
  }

  let messageText;
  if (isLoadingData && !todayLoginCollected) {
    messageText = 'Checking daily login reward status...';
  } else if (todayLoginCollected) {
    if (todayLoginPoints === 0) {
      messageText =
        'Daily login recorded — daily login reward is currently disabled (0 points awarded).';
    } else if (typeof todayLoginPoints === 'number' && todayLoginPoints > 0) {
      const unit = todayLoginPoints === 1 ? 'point' : 'points';
      messageText = `Daily login reward collected: +${todayLoginPoints} ${unit}`;
    } else {
      messageText = 'Daily login reward collected.';
    }
  } else if (scoringConfig?.loginPoints === 0) {
    messageText = 'Daily login reward is currently disabled (0 points configured).';
  } else {
    messageText = 'Log in today to collect your daily participation points.';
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
        <p className="font-bold">{messageText}</p>
      </div>
      <span className="shrink-0 rounded-full bg-white px-2.5 py-0.5 text-[11px] font-extrabold shadow-2xs">
        Day {currentCompDay}
      </span>
    </div>
  );
}
