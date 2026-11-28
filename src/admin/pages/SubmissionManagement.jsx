import { AnimatePresence, motion } from 'framer-motion';
import {
  CheckCircle2,
  Clock,
  ExternalLink,
  Search,
  Sparkles,
  X,
  XCircle,
} from 'lucide-react';
import { useMemo, useState } from 'react';
import { toast } from 'sonner';
import { DifficultyBadge, StatusBadge } from '../../components/common/StatusBadge';
import { SUBMISSION_STATUS } from '../../utils/calendarStatus';
import { formatISTTimeString, getISTDayEndMs, splitDuration } from '../../utils/dates';
import { hasPermission, PERMISSIONS } from '../../utils/permissions';
import { useAdminAuth } from '../auth/AdminAuthContext';
import { useAdminData } from '../context/AdminDataContext';

export default function SubmissionManagement() {
  const { adminUser } = useAdminAuth();
  const { currentCompDay, submissions, students, settings, reviewSubmission } = useAdminData();

  const [statusFilter, setStatusFilter] = useState('all');
  const [dayFilter, setDayFilter] = useState('all');
  const [diffFilter, setDiffFilter] = useState('all');
  const [search, setSearch] = useState('');
  const [selectedSub, setSelectedSub] = useState(null);
  const [rejectReason, setRejectReason] = useState('');
  const [overrideOutOfWindow, setOverrideOutOfWindow] = useState(false);
  const [overrideReason, setOverrideReason] = useState('');

  const canOverrideOutOfWindow = hasPermission(
    adminUser,
    PERMISSIONS.OVERRIDE_PUBLISHED_PROBLEM,
    settings
  );

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return submissions.filter((s) => {
      if (statusFilter === 'today' && s.day !== currentCompDay) return false;
      if (
        statusFilter !== 'all' &&
        statusFilter !== 'today' &&
        s.status !== statusFilter
      ) {
        return false;
      }
      if (dayFilter !== 'all' && s.day !== Number(dayFilter)) return false;
      if (diffFilter !== 'all' && s.difficulty !== diffFilter) return false;
      if (q) {
        const text = `${s.studentName} ${s.regNo} ${s.leetcodeUsername} ${s.problemTitle}`.toLowerCase();
        if (!text.includes(q)) return false;
      }
      return true;
    });
  }, [submissions, statusFilter, dayFilter, diffFilter, search, currentCompDay]);

  const counts = useMemo(
    () => ({
      all: submissions.length,
      pending: submissions.filter((s) => s.status === SUBMISSION_STATUS.PENDING).length,
      accepted: submissions.filter((s) => s.status === SUBMISSION_STATUS.ACCEPTED).length,
      rejected: submissions.filter((s) => s.status === SUBMISSION_STATUS.REJECTED).length,
    }),
    [submissions]
  );

  const selectedStudentStats = useMemo(() => {
    if (!selectedSub) return null;
    return students.find((st) => st.id === selectedSub.studentId) || null;
  }, [selectedSub, students]);

  const handleAccept = async (sub) => {
    const res = await reviewSubmission(sub, {
      decision: SUBMISSION_STATUS.ACCEPTED,
      overrideOutOfWindow: !sub.withinWindow && overrideOutOfWindow,
      overrideReason,
    });
    if (!res.ok) {
      toast.error(res.error);
      return;
    }
    toast.success(`Accepted ${sub.studentName}'s submission! Points calculated automatically.`);
    setOverrideOutOfWindow(false);
    setOverrideReason('');
    setSelectedSub(null);
  };

  const handleReject = async (sub) => {
    const res = await reviewSubmission(sub, {
      decision: SUBMISSION_STATUS.REJECTED,
      rejectionReason: rejectReason,
    });
    if (!res.ok) {
      toast.error(res.error);
      return;
    }
    toast.info(`Rejected ${sub.studentName}'s submission (0 solving points).`);
    setRejectReason('');
    setSelectedSub(null);
  };

  const getTimeMarginLabel = (sub) => {
    const endMs = getISTDayEndMs(2026, 12, sub.day);
    const subMs = new Date(sub.submittedAt).getTime();
    if (subMs > endMs) return 'Out of window (after 11:59:59 PM IST)';
    const rem = splitDuration(endMs - subMs);
    return `${rem.hours}h ${rem.minutes}m ${rem.seconds}s before 11:59:59 PM deadline`;
  };

  return (
    <div className="space-y-6">
      {/* Status Tabs */}
      <div className="flex flex-wrap gap-2">
        {[
          { id: 'all', label: `All (${counts.all})` },
          { id: SUBMISSION_STATUS.PENDING, label: `Pending (${counts.pending})` },
          { id: SUBMISSION_STATUS.ACCEPTED, label: `Accepted (${counts.accepted})` },
          { id: SUBMISSION_STATUS.REJECTED, label: `Rejected (${counts.rejected})` },
          { id: 'today', label: `Today (Day ${currentCompDay})` },
        ].map((tab) => (
          <button
            key={tab.id}
            type="button"
            onClick={() => setStatusFilter(tab.id)}
            className={`rounded-xl border px-3.5 py-2 text-xs font-bold transition ${
              statusFilter === tab.id
                ? 'border-[#7357E8] bg-[#7357E8] text-white shadow-xs'
                : 'border-[#E9E9F2] bg-white text-[#525573] hover:bg-[#F0F1FA]'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Filters */}
      <section className="card-surface rounded-3xl p-5">
        <div className="grid grid-cols-1 gap-3 md:grid-cols-12">
          <div className="relative md:col-span-6">
            <Search className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-[#777B98]" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search student name, reg no, LeetCode handle, or problem..."
              className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] py-2.5 pr-4 pl-10 text-xs outline-none focus:border-[#7357E8] focus:bg-white"
            />
          </div>
          <div className="md:col-span-3">
            <select
              aria-label="Filter by day"
              value={dayFilter}
              onChange={(e) => setDayFilter(e.target.value)}
              className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2.5 text-xs font-bold text-[#252640] outline-none"
            >
              <option value="all">All Competition Days</option>
              {Array.from({ length: 30 }, (_, i) => i + 1).map((d) => (
                <option key={d} value={d}>
                  Day {d}
                </option>
              ))}
            </select>
          </div>
          <div className="md:col-span-3">
            <select
              aria-label="Filter by difficulty"
              value={diffFilter}
              onChange={(e) => setDiffFilter(e.target.value)}
              className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2.5 text-xs font-bold text-[#252640] outline-none"
            >
              <option value="all">All Difficulties</option>
              <option value="Easy">Easy</option>
              <option value="Medium">Medium</option>
              <option value="Hard">Hard</option>
            </select>
          </div>
        </div>
      </section>

      {/* Submissions Table */}
      <section className="card-surface overflow-hidden rounded-3xl">
        {filtered.length === 0 ? (
          <div className="p-12 text-center">
            <p className="text-sm font-bold text-[#252640]">No submissions match current filters</p>
            <p className="mt-1 text-xs text-[#777B98]">
              Adjust filters or wait for new student submissions.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-[#E9E9F2] bg-[#F6F7FC] text-[11px] font-extrabold uppercase tracking-wider text-[#777B98]">
                  <th className="px-4 py-3.5">Student</th>
                  <th className="px-4 py-3.5">LeetCode</th>
                  <th className="px-4 py-3.5">Day / Problem</th>
                  <th className="px-4 py-3.5">Submitted (IST)</th>
                  <th className="px-4 py-3.5">Status</th>
                  <th className="px-4 py-3.5">Points</th>
                  <th className="px-4 py-3.5 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E9E9F2]">
                {filtered.map((sub) => (
                  <tr key={sub.id} className="hover:bg-[#F6F7FC]/75">
                    <td className="px-4 py-3.5">
                      <p className="font-bold text-[#252640]">{sub.studentName}</p>
                      <p className="text-[11px] text-[#777B98]">{sub.regNo}</p>
                    </td>
                    <td className="px-4 py-3.5 font-semibold text-[#5741C8]">
                      @{sub.leetcodeUsername}
                    </td>
                    <td className="px-4 py-3.5">
                      <div className="flex items-center gap-1.5">
                        <span className="font-extrabold text-[#252640]">Day {sub.day}:</span>
                        <span className="font-semibold text-[#525573]">{sub.problemTitle}</span>
                      </div>
                      <div className="mt-1 flex items-center gap-2">
                        <DifficultyBadge difficulty={sub.difficulty} size="sm" />
                        <a
                          href={sub.submissionUrl}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-0.5 text-[11px] font-bold text-[#7357E8] hover:underline"
                        >
                          Submission URL <ExternalLink className="h-3 w-3" />
                        </a>
                      </div>
                    </td>
                    <td className="px-4 py-3.5 whitespace-nowrap">
                      <p className="font-semibold text-[#252640]">
                        {formatISTTimeString(sub.submittedAt)}
                      </p>
                      <p
                        className={`text-[10px] font-bold ${
                          sub.withinWindow ? 'text-[#1E8E68]' : 'text-[#C8433E]'
                        }`}
                      >
                        {sub.withinWindow ? 'Within Day Window' : 'Out of Window'}
                      </p>
                    </td>
                    <td className="px-4 py-3.5">
                      <StatusBadge status={sub.status} size="sm" />
                    </td>
                    <td className="px-4 py-3.5 font-extrabold text-[#5741C8] tabular-nums">
                      {sub.status === SUBMISSION_STATUS.ACCEPTED ? (
                        `+${sub.pointsEarned ?? 0} pts`
                      ) : sub.status === SUBMISSION_STATUS.REJECTED ? (
                        <span className="text-[#C8433E]">0 pts</span>
                      ) : (
                        `(${
                          (sub.expectedDifficultyPoints ?? 0) + (sub.expectedTimeBonus ?? 0)
                        } est)`
                      )}
                    </td>
                    <td className="px-4 py-3.5 text-right">
                      <button
                        type="button"
                        onClick={() => {
                          setSelectedSub(sub);
                          setRejectReason(sub.reviewerNote || '');
                        }}
                        className={`rounded-xl px-3 py-1.5 font-bold transition ${
                          sub.status === SUBMISSION_STATUS.PENDING
                            ? 'btn-primary-gradient text-white shadow-xs'
                            : 'border border-[#E9E9F2] bg-white text-[#252640] hover:bg-[#EEE9FF]/50'
                        }`}
                      >
                        {sub.status === SUBMISSION_STATUS.PENDING ? 'Review' : 'Details'}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Review Drawer / Modal */}
      <AnimatePresence>
        {selectedSub && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 flex items-center justify-center bg-[#252640]/40 p-4 backdrop-blur-xs"
            onClick={() => setSelectedSub(null)}
          >
            <motion.div
              initial={{ opacity: 0, scale: 0.95, y: 12 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              onClick={(e) => e.stopPropagation()}
              className="relative max-h-[92vh] w-full max-w-lg overflow-y-auto rounded-3xl border border-[#E9E9F2] bg-white p-6 shadow-2xl sm:p-7"
            >
              <button
                type="button"
                onClick={() => setSelectedSub(null)}
                className="absolute top-5 right-5 rounded-xl p-1.5 text-[#777B98] hover:bg-[#F0F1FA]"
              >
                <X className="h-5 w-5" />
              </button>

              <div className="flex flex-wrap items-center gap-2 pr-8">
                <StatusBadge status={selectedSub.status} />
                <DifficultyBadge difficulty={selectedSub.difficulty} />
              </div>

              <h3 className="mt-3 text-xl font-extrabold text-[#252640]">
                Day {selectedSub.day}: {selectedSub.problemTitle}
              </h3>
              <p className="mt-0.5 text-xs font-semibold text-[#777B98]">
                {selectedSub.studentName} ({selectedSub.regNo}) • @{selectedSub.leetcodeUsername}
              </p>

              <div className="mt-4 space-y-2 rounded-2xl bg-[#F6F7FC] p-4 text-xs">
                <div className="flex justify-between gap-2">
                  <span className="font-semibold text-[#777B98]">Original Timestamp (IST)</span>
                  <span className="font-bold text-[#252640]">
                    {formatISTTimeString(selectedSub.submittedAt)} IST
                  </span>
                </div>
                <div className="flex justify-between gap-2">
                  <span className="font-semibold text-[#777B98]">Window Margin</span>
                  <span
                    className={`font-bold ${
                      selectedSub.withinWindow ? 'text-[#1E8E68]' : 'text-[#C8433E]'
                    }`}
                  >
                    {getTimeMarginLabel(selectedSub)}
                  </span>
                </div>
                <div className="border-t border-[#E9E9F2] pt-2">
                  <span className="block font-semibold text-[#777B98]">Submitted URL</span>
                  <a
                    href={selectedSub.submissionUrl}
                    target="_blank"
                    rel="noreferrer"
                    className="mt-0.5 inline-flex items-center gap-1 break-all font-bold text-[#7357E8] hover:underline"
                  >
                    {selectedSub.submissionUrl}
                    <ExternalLink className="h-3 w-3 shrink-0" />
                  </a>
                </div>
              </div>

              {/* Automated Scoring Breakdown Preview */}
              <div className="mt-4 rounded-2xl border border-[#D6CBFF] bg-[#EEE9FF]/50 p-4 text-xs">
                <p className="flex items-center gap-1.5 font-extrabold text-[#5741C8]">
                  <Sparkles className="h-4 w-4" /> Automated Scoring Preview (From Original Time)
                </p>
                <div className="mt-2.5 grid grid-cols-3 gap-2 text-center">
                  <div className="rounded-xl bg-white p-2">
                    <p className="text-[10px] font-bold text-[#777B98]">Difficulty</p>
                    <p className="font-extrabold text-[#252640]">
                      +{selectedSub.expectedDifficultyPoints ?? 0}
                    </p>
                  </div>
                  <div className="rounded-xl bg-white p-2">
                    <p className="text-[10px] font-bold text-[#777B98]">Time Bonus</p>
                    <p className="font-extrabold text-[#2F84D6]">
                      +{selectedSub.expectedTimeBonus ?? 0}
                    </p>
                  </div>
                  <div className="rounded-xl bg-white p-2">
                    <p className="text-[10px] font-bold text-[#777B98]">Solve Total</p>
                    <p className="font-extrabold text-[#1E8E68]">
                      +
                      {selectedSub.expectedSolveTotal ??
                        (selectedSub.expectedDifficultyPoints ?? 0) +
                          (selectedSub.expectedTimeBonus ?? 0)}
                    </p>
                  </div>
                </div>
                {selectedStudentStats && (
                  <p className="mt-2 text-[11px] font-semibold text-[#525573]">
                    Student current streak: {selectedStudentStats.currentStreak} days •{' '}
                    Current score: {selectedStudentStats.points} pts
                  </p>
                )}
              </div>

              {selectedSub.status === SUBMISSION_STATUS.PENDING ? (
                <div className="mt-5 space-y-3">
                  <div>
                    <label
                      htmlFor="admin-reject-reason"
                      className="mb-1 block text-xs font-bold text-[#252640]"
                    >
                      Rejection Reason (required only if rejecting)
                    </label>
                    <input
                      id="admin-reject-reason"
                      type="text"
                      value={rejectReason}
                      onChange={(e) => setRejectReason(e.target.value)}
                      placeholder="e.g. Submission verdict was Wrong Answer or wrong problem"
                      className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 text-xs outline-none focus:border-[#7357E8] focus:bg-white"
                    />
                  </div>
                  {!selectedSub.withinWindow && (
                    <div className="rounded-2xl border border-[#FFC7C4] bg-[#FFEBE9] p-3.5 text-xs text-[#9F332F]">
                      <p className="font-extrabold text-[#C8433E]">
                        Out-of-Window Submission Detected
                      </p>
                      <p className="mt-0.5">
                        Normal acceptance is disabled because this timestamp falls outside the
                        12:00 AM – 11:59:59 PM IST competition day.
                      </p>
                      {canOverrideOutOfWindow && (
                        <div className="mt-2.5 space-y-2 border-t border-[#FFC7C4] pt-2.5">
                          <label className="flex items-center gap-2 font-bold text-[#C8433E]">
                            <input
                              type="checkbox"
                              checked={overrideOutOfWindow}
                              onChange={(e) => setOverrideOutOfWindow(e.target.checked)}
                              className="accent-[#C8433E]"
                            />
                            Enable Super Admin Exceptional Override
                          </label>
                          {overrideOutOfWindow && (
                            <input
                              type="text"
                              value={overrideReason}
                              onChange={(e) => setOverrideReason(e.target.value)}
                              placeholder="Mandatory override justification (logged to Audit Trail)..."
                              className="w-full rounded-xl border border-[#FFC7C4] bg-white px-3 py-2 text-xs outline-none focus:border-[#C8433E]"
                            />
                          )}
                        </div>
                      )}
                    </div>
                  )}

                  <div className="flex flex-wrap gap-2.5">
                    <button
                      type="button"
                      disabled={!selectedSub.withinWindow && !overrideOutOfWindow}
                      onClick={() => handleAccept(selectedSub)}
                      className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl bg-[#45CDA0] px-4 py-2.5 text-xs font-extrabold text-white shadow-sm transition hover:brightness-95 disabled:cursor-not-allowed disabled:opacity-45"
                    >
                      <CheckCircle2 className="h-4 w-4" />
                      {!selectedSub.withinWindow && overrideOutOfWindow
                        ? 'Override & Accept'
                        : 'Accept & Auto-Score'}
                    </button>
                    <button
                      type="button"
                      onClick={() => handleReject(selectedSub)}
                      className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl bg-[#FF8B86] px-4 py-2.5 text-xs font-extrabold text-white shadow-sm hover:brightness-95"
                    >
                      <XCircle className="h-4 w-4" />
                      Reject Submission
                    </button>
                  </div>
                </div>
              ) : (
                <div className="mt-4 rounded-2xl border border-[#E9E9F2] bg-white p-3.5 text-xs">
                  <p className="flex items-center gap-1.5 font-bold text-[#252640]">
                    <Clock className="h-4 w-4 text-[#7357E8]" />
                    Reviewed by {selectedSub.reviewedBy || 'Club Admin'}
                  </p>
                  {selectedSub.reviewerNote && (
                    <p className="mt-1 text-[#525573]">Note: {selectedSub.reviewerNote}</p>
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
