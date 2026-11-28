import { Lock, Sparkles } from 'lucide-react';
import { formatCalendarCardDate } from '../../utils/dates';

export function LockedChallenge({
  dayNumber,
  dateStr = null,
  message = 'Challenge locked! Today’s problem comes first.',
  subMessage = 'Your next challenge is waiting. Come back tomorrow!',
}) {
  return (
    <div className="flex flex-col items-center rounded-3xl border border-[#E9E9F2] bg-[#F6F7FC] p-7 text-center">
      <div className="relative flex h-16 w-16 items-center justify-center rounded-2xl bg-[#EEE9FF] text-[#7357E8] shadow-xs">
        <Lock className="h-7 w-7" />
        <span className="absolute -top-1.5 -right-1.5 flex h-6 w-6 items-center justify-center rounded-full bg-[#FFD166] text-[#573B00]">
          <Sparkles className="h-3.5 w-3.5" />
        </span>
      </div>

      {dayNumber && (
        <span className="mt-4 rounded-full bg-white px-3 py-1 text-xs font-extrabold text-[#5741C8] border border-[#E9E9F2]">
          Day {dayNumber} • {formatCalendarCardDate(dateStr, dayNumber)}
        </span>
      )}

      <h3 className="mt-3 text-lg font-extrabold text-[#252640]">{message}</h3>
      <p className="mt-1.5 max-w-sm text-xs leading-relaxed text-[#777B98]">{subMessage}</p>
      <p className="mt-4 rounded-xl bg-white px-3.5 py-2 text-[11px] font-semibold text-[#777B98] border border-[#E9E9F2]">
        Daily challenges unlock sequentially at 12:00 AM IST to keep the competition fair.
      </p>
    </div>
  );
}
