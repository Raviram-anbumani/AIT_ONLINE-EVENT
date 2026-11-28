import { useMemo, useState } from 'react';
import { ChallengeCalendarGrid } from '../components/calendar/ChallengeCalendarGrid';
import { ChallengeDetailsModal } from '../components/calendar/ChallengeDetailsModal';
import { useChallenges } from '../context/ChallengeContext';
import { SUBMISSION_STATUS } from '../utils/calendarStatus';
import { formatCalendarCardDate } from '../utils/dates';

export default function ChallengeCalendar() {
  const { calendarEntries, competitionInfo, totalDays } = useChallenges();
  const [selectedEntry, setSelectedEntry] = useState(null);

  const summary = useMemo(() => {
    const challengeDays = calendarEntries.filter((e) => !e.isFinale);
    const solved = challengeDays.filter((e) => e.status === SUBMISSION_STATUS.ACCEPTED).length;
    const missed = challengeDays.filter(
      (e) =>
        e.status === SUBMISSION_STATUS.MISSED ||
        e.status === SUBMISSION_STATUS.CLOSED ||
        e.status === SUBMISSION_STATUS.REJECTED
    ).length;
    const pending = challengeDays.filter((e) => e.status === SUBMISSION_STATUS.PENDING).length;
    const upcoming = challengeDays.filter((e) => e.status === SUBMISSION_STATUS.LOCKED).length;

    return { solved, missed, pending, upcoming };
  }, [calendarEntries]);

  return (
    <div className="space-y-6">
      {/* Summary Counters */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 sm:gap-4">
        <div className="rounded-2xl border border-[#B9EBD7] bg-[#E5F8F0] p-4">
          <p className="text-[11px] font-bold uppercase tracking-wide text-[#256D55]">
            Problems Solved
          </p>
          <p className="mt-1 text-2xl font-extrabold text-[#1E8E68]">{summary.solved}</p>
        </div>
        <div className="rounded-2xl border border-[#FFC7C4] bg-[#FFEBE9] p-4">
          <p className="text-[11px] font-bold uppercase tracking-wide text-[#9F332F]">
            Problems Missed
          </p>
          <p className="mt-1 text-2xl font-extrabold text-[#C8433E]">{summary.missed}</p>
        </div>
        <div className="rounded-2xl border border-[#FDE29B] bg-[#FFF5D9] p-4">
          <p className="text-[11px] font-bold uppercase tracking-wide text-[#8A5D00]">
            Pending Verification
          </p>
          <p className="mt-1 text-2xl font-extrabold text-[#A26E00]">{summary.pending}</p>
        </div>
        <div className="rounded-2xl border border-[#E9E9F2] bg-white p-4">
          <p className="text-[11px] font-bold uppercase tracking-wide text-[#777B98]">
            Upcoming Days
          </p>
          <p className="mt-1 text-2xl font-extrabold text-[#252640]">{summary.upcoming}</p>
        </div>
      </div>

      {/* Calendar Card */}
      <section className="card-surface rounded-3xl p-5 sm:p-7">
        <div className="flex flex-wrap items-center justify-between gap-4 border-b border-[#E9E9F2] pb-5">
          <div>
            <h2 className="text-xl font-extrabold text-[#252640]">
              {competitionInfo?.competition_name || 'Decade Dash'} Calendar ({totalDays} Days)
            </h2>
            <p className="mt-0.5 text-xs text-[#777B98]">
              {competitionInfo?.start_date && competitionInfo?.end_date
                ? `${formatCalendarCardDate(competitionInfo.start_date)} – ${formatCalendarCardDate(competitionInfo.end_date)} • `
                : ''}
              Future dates are strictly locked until 12:00 AM IST on their competition day
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3 text-xs font-semibold text-[#525573]">
            <span className="inline-flex items-center gap-1.5">
              <span className="h-3 w-3 rounded-full bg-[#45CDA0]" /> Solved
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-3 w-3 rounded-full bg-[#FF8B86]" /> Missed / Closed
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-3 w-3 rounded-full bg-[#FFD166]" /> Pending
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-3 w-3 rounded-full border-2 border-[#7357E8] bg-[#EEE9FF]" /> Today
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-3 w-3 rounded-full bg-[#D7D9EA]" /> Locked Future
            </span>
          </div>
        </div>

        <div className="mt-5">
          <ChallengeCalendarGrid
            calendarEntries={calendarEntries}
            onSelectDay={setSelectedEntry}
          />
        </div>
      </section>

      <ChallengeDetailsModal entry={selectedEntry} onClose={() => setSelectedEntry(null)} />
    </div>
  );
}
