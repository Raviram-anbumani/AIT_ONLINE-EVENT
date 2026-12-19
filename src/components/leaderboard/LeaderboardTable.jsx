import { ArrowDown, ArrowUp, ArrowUpDown, Flame, Minus, Search } from 'lucide-react';
import { useChallenges } from '../../context/ChallengeContext';
import { StudentAvatar } from '../common/StudentAvatar';

export function LeaderboardTable({
  rows,
  totalFilteredCount,
  search,
  onSearchChange,
  onToggleSort,
  page,
  totalPages,
  onPageChange,
}) {
  const { totalDays } = useChallenges();
  const seasonTotal = Math.max(1, Number(totalDays) || 1);
  const renderMovement = (movement) => {
    if (movement > 0) {
      return (
        <span className="inline-flex items-center gap-0.5 text-[11px] font-bold text-[#1E8E68]">
          <ArrowUp className="h-3 w-3" />
          {movement}
        </span>
      );
    }
    if (movement < 0) {
      return (
        <span className="inline-flex items-center gap-0.5 text-[11px] font-bold text-[#C8433E]">
          <ArrowDown className="h-3 w-3" />
          {Math.abs(movement)}
        </span>
      );
    }
    return (
      <span className="inline-flex items-center text-[11px] font-semibold text-[#777B98]">
        <Minus className="h-3 w-3" />
      </span>
    );
  };

  return (
    <section className="card-surface overflow-hidden rounded-3xl">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E9E9F2] p-5">
        <div>
          <h2 className="text-lg font-extrabold text-[#252640]">
            Complete Standings ({totalFilteredCount} Students)
          </h2>
          <p className="text-xs text-[#777B98]">
            Automated scoring across problem difficulty, daily logins, time bonuses &amp; streaks
          </p>
        </div>

        <div className="relative w-full sm:w-72">
          <Search className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-[#777B98]" />
          <input
            type="text"
            value={search}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="Search name, reg ID, or dept..."
            className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] py-2 pr-4 pl-10 text-sm outline-none transition focus:border-[#7357E8] focus:bg-white focus:ring-3 focus:ring-[#EEE9FF]"
          />
        </div>
      </div>

      {/* Desktop Table */}
      <div className="hidden overflow-x-auto md:block">
        <table className="w-full border-collapse text-left text-sm">
          <thead>
            <tr className="border-b border-[#E9E9F2] bg-[#F6F7FC] text-xs font-extrabold uppercase tracking-wider text-[#777B98]">
              <th className="px-5 py-3.5">
                <button
                  type="button"
                  onClick={() => onToggleSort('rank')}
                  className="inline-flex items-center gap-1 hover:text-[#252640]"
                >
                  Rank <ArrowUpDown className="h-3.5 w-3.5" />
                </button>
              </th>
              <th className="px-5 py-3.5">Student</th>
              <th className="px-5 py-3.5">Reg ID</th>
              <th className="px-5 py-3.5">
                <button
                  type="button"
                  onClick={() => onToggleSort('solvedCount')}
                  className="inline-flex items-center gap-1 hover:text-[#252640]"
                >
                  Solved <ArrowUpDown className="h-3.5 w-3.5" />
                </button>
              </th>
              <th className="px-5 py-3.5">
                <button
                  type="button"
                  onClick={() => onToggleSort('timeBonusPoints')}
                  className="inline-flex items-center gap-1 hover:text-[#252640]"
                >
                  Time Bonus <ArrowUpDown className="h-3.5 w-3.5" />
                </button>
              </th>
              <th className="px-5 py-3.5">
                <button
                  type="button"
                  onClick={() => onToggleSort('points')}
                  className="inline-flex items-center gap-1 hover:text-[#252640]"
                >
                  Total Points <ArrowUpDown className="h-3.5 w-3.5" />
                </button>
              </th>
              <th className="px-5 py-3.5">
                <button
                  type="button"
                  onClick={() => onToggleSort('currentStreak')}
                  className="inline-flex items-center gap-1 hover:text-[#252640]"
                >
                  Streak <ArrowUpDown className="h-3.5 w-3.5" />
                </button>
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#E9E9F2]">
            {rows.map((row) => (
              <tr
                key={row.id}
                className={
                  row.isCurrentUser
                    ? 'bg-[#EEE9FF]/70 font-semibold'
                    : 'transition hover:bg-[#F6F7FC]/75'
                }
              >
                <td className="px-5 py-3.5">
                  <div className="flex items-center gap-2.5">
                    <span className="w-8 text-sm font-extrabold text-[#252640] tabular-nums">
                      #{row.rank}
                    </span>
                    {renderMovement(row.rankMovement)}
                  </div>
                </td>
                <td className="px-5 py-3.5">
                  <div className="flex items-center gap-3">
                    <StudentAvatar
                      name={row.name}
                      color={row.avatarColor}
                      size="sm"
                      highlight={row.isCurrentUser}
                    />
                    <div>
                      <p className="text-xs font-bold text-[#252640]">
                        {row.name}{' '}
                        {row.isCurrentUser && (
                          <span className="ml-1 rounded-full bg-[#7357E8] px-2 py-0.5 text-[10px] font-bold text-white">
                            You
                          </span>
                        )}
                      </p>
                      <p className="text-[11px] text-[#777B98]">{row.department}</p>
                    </div>
                  </div>
                </td>
                <td className="px-5 py-3.5 text-xs font-semibold text-[#525573]">
                  {row.regNo}
                </td>
                <td className="px-5 py-3.5 text-xs font-bold text-[#1E8E68] tabular-nums">
                  {row.solvedCount} / {seasonTotal}
                </td>
                <td className="px-5 py-3.5 text-xs font-bold text-[#2F84D6] tabular-nums">
                  +{row.timeBonusPoints ?? 0}
                </td>
                <td className="px-5 py-3.5 text-sm font-extrabold text-[#5741C8] tabular-nums">
                  {row.points}
                </td>
                <td className="px-5 py-3.5">
                  <span className="inline-flex items-center gap-1 rounded-full bg-[#FFF5D9] px-2.5 py-1 text-xs font-bold text-[#A26E00] tabular-nums">
                    <Flame className="h-3.5 w-3.5" />
                    {row.currentStreak}d
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Mobile Cards */}
      <div className="divide-y divide-[#E9E9F2] md:hidden">
        {rows.map((row) => (
          <div
            key={row.id}
            className={`flex items-center justify-between gap-3 p-4 ${
              row.isCurrentUser ? 'bg-[#EEE9FF]/75' : ''
            }`}
          >
            <div className="flex min-w-0 items-center gap-3">
              <div className="flex w-9 shrink-0 flex-col items-center">
                <span className="text-xs font-extrabold text-[#252640]">#{row.rank}</span>
                {renderMovement(row.rankMovement)}
              </div>
              <StudentAvatar name={row.name} color={row.avatarColor} size="sm" />
              <div className="min-w-0">
                <p className="truncate text-xs font-bold text-[#252640]">
                  {row.name} {row.isCurrentUser && '(You)'}
                </p>
                <p className="truncate text-[11px] text-[#777B98]">
                  {row.regNo} • {row.solvedCount} solved • +{row.timeBonusPoints ?? 0} time •{' '}
                  {row.currentStreak}d
                </p>
              </div>
            </div>
            <span className="shrink-0 text-sm font-extrabold text-[#5741C8] tabular-nums">
              {row.points} pts
            </span>
          </div>
        ))}
      </div>

      {/* Pagination */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#E9E9F2] bg-[#F6F7FC] px-5 py-3.5 text-xs">
        <span className="font-semibold text-[#777B98]">
          Page {page} of {totalPages}
        </span>
        <div className="flex items-center gap-2">
          <button
            type="button"
            disabled={page <= 1}
            onClick={() => onPageChange(Math.max(1, page - 1))}
            className="rounded-xl border border-[#E9E9F2] bg-white px-3 py-1.5 font-bold text-[#252640] disabled:opacity-45"
          >
            Previous
          </button>
          <button
            type="button"
            disabled={page >= totalPages}
            onClick={() => onPageChange(Math.min(totalPages, page + 1))}
            className="rounded-xl border border-[#E9E9F2] bg-white px-3 py-1.5 font-bold text-[#252640] disabled:opacity-45"
          >
            Next
          </button>
        </div>
      </div>
    </section>
  );
}
