import { AnimatePresence, motion } from 'framer-motion';
import {
  Ban,
  CheckCircle2,
  Flame,
  Search,
  ShieldCheck,
  UserCheck,
  X,
} from 'lucide-react';
import { useMemo, useState } from 'react';
import { toast } from 'sonner';
import { StudentAvatar } from '../../components/common/StudentAvatar';
import { DEPARTMENTS } from '../../constants/departments';
import { formatISTTimeString } from '../../utils/dates';
import { hasPermission, PERMISSIONS } from '../../utils/permissions';
import { useAdminAuth } from '../auth/AdminAuthContext';
import { useAdminData } from '../context/AdminDataContext';

const PAGE_SIZE = 20;

export default function StudentManagement() {
  const { adminUser } = useAdminAuth();
  const { students, settings, currentCompDay, totalDays, toggleStudentStatus } = useAdminData();

  const [search, setSearch] = useState('');
  const [deptFilter, setDeptFilter] = useState('All');
  const [yearFilter, setYearFilter] = useState('All');
  const [statusFilter, setStatusFilter] = useState('All');
  const [sortBy, setSortBy] = useState('rank');
  const [page, setPage] = useState(1);
  const [selectedStudentId, setSelectedStudentId] = useState(null);
  const [statusReason, setStatusReason] = useState('');
  const [confirmToggle, setConfirmToggle] = useState(false);

  const canManageStatus = hasPermission(adminUser, PERMISSIONS.MANAGE_STUDENT_STATUS, settings);

  const departments = useMemo(() => {
    const extra = students
      .map((s) => s.department)
      .filter((d) => d && !DEPARTMENTS.includes(d));
    return ['All', ...DEPARTMENTS, ...Array.from(new Set(extra)).sort()];
  }, [students]);
  const years = ['All', 'First Year', 'Second Year', 'Third Year', 'Final Year'];

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    const list = students.filter((s) => {
      if (deptFilter !== 'All' && s.department !== deptFilter) return false;
      if (yearFilter !== 'All' && s.year !== yearFilter) return false;
      if (statusFilter !== 'All' && s.accountStatus !== statusFilter) return false;
      if (q) {
        const text = `${s.name} ${s.regNo} ${s.leetcodeUsername} ${s.email}`.toLowerCase();
        if (!text.includes(q)) return false;
      }
      return true;
    });

    list.sort((a, b) => {
      if (sortBy === 'rank') return a.rank - b.rank;
      if (sortBy === 'points') return b.points - a.points;
      if (sortBy === 'solved') return b.solvedCount - a.solvedCount;
      return 0;
    });
    return list;
  }, [students, search, deptFilter, yearFilter, statusFilter, sortBy]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const rows = filtered.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE);

  const selectedStudent = useMemo(
    () => students.find((s) => s.id === selectedStudentId) || null,
    [students, selectedStudentId]
  );

  const handleStatusChange = async () => {
    if (!selectedStudent) return;
    const nextStatus = selectedStudent.accountStatus === 'suspended' ? 'active' : 'suspended';
    const res = await toggleStudentStatus(selectedStudent, nextStatus, statusReason);
    if (!res.ok) {
      toast.error(res.error);
      return;
    }
    toast.success(`Updated ${selectedStudent.name} status to ${nextStatus}.`);
    setStatusReason('');
    setConfirmToggle(false);
  };

  return (
    <div className="space-y-6">
      {/* Search & Filter Bar */}
      <section className="card-surface rounded-3xl p-5">
        <div className="grid grid-cols-1 gap-3 md:grid-cols-12">
          <div className="relative md:col-span-4">
            <Search className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-[#777B98]" />
            <input
              type="text"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              placeholder="Search name, reg no, LeetCode handle..."
              className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] py-2.5 pr-4 pl-10 text-xs outline-none focus:border-[#7357E8] focus:bg-white"
            />
          </div>
          <div className="md:col-span-3">
            <select
              aria-label="Filter by department"
              value={deptFilter}
              onChange={(e) => {
                setDeptFilter(e.target.value);
                setPage(1);
              }}
              className="w-full max-w-full truncate rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2.5 text-xs font-bold outline-none"
            >
              {departments.map((d) => (
                <option key={d} value={d}>
                  {d === 'All' ? 'All Departments' : d}
                </option>
              ))}
            </select>
          </div>
          <div className="md:col-span-2">
            <select
              aria-label="Filter by year"
              value={yearFilter}
              onChange={(e) => {
                setYearFilter(e.target.value);
                setPage(1);
              }}
              className="w-full max-w-full truncate rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2.5 text-xs font-bold outline-none"
            >
              {years.map((y) => (
                <option key={y} value={y}>
                  {y === 'All' ? 'All Years' : y}
                </option>
              ))}
            </select>
          </div>
          <div className="md:col-span-1">
            <select
              aria-label="Filter by status"
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value);
                setPage(1);
              }}
              className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-2.5 py-2.5 text-xs font-bold outline-none"
            >
              <option value="All">Status</option>
              <option value="active">Active</option>
              <option value="suspended">Suspended</option>
            </select>
          </div>
          <div className="md:col-span-2">
            <select
              aria-label="Sort students"
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value)}
              className="w-full max-w-full truncate rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2.5 text-xs font-bold outline-none"
            >
              <option value="rank">Sort: Rank</option>
              <option value="points">Sort: Points</option>
              <option value="solved">Sort: Solved</option>
            </select>
          </div>
        </div>
      </section>

      {/* Students Table */}
      <section className="card-surface overflow-hidden rounded-3xl">
        <div className="border-b border-[#E9E9F2] px-5 py-4">
          <h2 className="text-base font-extrabold text-[#252640]">
            Registered Students ({filtered.length})
          </h2>
          <p className="text-xs text-[#777B98]">
            Click any row to inspect competition performance, participation history, and score breakdown
          </p>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-[#E9E9F2] bg-[#F6F7FC] text-[11px] font-extrabold uppercase tracking-wider text-[#777B98]">
                <th className="px-4 py-3.5">Student</th>
                <th className="px-4 py-3.5">Reg No</th>
                <th className="px-4 py-3.5">Dept &amp; Year</th>
                <th className="px-4 py-3.5">LeetCode</th>
                <th className="px-4 py-3.5">Rank</th>
                <th className="px-4 py-3.5">Points</th>
                <th className="px-4 py-3.5">Solved</th>
                <th className="px-4 py-3.5">Streak</th>
                <th className="px-4 py-3.5">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E9E9F2]">
              {rows.map((stu) => (
                <tr
                  key={stu.id}
                  onClick={() => {
                    setSelectedStudentId(stu.id);
                    setConfirmToggle(false);
                    setStatusReason('');
                  }}
                  className="cursor-pointer transition hover:bg-[#EEE9FF]/35"
                >
                  <td className="px-4 py-3.5">
                    <div className="flex items-center gap-2.5">
                      <StudentAvatar name={stu.name} color={stu.avatarColor} size="sm" />
                      <div>
                        <p className="font-bold text-[#252640]">{stu.name}</p>
                        <p className="text-[11px] text-[#777B98]">{stu.email}</p>
                      </div>
                    </div>
                  </td>
                  <td className="px-4 py-3.5 font-bold text-[#525573]">{stu.regNo}</td>
                  <td className="px-4 py-3.5">
                    <p className="font-semibold text-[#252640]">{stu.department}</p>
                    <p className="text-[11px] text-[#777B98]">{stu.year}</p>
                  </td>
                  <td className="px-4 py-3.5 font-semibold text-[#7357E8]">
                    @{stu.leetcodeUsername}
                  </td>
                  <td className="px-4 py-3.5 font-extrabold text-[#252640] tabular-nums">
                    #{stu.rank}
                  </td>
                  <td className="px-4 py-3.5 font-extrabold text-[#5741C8] tabular-nums">
                    {stu.points}
                  </td>
                  <td className="px-4 py-3.5 font-bold text-[#1E8E68] tabular-nums">
                    {stu.solvedCount}/{totalDays}
                  </td>
                  <td className="px-4 py-3.5">
                    <span className="inline-flex items-center gap-1 rounded-full bg-[#FFF5D9] px-2 py-0.5 text-[11px] font-bold text-[#A26E00]">
                      <Flame className="h-3 w-3" /> {stu.currentStreak}d
                    </span>
                  </td>
                  <td className="px-4 py-3.5">
                    <span
                      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-bold capitalize ${
                        stu.accountStatus === 'suspended'
                          ? 'border-[#FFC7C4] bg-[#FFEBE9] text-[#C8433E]'
                          : 'border-[#B9EBD7] bg-[#E5F8F0] text-[#1E8E68]'
                      }`}
                    >
                      {stu.accountStatus}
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
          <div className="flex items-center gap-2">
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

      {/* Student Detail Modal */}
      <AnimatePresence>
        {selectedStudent && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 flex items-center justify-center bg-[#252640]/40 p-4 backdrop-blur-xs"
            onClick={() => setSelectedStudentId(null)}
          >
            <motion.div
              initial={{ opacity: 0, scale: 0.95, y: 12 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              onClick={(e) => e.stopPropagation()}
              className="relative max-h-[92vh] w-full max-w-2xl overflow-y-auto rounded-3xl border border-[#E9E9F2] bg-white p-6 shadow-2xl sm:p-7"
            >
              <button
                type="button"
                onClick={() => setSelectedStudentId(null)}
                className="absolute top-5 right-5 rounded-xl p-1.5 text-[#777B98] hover:bg-[#F0F1FA]"
              >
                <X className="h-5 w-5" />
              </button>

              <div className="flex items-center gap-4">
                <StudentAvatar
                  name={selectedStudent.name}
                  color={selectedStudent.avatarColor}
                  size="lg"
                />
                <div>
                  <h3 className="text-xl font-extrabold text-[#252640]">{selectedStudent.name}</h3>
                  <p className="text-xs font-semibold text-[#777B98]">
                    {selectedStudent.regNo} • {selectedStudent.department} • {selectedStudent.year}
                  </p>
                  <p className="mt-0.5 text-xs text-[#7357E8]">
                    {selectedStudent.email} • @{selectedStudent.leetcodeUsername} • Registered{' '}
                    {formatISTTimeString(selectedStudent.registeredAt)}
                  </p>
                </div>
              </div>

              {/* Performance Grid */}
              <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4 text-xs">
                <div className="rounded-2xl bg-[#EEE9FF]/65 p-3">
                  <p className="font-bold text-[#5741C8]">Total Points</p>
                  <p className="mt-1 text-xl font-extrabold text-[#252640]">
                    {selectedStudent.points}
                  </p>
                </div>
                <div className="rounded-2xl bg-[#E8F4FE]/80 p-3">
                  <p className="font-bold text-[#2F84D6]">Current Rank</p>
                  <p className="mt-1 text-xl font-extrabold text-[#252640]">
                    #{selectedStudent.rank}
                  </p>
                </div>
                <div className="rounded-2xl bg-[#E5F8F0]/80 p-3">
                  <p className="font-bold text-[#1E8E68]">Solved / Missed</p>
                  <p className="mt-1 text-xl font-extrabold text-[#252640]">
                    {selectedStudent.solvedCount} / {selectedStudent.missedCount}
                  </p>
                </div>
                <div className="rounded-2xl bg-[#FFF5D9]/85 p-3">
                  <p className="font-bold text-[#A26E00]">Streak / Best</p>
                  <p className="mt-1 text-xl font-extrabold text-[#252640]">
                    {selectedStudent.currentStreak}d / {selectedStudent.longestStreak}d
                  </p>
                </div>
              </div>

              {/* Points Breakdown (Read-Only Calculated) */}
              <div className="mt-5 rounded-2xl border border-[#E9E9F2] bg-[#F6F7FC] p-4 text-xs">
                <p className="font-extrabold text-[#252640]">
                  Calculated Points Breakdown (Read-Only)
                </p>
                <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-5">
                  <div className="rounded-xl bg-white p-2.5">
                    <span className="text-[10px] font-bold text-[#777B98]">Difficulty</span>
                    <p className="font-extrabold text-[#252640]">
                      +{selectedStudent.difficultyPoints}
                    </p>
                  </div>
                  <div className="rounded-xl bg-white p-2.5">
                    <span className="text-[10px] font-bold text-[#777B98]">Login</span>
                    <p className="font-extrabold text-[#1E8E68]">
                      +{selectedStudent.loginPoints}
                    </p>
                  </div>
                  <div className="rounded-xl bg-white p-2.5">
                    <span className="text-[10px] font-bold text-[#777B98]">Time Bonus</span>
                    <p className="font-extrabold text-[#2F84D6]">
                      +{selectedStudent.timeBonusPoints}
                    </p>
                  </div>
                  <div className="rounded-xl bg-white p-2.5">
                    <span className="text-[10px] font-bold text-[#777B98]">Streaks</span>
                    <p className="font-extrabold text-[#A26E00]">
                      +{selectedStudent.streakBonus}
                    </p>
                  </div>
                  <div className="rounded-xl bg-white p-2.5">
                    <span className="text-[10px] font-bold text-[#777B98]">Adjustments</span>
                    <p className="font-extrabold text-[#5741C8]">
                      {selectedStudent.manualAdjustmentPoints >= 0
                        ? `+${selectedStudent.manualAdjustmentPoints}`
                        : selectedStudent.manualAdjustmentPoints}
                    </p>
                  </div>
                </div>
              </div>

              {/* Participation History Strip */}
              <div className="mt-5">
                <p className="text-xs font-extrabold text-[#252640]">
                  Participation History (Days 1–{Math.min(Math.max(currentCompDay, 1), totalDays)})
                </p>
                {selectedStudent.dailyLedger?.length > 0 ? (
                  <div className="mt-2.5 grid max-h-40 grid-cols-2 gap-2 overflow-y-auto sm:grid-cols-3 text-[11px]">
                    {selectedStudent.dailyLedger.map((d) => (
                      <div
                        key={d.day}
                        className={`rounded-xl border px-3 py-2 ${
                          d.status === 'accepted'
                            ? 'border-[#B9EBD7] bg-[#E5F8F0]/60 text-[#1E8E68]'
                            : d.status === 'pending'
                            ? 'border-[#FDE29B] bg-[#FFF5D9]/60 text-[#A26E00]'
                            : 'border-[#FFC7C4] bg-[#FFEBE9]/60 text-[#C8433E]'
                        }`}
                      >
                        <p className="font-extrabold">
                          Day {d.day}: {d.status}
                        </p>
                        <p className="truncate font-medium">
                          {d.problemTitle} (+{d.dayTotal} pts)
                        </p>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="mt-2 rounded-xl bg-[#F6F7FC] p-3 text-xs text-[#777B98]">
                    Summary totals: {selectedStudent.acceptedCount} accepted •{' '}
                    {selectedStudent.missedCount} missed • {selectedStudent.pendingCount} pending •{' '}
                    {selectedStudent.rejectedCount} rejected.
                  </p>
                )}
              </div>

              {/* Account Status Control */}
              {canManageStatus && (
                <div className="mt-5 border-t border-[#E9E9F2] pt-4 text-xs">
                  {!confirmToggle ? (
                    <button
                      type="button"
                      onClick={() => setConfirmToggle(true)}
                      className={`inline-flex items-center gap-1.5 rounded-xl border px-4 py-2 font-bold ${
                        selectedStudent.accountStatus === 'suspended'
                          ? 'border-[#B9EBD7] bg-[#E5F8F0] text-[#1E8E68]'
                          : 'border-[#FFC7C4] bg-[#FFEBE9] text-[#C8433E]'
                      }`}
                    >
                      {selectedStudent.accountStatus === 'suspended' ? (
                        <>
                          <UserCheck className="h-4 w-4" /> Reactivate Account
                        </>
                      ) : (
                        <>
                          <Ban className="h-4 w-4" /> Suspend Student Account
                        </>
                      )}
                    </button>
                  ) : (
                    <div className="space-y-2.5 rounded-2xl border border-[#E9E9F2] bg-[#F6F7FC] p-3.5">
                      <p className="flex items-center gap-1.5 font-extrabold text-[#252640]">
                        <ShieldCheck className="h-4 w-4 text-[#7357E8]" />
                        Confirm Account Status Update (Logged to Audit Trail)
                      </p>
                      <input
                        type="text"
                        value={statusReason}
                        onChange={(e) => setStatusReason(e.target.value)}
                        placeholder="Mandatory reason for account status change..."
                        className="w-full rounded-xl border border-[#E9E9F2] bg-white px-3 py-2 outline-none focus:border-[#7357E8]"
                      />
                      <div className="flex gap-2">
                        <button
                          type="button"
                          onClick={handleStatusChange}
                          className="inline-flex items-center gap-1 rounded-xl bg-[#7357E8] px-4 py-2 font-bold text-white"
                        >
                          <CheckCircle2 className="h-3.5 w-3.5" /> Confirm
                        </button>
                        <button
                          type="button"
                          onClick={() => setConfirmToggle(false)}
                          className="rounded-xl border border-[#E9E9F2] bg-white px-4 py-2 font-bold text-[#525573]"
                        >
                          Cancel
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              )}
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
