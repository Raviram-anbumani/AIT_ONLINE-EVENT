import { AnimatePresence, motion } from 'framer-motion';
import {
  Download,
  Flame,
  Lock,
  Scale,
  Search,
  ShieldAlert,
  Sparkles,
  X,
} from 'lucide-react';
import { useMemo, useState } from 'react';
import { toast } from 'sonner';
import { StudentAvatar } from '../../components/common/StudentAvatar';
import { LeaderboardPodium } from '../../components/leaderboard/LeaderboardPodium';
import { DEPARTMENTS } from '../../constants/departments';
import { SUBMISSION_STATUS } from '../../utils/calendarStatus';
import { formatISTTimeString } from '../../utils/dates';
import { hasPermission, PERMISSIONS } from '../../utils/permissions';
import { useAdminAuth } from '../auth/AdminAuthContext';
import { useAdminData } from '../context/AdminDataContext';

const PAGE_SIZE = 20;

export default function LeaderboardManagement() {
  const { adminUser } = useAdminAuth();
  const { students, submissions, settings, freezeLeaderboard } = useAdminData();

  const [search, setSearch] = useState('');
  const [deptFilter, setDeptFilter] = useState('All');
  const [yearFilter, setYearFilter] = useState('All');
  const [page, setPage] = useState(1);
  const [breakdownStudent, setBreakdownStudent] = useState(null);
  const [confirmFreeze, setConfirmFreeze] = useState(false);

  const pendingCount = submissions.filter((s) => s.status === SUBMISSION_STATUS.PENDING).length;
  const canFreeze = hasPermission(adminUser, PERMISSIONS.FREEZE_LEADERBOARD, settings);

  const departments = useMemo(() => {
    const extra = students
      .map((s) => s.department)
      .filter((d) => d && !DEPARTMENTS.includes(d));
    return ['All', ...DEPARTMENTS, ...Array.from(new Set(extra)).sort()];
  }, [students]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return students.filter((s) => {
      if (deptFilter !== 'All' && s.department !== deptFilter) return false;
      if (yearFilter !== 'All' && s.year !== yearFilter) return false;
      if (q) {
        const text = `${s.name} ${s.regNo} ${s.department}`.toLowerCase();
        if (!text.includes(q)) return false;
      }
      return true;
    });
  }, [students, search, deptFilter, yearFilter]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const rows = filtered.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE);

  const handleExportCsv = () => {
    const headers = [
      'Rank',
      'Name',
      'RegNo',
      'Department',
      'Year',
      'TotalPoints',
      'Solved',
      'DifficultyPoints',
      'LoginPoints',
      'StreakBonus',
      'TimeBonus',
      'ManualAdjustments',
      'CurrentStreak',
    ];
    const csvRows = [
      headers.join(','),
      ...filtered.map((s) =>
        [
          s.rank,
          `"${s.name}"`,
          s.regNo,
          `"${s.department}"`,
          `"${s.year}"`,
          s.points,
          s.solvedCount,
          s.difficultyPoints,
          s.loginPoints,
          s.streakBonus,
          s.timeBonusPoints,
          s.manualAdjustmentPoints,
          s.currentStreak,
        ].join(',')
      ),
    ];
    const blob = new Blob([csvRows.join('\n')], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = 'decdash-leaderboard-dec2026.csv';
    link.click();
    URL.revokeObjectURL(url);
    toast.success('Exported leaderboard CSV.');
  };

  const handleFreeze = async () => {
    const res = await freezeLeaderboard(pendingCount);
    if (!res.ok) {
      toast.error(res.error);
      return;
    }
    setConfirmFreeze(false);
    toast.success('Final leaderboard frozen and competition closed!');
  };

  return (
    <div className="space-y-6">
      {settings.leaderboardFrozen && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#B9EBD7] bg-[#E5F8F0] px-5 py-4 text-xs">
          <div className="flex items-center gap-2.5 text-[#1E8E68]">
            <Lock className="h-4.5 w-4.5" />
            <div>
              <p className="text-sm font-extrabold">FINAL LEADERBOARD FROZEN</p>
              <p className="font-semibold">
                Finalized by {settings.frozenBy} on {formatISTTimeString(settings.frozenAt)} IST
              </p>
            </div>
          </div>
          <span className="rounded-full bg-white px-3 py-1 font-extrabold text-[#1E8E68]">
            Winner: {students[0]?.name}
          </span>
        </div>
      )}

      <LeaderboardPodium topThree={students.slice(0, 3)} />

      {/* Tie-Breaker Explanation + Actions */}
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-[#E9E9F2] bg-white px-5 py-4 text-xs">
        <div className="flex items-start gap-2.5 text-[#525573]">
          <Scale className="mt-0.5 h-4 w-4 shrink-0 text-[#7357E8]" />
          <p>
            <strong className="text-[#252640]">Automated Tie-Breaking Order:</strong> Total Points
            → Accepted Problems → Cumulative Time Bonus → Longest Streak → Earlier Accepted
            Submission. Direct rank editing is disabled.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={handleExportCsv}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3.5 py-2 font-bold text-[#252640] hover:bg-[#EEE9FF]/60"
          >
            <Download className="h-3.5 w-3.5 text-[#7357E8]" />
            Export CSV
          </button>

          {canFreeze && !settings.leaderboardFrozen && (
            <button
              type="button"
              onClick={() => setConfirmFreeze(true)}
              className="inline-flex items-center gap-1.5 rounded-xl btn-primary-gradient px-4 py-2 font-bold text-white shadow-sm"
            >
              <Lock className="h-3.5 w-3.5" />
              Freeze Final Standings
            </button>
          )}
        </div>
      </div>

      {/* Freeze Confirmation */}
      {confirmFreeze && (
        <div className="rounded-2xl border border-[#FDE29B] bg-[#FFF5D9] p-4 text-xs">
          <div className="flex items-start gap-2.5">
            <ShieldAlert className="mt-0.5 h-4.5 w-4.5 shrink-0 text-[#A26E00]" />
            <div className="flex-1">
              <p className="font-extrabold text-[#A26E00]">
                Confirm Freezing Final Leaderboard
              </p>
              <p className="mt-1 text-[#8A5D00]">
                {pendingCount > 0
                  ? `Blocked: There are still ${pendingCount} pending submissions awaiting verification. Resolve all pending submissions first.`
                  : 'All submissions are verified. Freezing marks the competition Completed and preserves final rankings.'}
              </p>
              <div className="mt-3 flex gap-2">
                <button
                  type="button"
                  disabled={pendingCount > 0}
                  onClick={handleFreeze}
                  className="rounded-xl bg-[#7357E8] px-4 py-2 font-bold text-white disabled:opacity-45"
                >
                  Confirm Freeze
                </button>
                <button
                  type="button"
                  onClick={() => setConfirmFreeze(false)}
                  className="rounded-xl border border-[#FDE29B] bg-white px-4 py-2 font-bold text-[#8A5D00]"
                >
                  Cancel
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Search & Filters */}
      <section className="card-surface overflow-hidden rounded-3xl">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E9E9F2] p-5">
          <div className="relative w-full sm:w-72">
            <Search className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-[#777B98]" />
            <input
              type="text"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              placeholder="Search student or reg no..."
              className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] py-2 pr-3 pl-9 text-xs outline-none focus:border-[#7357E8] focus:bg-white"
            />
          </div>
          <div className="flex flex-wrap gap-2">
            <select
              aria-label="Filter leaderboard department"
              value={deptFilter}
              onChange={(e) => {
                setDeptFilter(e.target.value);
                setPage(1);
              }}
              className="max-w-[280px] truncate rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 text-xs font-bold outline-none"
            >
              {departments.map((d) => (
                <option key={d} value={d}>
                  {d === 'All' ? 'All Departments' : d}
                </option>
              ))}
            </select>
            <select
              aria-label="Filter leaderboard year"
              value={yearFilter}
              onChange={(e) => {
                setYearFilter(e.target.value);
                setPage(1);
              }}
              className="max-w-[280px] truncate rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 text-xs font-bold outline-none"
            >
              {['All', 'First Year', 'Second Year', 'Third Year', 'Final Year'].map((y) => (
                <option key={y} value={y}>
                  {y === 'All' ? 'All Years' : y}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-[#E9E9F2] bg-[#F6F7FC] text-[11px] font-extrabold uppercase tracking-wider text-[#777B98]">
                <th className="px-4 py-3.5">Rank</th>
                <th className="px-4 py-3.5">Student</th>
                <th className="px-4 py-3.5">Reg No</th>
                <th className="px-4 py-3.5">Total</th>
                <th className="px-4 py-3.5">Solved</th>
                <th className="px-4 py-3.5">Diff Pts</th>
                <th className="px-4 py-3.5">Login</th>
                <th className="px-4 py-3.5">Streak Bonus</th>
                <th className="px-4 py-3.5">Time Bonus</th>
                <th className="px-4 py-3.5">Streak</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E9E9F2]">
              {rows.map((row) => (
                <tr
                  key={row.id}
                  onClick={() => setBreakdownStudent(row)}
                  className="cursor-pointer transition hover:bg-[#EEE9FF]/35"
                >
                  <td className="px-4 py-3.5 font-extrabold text-[#252640] tabular-nums">
                    #{row.rank}
                  </td>
                  <td className="px-4 py-3.5">
                    <div className="flex items-center gap-2.5">
                      <StudentAvatar name={row.name} color={row.avatarColor} size="sm" />
                      <div>
                        <p className="font-bold text-[#252640]">{row.name}</p>
                        <p className="text-[11px] text-[#777B98]">{row.department}</p>
                      </div>
                    </div>
                  </td>
                  <td className="px-4 py-3.5 font-semibold text-[#525573]">{row.regNo}</td>
                  <td className="px-4 py-3.5 text-sm font-extrabold text-[#5741C8] tabular-nums">
                    {row.points}
                  </td>
                  <td className="px-4 py-3.5 font-bold text-[#1E8E68] tabular-nums">
                    {row.solvedCount}
                  </td>
                  <td className="px-4 py-3.5 font-semibold text-[#252640] tabular-nums">
                    +{row.difficultyPoints}
                  </td>
                  <td className="px-4 py-3.5 font-semibold text-[#1E8E68] tabular-nums">
                    +{row.loginPoints}
                  </td>
                  <td className="px-4 py-3.5 font-semibold text-[#A26E00] tabular-nums">
                    +{row.streakBonus}
                  </td>
                  <td className="px-4 py-3.5 font-semibold text-[#2F84D6] tabular-nums">
                    +{row.timeBonusPoints}
                  </td>
                  <td className="px-4 py-3.5">
                    <span className="inline-flex items-center gap-1 rounded-full bg-[#FFF5D9] px-2 py-0.5 text-[11px] font-bold text-[#A26E00]">
                      <Flame className="h-3 w-3" /> {row.currentStreak}d
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="flex items-center justify-between border-t border-[#E9E9F2] bg-[#F6F7FC] px-5 py-3.5 text-xs">
          <span className="font-semibold text-[#777B98]">
            Page {safePage} of {totalPages}
          </span>
          <div className="flex gap-2">
            <button
              type="button"
              disabled={safePage <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              className="rounded-xl border border-[#E9E9F2] bg-white px-3 py-1.5 font-bold disabled:opacity-45"
            >
              Previous
            </button>
            <button
              type="button"
              disabled={safePage >= totalPages}
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              className="rounded-xl border border-[#E9E9F2] bg-white px-3 py-1.5 font-bold disabled:opacity-45"
            >
              Next
            </button>
          </div>
        </div>
      </section>

      {/* Point Breakdown Modal */}
      <AnimatePresence>
        {breakdownStudent && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 flex items-center justify-center bg-[#252640]/40 p-4 backdrop-blur-xs"
            onClick={() => setBreakdownStudent(null)}
          >
            <motion.div
              initial={{ opacity: 0, scale: 0.95 }}
              animate={{ opacity: 1, scale: 1 }}
              onClick={(e) => e.stopPropagation()}
              className="relative w-full max-w-md rounded-3xl border border-[#E9E9F2] bg-white p-6 shadow-2xl"
            >
              <button
                type="button"
                onClick={() => setBreakdownStudent(null)}
                className="absolute top-5 right-5 rounded-xl p-1.5 text-[#777B98] hover:bg-[#F0F1FA]"
              >
                <X className="h-5 w-5" />
              </button>

              <div className="flex items-center gap-3">
                <StudentAvatar
                  name={breakdownStudent.name}
                  color={breakdownStudent.avatarColor}
                  size="md"
                />
                <div>
                  <h3 className="text-lg font-extrabold text-[#252640]">
                    {breakdownStudent.name}
                  </h3>
                  <p className="text-xs font-semibold text-[#777B98]">
                    Rank #{breakdownStudent.rank} • {breakdownStudent.regNo}
                  </p>
                </div>
              </div>

              <div className="mt-5 space-y-2 text-xs">
                <div className="flex justify-between rounded-xl bg-[#F6F7FC] px-3.5 py-2.5">
                  <span className="font-semibold text-[#525573]">Difficulty Points</span>
                  <span className="font-extrabold">+{breakdownStudent.difficultyPoints}</span>
                </div>
                <div className="flex justify-between rounded-xl bg-[#F6F7FC] px-3.5 py-2.5">
                  <span className="font-semibold text-[#525573]">Daily Login Points</span>
                  <span className="font-extrabold text-[#1E8E68]">
                    +{breakdownStudent.loginPoints}
                  </span>
                </div>
                <div className="flex justify-between rounded-xl bg-[#F6F7FC] px-3.5 py-2.5">
                  <span className="font-semibold text-[#525573]">Time Bonuses</span>
                  <span className="font-extrabold text-[#2F84D6]">
                    +{breakdownStudent.timeBonusPoints}
                  </span>
                </div>
                <div className="flex justify-between rounded-xl bg-[#F6F7FC] px-3.5 py-2.5">
                  <span className="font-semibold text-[#525573]">Streak Milestones</span>
                  <span className="font-extrabold text-[#A26E00]">
                    +{breakdownStudent.streakBonus}
                  </span>
                </div>
                <div className="flex justify-between rounded-xl bg-[#F6F7FC] px-3.5 py-2.5">
                  <span className="font-semibold text-[#525573]">Manual Adjustments</span>
                  <span className="font-extrabold text-[#5741C8]">
                    {breakdownStudent.manualAdjustmentPoints >= 0
                      ? `+${breakdownStudent.manualAdjustmentPoints}`
                      : breakdownStudent.manualAdjustmentPoints}
                  </span>
                </div>
                <div className="flex justify-between rounded-xl border border-[#D6CBFF] bg-[#EEE9FF]/75 px-3.5 py-3">
                  <span className="flex items-center gap-1.5 font-extrabold text-[#5741C8]">
                    <Sparkles className="h-4 w-4" /> Total Points
                  </span>
                  <span className="text-base font-extrabold text-[#5741C8]">
                    {breakdownStudent.points} pts
                  </span>
                </div>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
