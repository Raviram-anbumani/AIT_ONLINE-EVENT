import { useState } from 'react';

export function ParticipationChart({ metrics }) {
  const bars = [
    { label: 'Active Today', value: metrics.dailyActive, color: '#7357E8', bg: '#EEE9FF' },
    { label: 'Submitted Today', value: metrics.submittedToday, color: '#54A9F5', bg: '#E8F4FE' },
    { label: 'Solved Today', value: metrics.solvedToday, color: '#45CDA0', bg: '#E5F8F0' },
    { label: 'Pending Review', value: metrics.pendingToday, color: '#D99B00', bg: '#FFF5D9' },
    { label: 'Missed Today', value: metrics.missedToday, color: '#FF8B86', bg: '#FFEBE9' },
  ];

  const maxVal = Math.max(1, ...bars.map((b) => b.value));

  return (
    <div className="space-y-3.5">
      {bars.map((bar) => {
        const pct = Math.max(6, Math.round((bar.value / maxVal) * 100));
        return (
          <div key={bar.label} className="space-y-1">
            <div className="flex items-center justify-between text-xs">
              <span className="font-bold text-[#252640]">{bar.label}</span>
              <span className="font-extrabold text-[#525573] tabular-nums">{bar.value}</span>
            </div>
            <div className="h-3 w-full overflow-hidden rounded-full bg-[#F0F1FA]">
              <div
                style={{ width: `${pct}%`, backgroundColor: bar.color }}
                className="h-full rounded-full transition-all duration-500"
              />
            </div>
          </div>
        );
      })}
    </div>
  );
}

export function SubmissionActivityChart({ dailySeries }) {
  const [hoveredDay, setHoveredDay] = useState(null);
  const maxDayTotal = Math.max(
    10,
    ...dailySeries.map((d) => d.accepted + d.pending + d.rejected)
  );

  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <div className="flex items-center gap-4 font-semibold text-[#525573]">
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-[#45CDA0]" /> Accepted
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-[#FFD166]" /> Pending
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-[#FF8B86]" /> Rejected
          </span>
        </div>

        {hoveredDay && (
          <span className="rounded-lg bg-[#F6F7FC] px-2.5 py-1 text-[11px] font-bold text-[#252640]">
            Day {hoveredDay.day}: {hoveredDay.accepted} acc • {hoveredDay.pending} pend •{' '}
            {hoveredDay.rejected} rej
          </span>
        )}
      </div>

      <div className="mt-5 grid h-48 grid-cols-7 items-end gap-3 border-b border-[#E9E9F2] pb-2">
        {dailySeries.map((item) => {
          const accH = Math.round((item.accepted / maxDayTotal) * 140);
          const pendH = Math.round((item.pending / maxDayTotal) * 140);
          const rejH = Math.round((item.rejected / maxDayTotal) * 140);

          return (
            <div
              key={item.day}
              onMouseEnter={() => setHoveredDay(item)}
              onMouseLeave={() => setHoveredDay(null)}
              className="group flex h-full flex-col items-center justify-end gap-1.5"
            >
              <div className="flex w-full max-w-[34px] flex-col-reverse overflow-hidden rounded-t-xl bg-[#F6F7FC] transition group-hover:scale-105">
                {accH > 0 && (
                  <div
                    style={{ height: `${accH}px` }}
                    className="w-full bg-[#45CDA0]"
                    title={`Accepted: ${item.accepted}`}
                  />
                )}
                {pendH > 0 && (
                  <div
                    style={{ height: `${pendH}px` }}
                    className="w-full bg-[#FFD166]"
                    title={`Pending: ${item.pending}`}
                  />
                )}
                {rejH > 0 && (
                  <div
                    style={{ height: `${rejH}px` }}
                    className="w-full bg-[#FF8B86]"
                    title={`Rejected: ${item.rejected}`}
                  />
                )}
              </div>
              <span className="text-[11px] font-bold text-[#777B98]">D{item.day}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
