import { AnimatePresence, motion } from 'framer-motion';
import {
  Check,
  CheckCircle2,
  ChevronDown,
  Clock,
  Code2,
  Copy,
  ExternalLink,
  History,
  RotateCcw,
  Search,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  X,
  XCircle,
} from 'lucide-react';
import { useMemo, useState } from 'react';
import { toast } from 'sonner';
import { DifficultyBadge, StatusBadge } from '../../components/common/StatusBadge';
import {
  ADMIN_VERIFICATION_RULES,
  CODING_TIME_BONUS_RULES,
  formatDurationClock,
  formatProctoringEventLabel,
  getLanguageMeta,
  SUPPORTED_LANGUAGES,
} from '../../utils/arenaConstants';
import { SUBMISSION_STATUS } from '../../utils/calendarStatus';
import { formatISTTimeString, getISTDayEndMs, splitDuration } from '../../utils/dates';
import { hasPermission, PERMISSIONS } from '../../utils/permissions';
import { useAdminAuth } from '../auth/AdminAuthContext';
import { useAdminData } from '../context/AdminDataContext';

async function copySourceToClipboard(text) {
  if (!text) return false;
  try {
    if (navigator?.clipboard?.writeText) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch {
    // Fallback below
  }
  try {
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.setAttribute('readonly', '');
    ta.style.position = 'fixed';
    ta.style.left = '-9999px';
    document.body.appendChild(ta);
    ta.select();
    const ok = document.execCommand('copy');
    document.body.removeChild(ta);
    return ok;
  } catch {
    return false;
  }
}

export default function SubmissionManagement() {
  const { adminUser } = useAdminAuth();
  const {
    currentCompDay,
    submissions,
    students,
    settings,
    reviewSubmission,
    undoAcceptSubmission,
    fetchAdminSubmissionDetail,
    fetchAdminSubmissionHistory,
  } = useAdminData();

  const [statusFilter, setStatusFilter] = useState('all');
  const [dayFilter, setDayFilter] = useState('all');
  const [diffFilter, setDiffFilter] = useState('all');
  const [langFilter, setLangFilter] = useState('all');
  const [search, setSearch] = useState('');
  const [selectedSub, setSelectedSub] = useState(null);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [historyItems, setHistoryItems] = useState([]);
  const [expandedHistoryId, setExpandedHistoryId] = useState(null);
  const [copiedId, setCopiedId] = useState(null);
  const [undoConfirmOpen, setUndoConfirmOpen] = useState(false);
  const [undoSubmitting, setUndoSubmitting] = useState(false);
  const [rejectReason, setRejectReason] = useState('');
  const [overrideOutOfWindow, setOverrideOutOfWindow] = useState(false);
  const [overrideReason, setOverrideReason] = useState('');
  const [showAdminGuide, setShowAdminGuide] = useState(false);

  const canReview = hasPermission(
    adminUser,
    PERMISSIONS.REVIEW_SUBMISSIONS,
    settings
  );
  const canOverrideOutOfWindow = hasPermission(
    adminUser,
    PERMISSIONS.OVERRIDE_PUBLISHED_PROBLEM,
    settings
  );

  const activeQueueSubmissions = useMemo(() => {
    return submissions.filter(
      (s) => s.isLatest !== false && s.status !== SUBMISSION_STATUS.SUPERSEDED
    );
  }, [submissions]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return activeQueueSubmissions.filter((s) => {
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
      if (langFilter !== 'all') {
        if (langFilter === 'leetcode_url' && s.submissionMode !== 'leetcode_url') return false;
        if (
          langFilter !== 'leetcode_url' &&
          (s.programmingLanguage || '').toLowerCase() !== langFilter
        ) {
          return false;
        }
      }
      if (q) {
        const text = `${s.id} ${s.studentName} ${s.regNo} ${s.leetcodeUsername} ${s.problemTitle} ${s.programmingLanguage || ''}`.toLowerCase();
        if (!text.includes(q)) return false;
      }
      return true;
    });
  }, [activeQueueSubmissions, statusFilter, dayFilter, diffFilter, langFilter, search, currentCompDay]);

  const counts = useMemo(
    () => ({
      all: activeQueueSubmissions.length,
      pending: activeQueueSubmissions.filter((s) => s.status === SUBMISSION_STATUS.PENDING).length,
      accepted: activeQueueSubmissions.filter((s) => s.status === SUBMISSION_STATUS.ACCEPTED).length,
      rejected: activeQueueSubmissions.filter((s) => s.status === SUBMISSION_STATUS.REJECTED).length,
    }),
    [activeQueueSubmissions]
  );

  const selectedStudentStats = useMemo(() => {
    if (!selectedSub) return null;
    return students.find((st) => st.id === selectedSub.studentId) || null;
  }, [selectedSub, students]);

  const openSubmissionModal = async (sub) => {
    setSelectedSub(sub);
    setRejectReason(sub.reviewerNote || sub.rejectionReason || '');
    setCopiedId(null);
    setHistoryOpen(false);
    setHistoryItems([]);
    setExpandedHistoryId(null);
    setLoadingDetail(true);
    const res = await fetchAdminSubmissionDetail(sub.id);
    setLoadingDetail(false);
    if (res.ok && res.submission) {
      setSelectedSub(res.submission);
    }
  };

  const handleToggleHistory = async () => {
    if (!selectedSub) return;
    if (historyOpen) {
      setHistoryOpen(false);
      return;
    }
    setHistoryOpen(true);
    setHistoryLoading(true);
    const res = await fetchAdminSubmissionHistory(selectedSub.id);
    setHistoryLoading(false);
    if (res.ok) {
      setHistoryItems(res.history || []);
    } else {
      toast.error(res.error || 'Unable to load submission version history.');
    }
  };

  const handleCopyCode = async (sub) => {
    const ok = await copySourceToClipboard(sub?.sourceCode || '');
    if (!ok) {
      toast.error('Clipboard copy blocked by browser. Select and copy manually from the code viewer.');
      return;
    }
    setCopiedId(sub.id);
    toast.success('Complete code copied! Paste into LeetCode to evaluate.');
    setTimeout(() => setCopiedId((prev) => (prev === sub.id ? null : prev)), 2500);
  };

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
    setSelectedSub(null); setUndoConfirmOpen(false);;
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
    toast.info(
      `Rejected ${sub.studentName}'s submission (0 points; does not consume a student exit attempt).`
    );
    setRejectReason('');
    setSelectedSub(null); setUndoConfirmOpen(false);;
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
      {/* Collapsible Admin Verification & Active-Time Bonus Guide */}
      <section className="card-surface overflow-hidden rounded-3xl">
        <button
          type="button"
          onClick={() => setShowAdminGuide((prev) => !prev)}
          className="flex w-full items-center justify-between gap-3 px-5 py-3.5 text-left transition hover:bg-[#F6F7FC]/75"
        >
          <div className="flex items-center gap-2.5 text-xs">
            <ShieldCheck className="h-4.5 w-4.5 text-[#7357E8]" />
            <span className="font-extrabold text-[#252640]">
              Admin Manual Verification Rules &amp; Active-Time Bonus Guide
            </span>
            <span className="hidden rounded-full bg-[#EEE9FF] px-2.5 py-0.5 text-[10px] font-bold text-[#5741C8] sm:inline-block">
              Review wait time excluded from bonus
            </span>
          </div>
          <ChevronDown
            className={`h-4 w-4 text-[#777B98] transition-transform ${
              showAdminGuide ? 'rotate-180 text-[#7357E8]' : ''
            }`}
          />
        </button>
        {showAdminGuide && (
          <div className="grid grid-cols-1 gap-4 border-t border-[#E9E9F2] bg-[#F6F7FC]/70 p-5 text-xs lg:grid-cols-2">
            <div>
              <p className="font-extrabold text-[#252640]">Manual LeetCode Verification Rules</p>
              <ol className="mt-2 space-y-1.5 text-[#525573]">
                {ADMIN_VERIFICATION_RULES.map((rule, idx) => (
                  <li key={idx}>
                    <strong className="text-[#5741C8]">{idx + 1}.</strong> {rule}
                  </li>
                ))}
              </ol>
            </div>
            <div>
              <p className="font-extrabold text-[#252640]">Coding Active-Time Bonus Policy</p>
              <ul className="mt-2 space-y-1.5 text-[#525573]">
                {CODING_TIME_BONUS_RULES.map((rule, idx) => (
                  <li key={idx}>
                    <strong className="text-[#1E8E68]">•</strong> {rule}
                  </li>
                ))}
              </ul>
            </div>
          </div>
        )}
      </section>

      {/* Status Tabs */}
      <div className="flex flex-wrap gap-2">
        {[
          { id: 'all', label: `All (${counts.all})` },
          { id: SUBMISSION_STATUS.PENDING, label: `Pending Review (${counts.pending})` },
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
          <div className="relative md:col-span-5">
            <Search className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-[#777B98]" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search student, reg no, ID, language, or problem..."
              className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] py-2.5 pr-4 pl-10 text-xs outline-none focus:border-[#7357E8] focus:bg-white"
            />
          </div>
          <div className="md:col-span-2">
            <select
              aria-label="Filter by programming language"
              value={langFilter}
              onChange={(e) => setLangFilter(e.target.value)}
              className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2.5 text-xs font-bold text-[#252640] outline-none"
            >
              <option value="all">All Languages</option>
              {SUPPORTED_LANGUAGES.map((l) => (
                <option key={l.id} value={l.id}>
                  {l.label}
                </option>
              ))}
              <option value="leetcode_url">Legacy LeetCode URL</option>
            </select>
          </div>
          <div className="md:col-span-3">
            <select
              aria-label="Filter by day"
              value={dayFilter}
              onChange={(e) => setDayFilter(e.target.value)}
              className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2.5 text-xs font-bold text-[#252640] outline-none"
            >
              <option value="all">All Competition Days</option>
              {Array.from({ length: settings?.totalDays || 30 }, (_, i) => i + 1).map((d) => (
                <option key={d} value={d}>
                  Day {d}
                </option>
              ))}
            </select>
          </div>
          <div className="md:col-span-2">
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
              Adjust filters or wait for new Coding Arena submissions.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-[#E9E9F2] bg-[#F6F7FC] text-[11px] font-extrabold uppercase tracking-wider text-[#777B98]">
                  <th className="px-4 py-3.5">Student</th>
                  <th className="px-4 py-3.5">Language / Attempt</th>
                  <th className="px-4 py-3.5">Day / Problem</th>
                  <th className="px-4 py-3.5">Submitted (IST)</th>
                  <th className="px-4 py-3.5">Status</th>
                  <th className="px-4 py-3.5">Points</th>
                  <th className="px-4 py-3.5 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E9E9F2]">
                {filtered.map((sub) => {
                  const isArena = sub.submissionMode === 'coding_arena';
                  const langLabel = sub.programmingLanguage
                    ? getLanguageMeta(sub.programmingLanguage).label
                    : 'LeetCode URL';
                  return (
                    <tr key={sub.id} className="hover:bg-[#F6F7FC]/75">
                      <td className="px-4 py-3.5">
                        <p className="font-bold text-[#252640]">{sub.studentName}</p>
                        <p className="text-[11px] text-[#777B98]">{sub.regNo}</p>
                      </td>
                      <td className="px-4 py-3.5">
                        <span className="inline-flex items-center gap-1 rounded-lg bg-[#EEE9FF] px-2.5 py-0.5 text-[11px] font-extrabold text-[#5741C8]">
                          <Code2 className="h-3 w-3" />
                          {langLabel}
                        </span>
                        <p className="mt-1 text-[11px] font-semibold text-[#777B98]">
                          {isArena
                            ? `v${sub.attemptNumber}${sub.versionCount > 1 ? ` of ${sub.versionCount}` : ''} (Latest) • Exits: ${sub.studentExitsUsed}/5`
                            : `v${sub.attemptNumber}${sub.versionCount > 1 ? ` of ${sub.versionCount}` : ''} (Latest) • @${sub.leetcodeUsername}`}
                        </p>
                      </td>
                      <td className="px-4 py-3.5">
                        <div className="flex items-center gap-1.5">
                          <span className="font-extrabold text-[#252640]">Day {sub.day}:</span>
                          <span className="font-semibold text-[#525573]">{sub.problemTitle}</span>
                        </div>
                        <div className="mt-1 flex flex-wrap items-center gap-2">
                          <DifficultyBadge difficulty={sub.difficulty} size="sm" />
                          <span className="font-mono text-[10px] text-[#777B98]">
                            #{sub.id.slice(0, 8)}
                          </span>
                          {!isArena && sub.submissionUrl && (
                            <a
                              href={sub.submissionUrl}
                              target="_blank"
                              rel="noreferrer"
                              className="inline-flex items-center gap-0.5 text-[11px] font-bold text-[#7357E8] hover:underline"
                            >
                              URL <ExternalLink className="h-3 w-3" />
                            </a>
                          )}
                        </div>
                      </td>
                      <td className="px-4 py-3.5 whitespace-nowrap">
                        <p className="font-semibold text-[#252640]">
                          {formatISTTimeString(sub.submittedAt)}
                        </p>
                        <p className="text-[10px] font-bold text-[#777B98]">
                          {isArena
                            ? `Active: ${formatDurationClock(sub.activeSolvingSeconds)}`
                            : sub.withinWindow
                            ? 'Within Day Window'
                            : 'Out of Window'}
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
                        <div className="inline-flex items-center justify-end gap-1.5">
                          {isArena && sub.sourceCode && (
                            <button
                              type="button"
                              onClick={() => handleCopyCode(sub)}
                              title="Copy latest submitted code"
                              className="inline-flex items-center gap-1 rounded-xl border border-[#D6CBFF] bg-[#EEE9FF]/70 px-2.5 py-1.5 font-bold text-[#5741C8] transition hover:bg-[#EEE9FF]"
                            >
                              {copiedId === sub.id ? (
                                <Check className="h-3.5 w-3.5 text-[#1E8E68]" />
                              ) : (
                                <Copy className="h-3.5 w-3.5" />
                              )}
                              <span>{copiedId === sub.id ? 'Copied' : 'Copy Code'}</span>
                            </button>
                          )}
                          <button
                            type="button"
                            onClick={() => openSubmissionModal(sub)}
                            className={`rounded-xl px-3 py-1.5 font-bold transition ${
                              sub.status === SUBMISSION_STATUS.PENDING
                                ? 'btn-primary-gradient text-white shadow-xs'
                                : 'border border-[#E9E9F2] bg-white text-[#252640] hover:bg-[#EEE9FF]/50'
                            }`}
                          >
                            {sub.status === SUBMISSION_STATUS.PENDING ? 'Review' : 'Details'}
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Review & Code Verification Modal */}
      <AnimatePresence>
        {selectedSub && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 flex items-center justify-center bg-[#252640]/50 p-4 backdrop-blur-xs"
            onClick={() => { setSelectedSub(null); setUndoConfirmOpen(false); }}
          >
            <motion.div
              initial={{ opacity: 0, scale: 0.96, y: 12 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              onClick={(e) => e.stopPropagation()}
              className="relative max-h-[94vh] w-full max-w-3xl overflow-y-auto rounded-3xl border border-[#E9E9F2] bg-white p-6 shadow-2xl sm:p-7"
            >
              <button
                type="button"
                onClick={() => { setSelectedSub(null); setUndoConfirmOpen(false); }}
                className="absolute top-5 right-5 rounded-xl p-1.5 text-[#777B98] hover:bg-[#F0F1FA]"
              >
                <X className="h-5 w-5" />
              </button>

              <div className="flex flex-wrap items-center gap-2 pr-8">
                <StatusBadge status={selectedSub.status} />
                <DifficultyBadge difficulty={selectedSub.difficulty} />
                {selectedSub.programmingLanguage && (
                  <span className="inline-flex items-center gap-1 rounded-full border border-[#D6CBFF] bg-[#EEE9FF] px-3 py-1 text-xs font-extrabold text-[#5741C8]">
                    <Code2 className="h-3.5 w-3.5" />
                    {getLanguageMeta(selectedSub.programmingLanguage).label}
                  </span>
                )}
                <span className="rounded-full bg-[#F6F7FC] px-2.5 py-1 font-mono text-[11px] font-bold text-[#777B98]">
                  ID: {selectedSub.id}
                </span>
                {selectedSub.status === SUBMISSION_STATUS.ACCEPTED && canReview && (
                  <button
                    type="button"
                    onClick={() => setUndoConfirmOpen(true)}
                    className="ml-auto inline-flex items-center gap-1.5 rounded-full border border-[#FDE29B] bg-[#FFF5D9] px-3 py-1 text-xs font-extrabold text-[#A26E00] transition hover:bg-[#FDE29B]/60"
                  >
                    <RotateCcw className="h-3.5 w-3.5" />
                    <span>Undo Accept</span>
                  </button>
                )}
              </div>

              {undoConfirmOpen && selectedSub.status === SUBMISSION_STATUS.ACCEPTED && (
                <div className="mt-4 rounded-2xl border border-[#FFC7C4] bg-[#FFEBE9] p-4 text-xs">
                  <p className="font-extrabold text-[#9F332F]">
                    Revert this submission back to Pending Review?
                  </p>
                  <p className="mt-1 text-[#9F332F]">
                    The awarded points will be deducted from the student&apos;s score and the challenge will be unlocked.
                  </p>
                  <div className="mt-3 flex flex-wrap justify-end gap-2">
                    <button
                      type="button"
                      disabled={undoSubmitting}
                      onClick={() => setUndoConfirmOpen(false)}
                      className="rounded-xl border border-[#E9E9F2] bg-white px-3.5 py-1.5 font-bold text-[#252640] hover:bg-[#F6F7FC] disabled:opacity-50"
                    >
                      Cancel
                    </button>
                    <button
                      type="button"
                      disabled={undoSubmitting}
                      onClick={async () => {
                        if (undoSubmitting) return;
                        setUndoSubmitting(true);
                        const res = await undoAcceptSubmission(selectedSub.id);
                        setUndoSubmitting(false);
                        if (!res.ok) {
                          toast.error(res.error || 'Could not undo acceptance.');
                          return;
                        }
                        setUndoConfirmOpen(false);
                        if (res.data) {
                          setSelectedSub(res.data);
                        } else {
                          setSelectedSub((prev) =>
                            prev
                              ? {
                                  ...prev,
                                  status: SUBMISSION_STATUS.PENDING,
                                  awardedDifficultyPoints: 0,
                                  awardedTimeBonus: 0,
                                  pointsEarned: 0,
                                  reviewedAt: null,
                                  reviewedBy: null,
                                }
                              : null
                          );
                        }
                        toast.success('Acceptance undone — submission moved back to Pending');
                      }}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-[#C8433E] px-4 py-1.5 font-extrabold text-white transition hover:brightness-95 disabled:opacity-50"
                    >
                      <RotateCcw className="h-3.5 w-3.5" />
                      <span>{undoSubmitting ? 'Reverting...' : 'Confirm Undo'}</span>
                    </button>
                  </div>
                </div>
              )}

              <h3 className="mt-3 text-xl font-extrabold text-[#252640]">
                Day {selectedSub.day}: {selectedSub.problemTitle}
              </h3>
              <p className="mt-0.5 text-xs font-semibold text-[#777B98]">
                {selectedSub.studentName} ({selectedSub.regNo}) • {selectedSub.department}
                {selectedSub.leetcodeUsername ? ` • @${selectedSub.leetcodeUsername}` : ''}
              </p>

              {/* LeetCode Reference + Telemetry Summary */}
              <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div className="space-y-1.5 rounded-2xl bg-[#F6F7FC] p-4 text-xs">
                  <div className="flex justify-between gap-2">
                    <span className="font-semibold text-[#777B98]">Submitted (IST)</span>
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
                  <div className="flex justify-between gap-2">
                    <span className="font-semibold text-[#777B98]">Attempt Version</span>
                    <span className="font-bold text-[#252640]">
                      #{selectedSub.attemptNumber} ({selectedSub.submissionMode === 'coding_arena' ? 'Coding Arena' : 'Legacy URL'})
                    </span>
                  </div>
                </div>

                <div className="space-y-1.5 rounded-2xl bg-[#F6F7FC] p-4 text-xs">
                  <div className="flex justify-between gap-2">
                    <span className="font-semibold text-[#777B98]">Active Coding Time</span>
                    <span className="font-mono font-bold text-[#252640]">
                      {formatDurationClock(selectedSub.activeSolvingSeconds)}
                    </span>
                  </div>
                  <div className="flex justify-between gap-2">
                    <span className="font-semibold text-[#777B98]">Exit / Violation Time</span>
                    <span className="font-mono font-bold text-[#A26E00]">
                      {formatDurationClock(selectedSub.exitModalSeconds)}
                    </span>
                  </div>
                  <div className="flex justify-between gap-2">
                    <span className="font-semibold text-[#777B98]">Total Arena Time</span>
                    <span className="font-mono font-extrabold text-[#252640]">
                      {formatDurationClock(
                        selectedSub.totalTimeSeconds ??
                          (selectedSub.activeSolvingSeconds || 0) +
                            (selectedSub.exitModalSeconds || 0)
                      )}
                    </span>
                  </div>
                  <div className="flex justify-between gap-2">
                    <span className="font-semibold text-[#777B98]">Exit Attempts Status</span>
                    <span
                      className={`font-extrabold ${
                        selectedSub.studentExitsRemaining <= 1 ? 'text-[#C8433E]' : 'text-[#5741C8]'
                      }`}
                    >
                      {selectedSub.studentExitsUsed}/
                      {(selectedSub.studentExitsUsed || 0) +
                        (selectedSub.studentExitsRemaining ?? 0) || 3}{' '}
                      used • {selectedSub.studentExitsRemaining} remaining
                    </span>
                  </div>
                </div>
              </div>

              {/* Manual LeetCode Verification Action Bar & Complete Source Code */}
              {selectedSub.submissionMode === 'coding_arena' ? (
                <div className="mt-4 rounded-2xl border border-[#2D3048] bg-[#181926] p-4 text-white">
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#2D3048] pb-3">
                    <div className="flex items-center gap-2 text-xs">
                      <Code2 className="h-4 w-4 text-[#9F8CFF]" />
                      <span className="font-extrabold">
                        Complete Submitted Source Code (
                        {getLanguageMeta(selectedSub.programmingLanguage).label})
                      </span>
                      <span className="text-[#9EA3C2]">
                        • {(selectedSub.sourceCode || '').split('\n').length} lines
                      </span>
                    </div>

                    <div className="flex flex-wrap items-center gap-2">
                      <button
                        type="button"
                        onClick={() => handleCopyCode(selectedSub)}
                        className="inline-flex items-center gap-1.5 rounded-xl bg-[#7357E8] px-3.5 py-1.5 text-xs font-extrabold text-white transition hover:bg-[#5741C8]"
                      >
                        {copiedId === selectedSub.id ? (
                          <>
                            <Check className="h-3.5 w-3.5 text-[#6EE7B7]" />
                            <span>Copied to Clipboard!</span>
                          </>
                        ) : (
                          <>
                            <Copy className="h-3.5 w-3.5" />
                            <span>Copy Code</span>
                          </>
                        )}
                      </button>

                      {selectedSub.challengeLeetcodeUrl && (
                        <a
                          href={selectedSub.challengeLeetcodeUrl}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1.5 rounded-xl border border-[#343854] bg-[#25283D] px-3.5 py-1.5 text-xs font-bold text-[#E4E7F5] transition hover:bg-[#2E324B]"
                        >
                          <span>Open LeetCode Problem</span>
                          <ExternalLink className="h-3.5 w-3.5 text-[#9F8CFF]" />
                        </a>
                      )}
                    </div>
                  </div>

                  <pre className="mt-3 max-h-80 overflow-auto rounded-xl bg-[#12131D] p-4 font-mono text-xs leading-relaxed text-[#E4E7F5] whitespace-pre">
                    {selectedSub.sourceCode || '// No source code recorded'}
                  </pre>
                </div>
              ) : (
                selectedSub.submissionUrl && (
                  <div className="mt-4 rounded-2xl border border-[#E9E9F2] bg-[#F6F7FC] p-4 text-xs">
                    <span className="block font-semibold text-[#777B98]">
                      Legacy Submitted LeetCode URL
                    </span>
                    <a
                      href={selectedSub.submissionUrl}
                      target="_blank"
                      rel="noreferrer"
                      className="mt-1 inline-flex items-center gap-1 break-all font-bold text-[#7357E8] hover:underline"
                    >
                      {selectedSub.submissionUrl}
                      <ExternalLink className="h-3.5 w-3.5 shrink-0" />
                    </a>
                  </div>
                )
              )}

              {/* Proctoring Event Timeline */}
              {selectedSub.submissionMode === 'coding_arena' && (
                <div className="mt-4 rounded-2xl border border-[#E9E9F2] bg-[#F6F7FC] p-4 text-xs">
                  <p className="flex items-center gap-1.5 font-extrabold text-[#252640]">
                    <ShieldAlert className="h-4 w-4 text-[#7357E8]" />
                    Session Proctoring Telemetry ({selectedSub.codingSessionId || 'N/A'})
                  </p>
                  {loadingDetail ? (
                    <p className="mt-2 text-[#777B98]">Loading detailed proctoring events...</p>
                  ) : (() => {
                    const ALLOWED_TYPES = new Set([
                      'ARENA_ENTERED',
                      'SESSION_STARTED',
                      'SESSION_ENDED',
                      'EXIT_CONFIRMED',
                      'FULLSCREEN_EXIT',
                      'TAB_HIDDEN',
                      'WINDOW_BLUR',
                      'NAVIGATION_ATTEMPT',
                      'TIMER_PAUSED',
                      'TIMER_RESUMED',
                    ]);
                    const seenKeys = new Set();
                    const filteredEvents = (selectedSub.proctoringEvents || []).filter((ev) => {
                      if (!ALLOWED_TYPES.has(ev.event_type)) return false;
                      const tsSec = ev.event_timestamp
                        ? Math.floor(new Date(ev.event_timestamp).getTime() / 1000)
                        : ev.id;
                      const key = `${ev.event_type}:${tsSec}`;
                      if (seenKeys.has(key)) return false;
                      seenKeys.add(key);
                      return true;
                    });
                    if (filteredEvents.length === 0) {
                      return (
                        <p className="mt-1.5 text-[#777B98]">
                          No violation/proctoring events recorded.
                        </p>
                      );
                    }
                    return (
                      <div className="mt-2.5 max-h-40 space-y-1.5 overflow-y-auto">
                        {filteredEvents.map((ev) => (
                          <div
                            key={ev.id}
                            className="flex items-center justify-between rounded-xl bg-white px-3 py-1.5"
                          >
                            <span className="inline-flex items-center gap-1.5 font-bold text-[#252640]">
                              {ev.session_number && (selectedSub.versionCount || 1) > 1 && (
                                <span className="rounded bg-[#EEE9FF] px-1.5 py-0.5 text-[10px] font-extrabold text-[#5741C8]">
                                  S{ev.session_number}
                                </span>
                              )}
                              <span>{formatProctoringEventLabel(ev.event_type)}</span>
                            </span>
                            <span className="font-mono text-[11px] text-[#777B98]">
                              {formatISTTimeString(ev.event_timestamp)} IST
                            </span>
                          </div>
                        ))}
                      </div>
                    );
                  })()}
                </div>
              )}

              {/* Automated Scoring Breakdown Preview */}
              <div className="mt-4 rounded-2xl border border-[#D6CBFF] bg-[#EEE9FF]/50 p-4 text-xs">
                <p className="flex items-center gap-1.5 font-extrabold text-[#5741C8]">
                  <Sparkles className="h-4 w-4" /> Automated Scoring Preview (Total Arena Time:{' '}
                  {formatDurationClock(
                    selectedSub.totalTimeSeconds ??
                      (selectedSub.activeSolvingSeconds || 0) +
                        (selectedSub.exitModalSeconds || 0)
                  )}{' '}
                  → max(0, 30 - ⌊min⌋))
                </p>
                <div className="mt-2.5 grid grid-cols-3 gap-2 text-center">
                  <div className="rounded-xl bg-white p-2">
                    <p className="text-[10px] font-bold text-[#777B98]">Difficulty</p>
                    <p className="font-extrabold text-[#252640]">
                      +{selectedSub.expectedDifficultyPoints ?? 0}
                    </p>
                  </div>
                  <div className="rounded-xl bg-white p-2">
                    <p className="text-[10px] font-bold text-[#777B98]">Active-Time Bonus</p>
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

              {selectedSub.status === SUBMISSION_STATUS.PENDING &&
              selectedSub.isLatest !== false ? (
                <div className="mt-5 space-y-3">
                  <div>
                    <label
                      htmlFor="admin-reject-reason"
                      className="mb-1 block text-xs font-bold text-[#252640]"
                    >
                      Rejection Reason / Verification Note (required if rejecting)
                    </label>
                    <input
                      id="admin-reject-reason"
                      type="text"
                      value={rejectReason}
                      onChange={(e) => setRejectReason(e.target.value)}
                      placeholder="e.g. Wrong Answer on edge case #2 / Time Limit Exceeded on LeetCode"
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
                  {selectedSub.rejectionReason && (
                    <p className="mt-1 font-semibold text-[#C8433E]">
                      Reason: {selectedSub.rejectionReason}
                    </p>
                  )}
                  {selectedSub.reviewerNote && (
                    <p className="mt-1 text-[#525573]">Note: {selectedSub.reviewerNote}</p>
                  )}
                </div>
              )}

              {/* Optional Collapsible View Submission History */}
              <div className="mt-5 rounded-2xl border border-[#E9E9F2] bg-[#F6F7FC] p-4 text-xs">
                <button
                  type="button"
                  onClick={handleToggleHistory}
                  className="flex w-full items-center justify-between gap-2 text-left"
                >
                  <span className="inline-flex items-center gap-2 font-extrabold text-[#252640]">
                    <History className="h-4 w-4 text-[#7357E8]" />
                    <span>
                      View Submission History ({selectedSub.versionCount || 1} total version
                      {(selectedSub.versionCount || 1) === 1 ? '' : 's'})
                    </span>
                  </span>
                  <ChevronDown
                    className={`h-4 w-4 text-[#777B98] transition-transform ${
                      historyOpen ? 'rotate-180 text-[#7357E8]' : ''
                    }`}
                  />
                </button>

                {historyOpen && (
                  <div className="mt-3 space-y-2.5 border-t border-[#E9E9F2] pt-3">
                    {historyLoading ? (
                      <p className="text-[#777B98]">Loading immutable submission versions...</p>
                    ) : historyItems.length === 0 ? (
                      <p className="text-[#777B98]">No historical versions recorded.</p>
                    ) : (
                      historyItems.map((hv) => {
                        const isExpanded = expandedHistoryId === hv.id;
                        const langLabel = hv.programmingLanguage
                          ? getLanguageMeta(hv.programmingLanguage).label
                          : 'Legacy URL';
                        return (
                          <div
                            key={hv.id}
                            className="rounded-xl border border-[#E9E9F2] bg-white p-3"
                          >
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <div className="flex flex-wrap items-center gap-2">
                                <span className="font-extrabold text-[#252640]">
                                  Version #{hv.attemptNumber} • {langLabel}
                                </span>
                                {hv.isLatest && (
                                  <span className="rounded-full bg-[#EEE9FF] px-2 py-0.5 text-[10px] font-extrabold text-[#5741C8]">
                                    Current Latest
                                  </span>
                                )}
                                <StatusBadge status={hv.status} size="sm" />
                              </div>
                              <div className="flex items-center gap-2">
                                <span className="text-[11px] text-[#777B98]">
                                  {formatISTTimeString(hv.submittedAt)} IST
                                </span>
                                {hv.sourceCode && (
                                  <>
                                    <button
                                      type="button"
                                      onClick={() => handleCopyCode(hv)}
                                      className="rounded-lg border border-[#D6CBFF] bg-[#EEE9FF]/60 px-2 py-0.5 text-[11px] font-bold text-[#5741C8] hover:bg-[#EEE9FF]"
                                    >
                                      {copiedId === hv.id ? 'Copied' : 'Copy'}
                                    </button>
                                    <button
                                      type="button"
                                      onClick={() =>
                                        setExpandedHistoryId(isExpanded ? null : hv.id)
                                      }
                                      className="text-[11px] font-bold text-[#5741C8] hover:underline"
                                    >
                                      {isExpanded ? 'Hide Code' : 'View Code'}
                                    </button>
                                  </>
                                )}
                              </div>
                            </div>
                            {hv.rejectionReason && (
                              <p className="mt-1.5 text-[11px] text-[#777B98]">
                                Status note: {hv.rejectionReason}
                              </p>
                            )}
                            {isExpanded && hv.sourceCode && (
                              <pre className="mt-2 max-h-56 overflow-auto rounded-lg bg-[#12131D] p-3 font-mono text-[11px] text-[#E4E7F5] whitespace-pre">
                                {hv.sourceCode}
                              </pre>
                            )}
                          </div>
                        );
                      })
                    )}
                  </div>
                )}
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
