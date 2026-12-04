import { AnimatePresence, motion } from 'framer-motion';
import {
  AlertTriangle,
  Calendar,
  CheckCircle2,
  Download,
  Edit3,
  ExternalLink,
  FileSpreadsheet,
  FileWarning,
  Lock,
  Plus,
  RefreshCw,
  Search,
  ShieldAlert,
  Trash2,
  X,
} from 'lucide-react';
import { useMemo, useState } from 'react';
import { toast } from 'sonner';
import { MarkdownContent } from '../../components/common/MarkdownContent';
import { DifficultyBadge } from '../../components/common/StatusBadge';
import { SUPPORTED_LANGUAGES } from '../../utils/arenaConstants';
import { formatDecDisplayDate, getDecDateString } from '../../utils/dates';
import { hasPermission, PERMISSIONS } from '../../utils/permissions';
import { useAdminAuth } from '../auth/AdminAuthContext';
import { ExcelBulkUploadModal } from '../components/ExcelBulkUploadModal';
import { TruncateProblemsModal } from '../components/TruncateProblemsModal';
import { useAdminData } from '../context/AdminDataContext';

const SCHEDULE_STATUS_BADGE = {
  draft: 'bg-[#F0F1FA] text-[#525573] border-[#D4D6EA]',
  scheduled: 'bg-[#EEE9FF] text-[#5741C8] border-[#D6CBFF]',
  published: 'bg-[#E5F8F0] text-[#1E8E68] border-[#B9EBD7]',
  completed: 'bg-[#E8F4FE] text-[#2F84D6] border-[#C5E3FC]',
  missed: 'bg-[#FFEBE9] text-[#C8433E] border-[#FFC7C4]',
  unassigned: 'bg-[#FFF5D9] text-[#A26E00] border-[#FDE29B]',
};

export default function ProblemManagement() {
  const { adminUser } = useAdminAuth();
  const {
    currentCompDay,
    totalDays,
    windowState,
    settings,
    schedule,
    poolChallenges,
    importHistory,
    isLoadingData,
    hasLoadedOnce,
    failedSlices,
    dataError,
    refresh,
    createProblem,
    editProblem,
    replaceUpcomingDayChallenge,
    deleteProblem,
    downloadExcelTemplate,
    previewExcelBulkUpload,
    commitExcelBulkUpload,
    truncateProblems,
  } = useAdminData();

  const [viewMode, setViewMode] = useState('table'); // 'table' | 'calendar' | 'pool' | 'history'
  const [statusFilter, setStatusFilter] = useState('all');
  const [search, setSearch] = useState('');
  const [modalState, setModalState] = useState(null); // { mode: 'create' | 'edit' | 'override' | 'replace', dayItem }
  const [excelModalOpen, setExcelModalOpen] = useState(false);
  const [truncateModalOpen, setTruncateModalOpen] = useState(false);
  const [lastTruncateResult, setLastTruncateResult] = useState(null);

  const canManageProblems = hasPermission(adminUser, PERMISSIONS.MANAGE_PROBLEMS, settings);
  const canOverride = hasPermission(adminUser, PERMISSIONS.OVERRIDE_PUBLISHED_PROBLEM, settings);

  const summary = useMemo(() => {
    const assigned = schedule.filter((d) => d.assigned);
    return {
      scheduled: assigned.filter((d) => d.status === 'scheduled').length,
      completed: assigned.filter((d) => d.status === 'completed' || d.status === 'missed').length,
      published: assigned.filter((d) => d.status === 'published').length,
      drafts: assigned.filter((d) => d.status === 'draft').length,
      missing: schedule.filter((d) => !d.assigned).length,
      easy: assigned.filter((d) => d.difficulty === 'Easy').length,
      medium: assigned.filter((d) => d.difficulty === 'Medium').length,
      hard: assigned.filter((d) => d.difficulty === 'Hard').length,
    };
  }, [schedule]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return schedule.filter((item) => {
      if (statusFilter !== 'all' && item.status !== statusFilter) return false;
      if (q) {
        const text = `${item.day} ${item.title || ''} ${item.topic || ''} ${item.difficulty || ''}`.toLowerCase();
        if (!text.includes(q)) return false;
      }
      return true;
    });
  }, [schedule, statusFilter, search]);

  return (
    <div className="space-y-6">
      {/* Top Stats & Confidentiality Banner */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#D6CBFF] bg-[#EEE9FF]/65 px-5 py-3.5 text-xs">
        <div className="flex items-center gap-2.5 text-[#5741C8]">
          <ShieldAlert className="h-4 w-4 shrink-0" />
          <span className="font-bold">
            Internal Club Schedule (Days 1–{totalDays}). Students only see Days 1–{Math.min(currentCompDay, totalDays)}; future problems remain strictly confidential.
          </span>
        </div>
        <span className="font-semibold text-[#525573]">
          Difficulty mix: {summary.easy} Easy • {summary.medium} Med • {summary.hard} Hard
        </span>
      </div>

      {/* Summary Cards */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        <div className="rounded-2xl border border-[#D6CBFF] bg-white p-4">
          <p className="text-[11px] font-bold uppercase text-[#777B98]">Scheduled Future</p>
          <p className="mt-1 text-2xl font-extrabold text-[#5741C8]">{summary.scheduled}</p>
        </div>
        <div className="rounded-2xl border border-[#B9EBD7] bg-[#E5F8F0]/70 p-4">
          <p className="text-[11px] font-bold uppercase text-[#256D55]">Published Today</p>
          <p className="mt-1 text-2xl font-extrabold text-[#1E8E68]">{summary.published}</p>
        </div>
        <div className="rounded-2xl border border-[#C5E3FC] bg-[#E8F4FE]/70 p-4">
          <p className="text-[11px] font-bold uppercase text-[#2F84D6]">Completed Days</p>
          <p className="mt-1 text-2xl font-extrabold text-[#252640]">{summary.completed}</p>
        </div>
        <div className="rounded-2xl border border-[#E9E9F2] bg-white p-4">
          <p className="text-[11px] font-bold uppercase text-[#777B98]">Drafts</p>
          <p className="mt-1 text-2xl font-extrabold text-[#525573]">{summary.drafts}</p>
        </div>
        <div className="rounded-2xl border border-[#FDE29B] bg-[#FFF5D9]/80 p-4">
          <p className="text-[11px] font-bold uppercase text-[#A26E00]">Missing Slots</p>
          <p className="mt-1 text-2xl font-extrabold text-[#A26E00]">{summary.missing}</p>
        </div>
        <div className="rounded-2xl border border-[#C5E3FC] bg-[#EAF4FE] p-4">
          <p className="text-[11px] font-bold uppercase text-[#1D5FA8]">Problem Pool</p>
          <p className="mt-1 text-2xl font-extrabold text-[#1D5FA8]">
            {poolChallenges?.length || 0}
          </p>
        </div>
      </div>

      {/* Controls */}
      <section className="card-surface rounded-3xl p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2.5">
            <div className="relative w-64">
              <Search className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-[#777B98]" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search day, title, difficulty..."
                className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] py-2 pr-3 pl-9 text-xs outline-none focus:border-[#7357E8] focus:bg-white"
              />
            </div>

            <select
              aria-label="Filter schedule status"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 text-xs font-bold text-[#252640] outline-none focus:border-[#7357E8]"
            >
              <option value="all">All Statuses</option>
              <option value="draft">Draft</option>
              <option value="scheduled">Scheduled (Upcoming)</option>
              <option value="published">Published (Today)</option>
              <option value="completed">Completed</option>
              <option value="missed">Missed</option>
              <option value="unassigned">Unassigned</option>
            </select>

            <div className="inline-flex flex-wrap rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] p-1 text-xs font-bold">
              <button
                type="button"
                onClick={() => setViewMode('table')}
                className={`rounded-lg px-3 py-1 transition ${
                  viewMode === 'table' ? 'bg-white text-[#5741C8] shadow-2xs' : 'text-[#777B98]'
                }`}
              >
                Table View
              </button>
              <button
                type="button"
                onClick={() => setViewMode('calendar')}
                className={`rounded-lg px-3 py-1 transition ${
                  viewMode === 'calendar' ? 'bg-white text-[#5741C8] shadow-2xs' : 'text-[#777B98]'
                }`}
              >
                Calendar Grid
              </button>
              <button
                type="button"
                onClick={() => setViewMode('pool')}
                className={`rounded-lg px-3 py-1 transition ${
                  viewMode === 'pool' ? 'bg-white text-[#5741C8] shadow-2xs' : 'text-[#777B98]'
                }`}
              >
                Problem Pool ({poolChallenges?.length || 0})
              </button>
              <button
                type="button"
                onClick={() => setViewMode('history')}
                className={`rounded-lg px-3 py-1 transition ${
                  viewMode === 'history' ? 'bg-white text-[#5741C8] shadow-2xs' : 'text-[#777B98]'
                }`}
              >
                Import History ({importHistory?.length || 0})
              </button>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={async () => {
                const res = await downloadExcelTemplate();
                if (res.ok) toast.success('Excel template downloaded.');
                else toast.error(res.error);
              }}
              className="inline-flex items-center gap-1.5 rounded-xl border border-[#D6CBFF] bg-white px-3.5 py-2 text-xs font-bold text-[#5741C8] hover:bg-[#EEE9FF]/60"
            >
              <Download className="h-4 w-4" />
              Download Excel Template
            </button>
            <button
              type="button"
              onClick={() => setExcelModalOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#EEE9FF] px-3.5 py-2 text-xs font-bold text-[#5741C8] hover:bg-[#E2DAFF]"
            >
              <FileSpreadsheet className="h-4 w-4" />
              Upload Problems from Excel
            </button>
            <button
              type="button"
              onClick={() =>
                setModalState({
                  mode: 'create',
                  dayItem: {
                    day: schedule.find((d) => !d.assigned)?.day || Math.min(totalDays, currentCompDay + 1),
                  },
                })
              }
              className="inline-flex items-center gap-1.5 rounded-xl btn-primary-gradient px-4 py-2 text-xs font-bold text-white shadow-sm"
            >
              <Plus className="h-4 w-4" />
              Add Problem
            </button>
            <button
              type="button"
              disabled={!canManageProblems}
              onClick={() => setTruncateModalOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-[#FFC7C4] bg-[#FFEBE9] px-3.5 py-2 text-xs font-bold text-[#C8433E] transition hover:bg-[#FFD9D6] disabled:cursor-not-allowed disabled:opacity-50"
            >
              <Trash2 className="h-4 w-4" />
              Truncate Problems
            </button>
          </div>
        </div>
      </section>

      {lastTruncateResult && (
        <div className="card-surface flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#B9EBD7] bg-[#E5F8F0]/80 px-5 py-3 text-xs text-[#1E8E68]">
          <div>
            <p className="font-extrabold">{lastTruncateResult.summary_message}</p>
            <p className="mt-0.5 text-[11px] font-semibold text-[#256D55]">
              Cleared slots: {lastTruncateResult.cleared_days?.length || 0} • Preserved submissions:{' '}
              {lastTruncateResult.preserved_counts?.submissions ?? 0} • Audit Log:{' '}
              <span className="font-mono">{lastTruncateResult.audit_log_id}</span>
            </p>
          </div>
          <button
            type="button"
            onClick={() => setLastTruncateResult(null)}
            className="rounded-lg bg-white px-2.5 py-1 text-[11px] font-bold text-[#1E8E68] hover:bg-[#F6F7FC]"
          >
            Dismiss
          </button>
        </div>
      )}

      {(!hasLoadedOnce && isLoadingData) ? (
        <div className="card-surface flex items-center gap-3 rounded-3xl border border-[#E9E9F2] bg-white p-6 text-xs font-semibold text-[#525573]">
          <RefreshCw className="h-4 w-4 animate-spin text-[#5741C8]" />
          <span>Loading competition problem schedule from the database...</span>
        </div>
      ) : failedSlices?.includes?.('challenges') ? (
        <div className="card-surface flex flex-wrap items-center justify-between gap-4 rounded-3xl border border-[#FFC7C4] bg-[#FFEBE9]/70 p-6 text-xs">
          <div>
            <p className="text-sm font-extrabold text-[#C8433E]">
              Unable to load competition problems
            </p>
            <p className="mt-1 text-[#7A2A27]">
              {dataError || 'The challenge schedule could not be synchronized from the backend API.'}
            </p>
          </div>
          <button
            type="button"
            disabled={isLoadingData}
            onClick={() => refresh()}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#FFC7C4] bg-white px-4 py-2 font-bold text-[#C8433E] hover:bg-[#FFEBE9] disabled:opacity-60"
          >
            <RefreshCw className={`h-4 w-4 ${isLoadingData ? 'animate-spin' : ''}`} />
            Retry Sync
          </button>
        </div>
      ) : schedule.every((d) => !d.assigned) && (
        <div className="card-surface flex flex-wrap items-center justify-between gap-4 rounded-3xl border border-dashed border-[#D6CBFF] bg-[#F6F7FC] p-6 text-xs">
          <div>
            <p className="text-sm font-extrabold text-[#252640]">No problems have been added yet.</p>
            <p className="mt-1 text-[#777B98]">
              Add LeetCode challenges for each competition day (Days 1–{totalDays}) manually or upload them in bulk via Excel.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => setExcelModalOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-[#D6CBFF] bg-white px-4 py-2 font-bold text-[#5741C8] hover:bg-[#EEE9FF]/60"
            >
              <FileSpreadsheet className="h-4 w-4" />
              Upload Problems from Excel
            </button>
            <button
              type="button"
              onClick={() =>
                setModalState({
                  mode: 'create',
                  dayItem: { day: 1 },
                })
              }
              className="inline-flex items-center gap-1.5 rounded-xl btn-primary-gradient px-4 py-2 font-bold text-white shadow-sm"
            >
              <Plus className="h-4 w-4" />
              Add Problem
            </button>
          </div>
        </div>
      )}

      {/* Schedule Table / Calendar / Pool / Import History Views */}
      {viewMode === 'table' ? (
        <section className="card-surface overflow-hidden rounded-3xl">
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-[#E9E9F2] bg-[#F6F7FC] text-[11px] font-extrabold uppercase tracking-wider text-[#777B98]">
                  <th className="px-5 py-3.5">Day</th>
                  <th className="px-5 py-3.5">Date</th>
                  <th className="px-5 py-3.5">Problem &amp; URL</th>
                  <th className="px-5 py-3.5">Difficulty</th>
                  <th className="px-5 py-3.5">Status</th>
                  <th className="px-5 py-3.5">Subs</th>
                  <th className="px-5 py-3.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E9E9F2]">
                {filtered.map((item) => (
                  <tr key={item.day} className="hover:bg-[#F6F7FC]/75">
                    <td className="px-5 py-3.5 font-extrabold text-[#5741C8]">Day {item.day}</td>
                    <td className="px-5 py-3.5 whitespace-nowrap font-semibold text-[#525573]">
                      {formatDecDisplayDate(item.day, { short: true })}
                    </td>
                    <td className="px-5 py-3.5">
                      {item.assigned ? (
                        <div>
                          <p className="font-bold text-[#252640]">{item.title}</p>
                          <a
                            href={item.leetcodeUrl}
                            target="_blank"
                            rel="noreferrer"
                            className="mt-0.5 inline-flex items-center gap-1 text-[11px] font-semibold text-[#7357E8] hover:underline"
                          >
                            {item.leetcodeUrl}
                            <ExternalLink className="h-3 w-3" />
                          </a>
                        </div>
                      ) : (
                        <span className="inline-flex items-center gap-1 font-bold text-[#A26E00]">
                          <FileWarning className="h-3.5 w-3.5" /> No problem assigned
                        </span>
                      )}
                    </td>
                    <td className="px-5 py-3.5">
                      {item.assigned ? <DifficultyBadge difficulty={item.difficulty} size="sm" /> : '—'}
                    </td>
                    <td className="px-5 py-3.5">
                      <span
                        className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-bold capitalize ${
                          SCHEDULE_STATUS_BADGE[item.status] || SCHEDULE_STATUS_BADGE.scheduled
                        }`}
                      >
                        {item.isLockedNormalEdit && <Lock className="h-3 w-3" />}
                        {item.status}
                      </span>
                    </td>
                    <td className="px-5 py-3.5 font-bold text-[#252640] tabular-nums">
                      {item.submissionCount}
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      {!item.assigned ? (
                        <button
                          type="button"
                          onClick={() => setModalState({ mode: 'create', dayItem: item })}
                          className="inline-flex items-center gap-1 rounded-lg bg-[#EEE9FF] px-3 py-1.5 font-bold text-[#5741C8] hover:bg-[#E2DAFF]"
                        >
                          <Plus className="h-3.5 w-3.5" /> Assign
                        </button>
                      ) : item.isLockedNormalEdit ? (
                        canOverride ? (
                          <button
                            type="button"
                            onClick={() => setModalState({ mode: 'override', dayItem: item })}
                            className="inline-flex items-center gap-1 rounded-lg border border-[#FFC7C4] bg-[#FFEBE9] px-3 py-1.5 font-bold text-[#C8433E] hover:brightness-97"
                          >
                            <AlertTriangle className="h-3.5 w-3.5" /> Override
                          </button>
                        ) : (
                          <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#777B98]">
                            <Lock className="h-3 w-3" /> Locked
                          </span>
                        )
                      ) : (
                        <div className="inline-flex items-center gap-1.5">
                          <button
                            type="button"
                            onClick={() => setModalState({ mode: 'edit', dayItem: item })}
                            className="inline-flex items-center gap-1 rounded-lg border border-[#E9E9F2] bg-white px-2.5 py-1.5 font-bold text-[#252640] hover:bg-[#EEE9FF]/50"
                          >
                            <Edit3 className="h-3.5 w-3.5 text-[#7357E8]" /> Edit
                          </button>
                          <button
                            type="button"
                            onClick={() => setModalState({ mode: 'replace', dayItem: item })}
                            title="Replace upcoming day's problem"
                            className="inline-flex items-center gap-1 rounded-lg border border-[#D6CBFF] bg-[#EEE9FF]/70 px-2.5 py-1.5 font-bold text-[#5741C8] hover:bg-[#EEE9FF]"
                          >
                            <RefreshCw className="h-3.5 w-3.5" /> Replace
                          </button>
                          <button
                            type="button"
                            onClick={async () => {
                              const res = await deleteProblem(item.day);
                              if (res.ok) toast.info(`Day ${item.day} assignment cleared.`);
                              else toast.error(res.error);
                            }}
                            title="Clear upcoming slot"
                            className="rounded-lg border border-[#FFC7C4] bg-[#FFEBE9]/70 p-1.5 text-[#C8433E] hover:bg-[#FFEBE9]"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ) : viewMode === 'calendar' ? (
        /* Calendar Grid View */
        <section className="card-surface rounded-3xl p-5 sm:p-6">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-5 lg:grid-cols-6">
            {filtered.map((item) => (
              <div
                key={item.day}
                onClick={() =>
                  setModalState({
                    mode: !item.assigned
                      ? 'create'
                      : item.isLockedNormalEdit
                      ? canOverride
                        ? 'override'
                        : null
                      : 'edit',
                    dayItem: item,
                  })
                }
                className={`flex min-h-[128px] cursor-pointer flex-col justify-between rounded-2xl border p-3.5 transition hover:-translate-y-0.5 ${
                  item.day === currentCompDay
                    ? 'border-[#7357E8] bg-[#EEE9FF]/50 ring-2 ring-[#7357E8]/25'
                    : 'border-[#E9E9F2] bg-white hover:border-[#7357E8]/40'
                }`}
              >
                <div className="flex items-center justify-between gap-1">
                  <span className="text-xs font-extrabold text-[#5741C8]">Day {item.day}</span>
                  <span
                    className={`rounded-full border px-2 py-0.5 text-[10px] font-bold capitalize ${
                      SCHEDULE_STATUS_BADGE[item.status]
                    }`}
                  >
                    {item.status}
                  </span>
                </div>
                <div>
                  <p className="line-clamp-2 text-xs font-bold text-[#252640]">
                    {item.assigned ? item.title : 'Unassigned Slot'}
                  </p>
                </div>
                <div className="flex items-center justify-between text-[10px] text-[#777B98]">
                  <span>{formatDecDisplayDate(item.day, { short: true })}</span>
                  {item.assigned && <DifficultyBadge difficulty={item.difficulty} size="sm" />}
                </div>
              </div>
            ))}
          </div>
        </section>
      ) : viewMode === 'pool' ? (
        /* Unassigned Problem Pool Queue */
        <section className="card-surface overflow-hidden rounded-3xl">
          <div className="border-b border-[#E9E9F2] bg-[#F6F7FC] px-5 py-4 text-xs">
            <h3 className="text-sm font-extrabold text-[#252640]">
              Unassigned Problem Pool ({poolChallenges?.length || 0})
            </h3>
            <p className="mt-0.5 text-[#777B98]">
              Valid problems queued beyond the competition window or created in the Pool. Assign any pooled problem to an open or upcoming slot using Replace/Assign.
            </p>
          </div>
          {!poolChallenges || poolChallenges.length === 0 ? (
            <div className="p-10 text-center text-xs text-[#777B98]">
              No problems currently waiting in the Problem Pool.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-left text-xs">
                <thead>
                  <tr className="border-b border-[#E9E9F2] bg-[#F6F7FC] text-[11px] font-extrabold uppercase text-[#777B98]">
                    <th className="px-5 py-3">Order</th>
                    <th className="px-5 py-3">Problem &amp; LeetCode Reference</th>
                    <th className="px-5 py-3">Difficulty</th>
                    <th className="px-5 py-3">Topic</th>
                    <th className="px-5 py-3 text-right">Quick Assign</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E9E9F2]">
                  {poolChallenges.map((poolItem, idx) => {
                    const firstOpenSlot = schedule.find((s) => !s.assigned);
                    return (
                      <tr key={poolItem.id} className="hover:bg-[#F6F7FC]/75">
                        <td className="px-5 py-3 font-extrabold text-[#1D5FA8]">
                          #{poolItem.poolOrder ?? idx + 1}
                        </td>
                        <td className="px-5 py-3">
                          <p className="font-bold text-[#252640]">{poolItem.title}</p>
                          {poolItem.leetcodeUrl && (
                            <a
                              href={poolItem.leetcodeUrl}
                              target="_blank"
                              rel="noreferrer"
                              className="mt-0.5 inline-flex items-center gap-1 text-[11px] font-semibold text-[#7357E8] hover:underline"
                            >
                              {poolItem.leetcodeUrl}
                              <ExternalLink className="h-3 w-3" />
                            </a>
                          )}
                        </td>
                        <td className="px-5 py-3">
                          <DifficultyBadge difficulty={poolItem.difficulty} size="sm" />
                        </td>
                        <td className="px-5 py-3 font-semibold text-[#525573]">
                          {poolItem.topic || 'General'}
                        </td>
                        <td className="px-5 py-3 text-right">
                          {firstOpenSlot ? (
                            <button
                              type="button"
                              onClick={async () => {
                                const res = await replaceUpcomingDayChallenge(firstOpenSlot.day, {
                                  sourceChallengeId: poolItem.id,
                                });
                                if (res.ok) {
                                  toast.success(
                                    `Assigned "${poolItem.title}" from Pool to Day ${firstOpenSlot.day}!`
                                  );
                                } else {
                                  toast.error(res.error);
                                }
                              }}
                              className="inline-flex items-center gap-1 rounded-lg bg-[#EEE9FF] px-3 py-1.5 font-bold text-[#5741C8] hover:bg-[#E2DAFF]"
                            >
                              <Plus className="h-3.5 w-3.5" /> Assign to Day {firstOpenSlot.day}
                            </button>
                          ) : (
                            <span className="text-[11px] font-semibold text-[#777B98]">
                              All {totalDays} days assigned
                            </span>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>
      ) : (
        /* Excel Import History */
        <section className="card-surface overflow-hidden rounded-3xl">
          <div className="border-b border-[#E9E9F2] bg-[#F6F7FC] px-5 py-4 text-xs">
            <h3 className="text-sm font-extrabold text-[#252640]">
              Excel Import History ({importHistory?.length || 0})
            </h3>
            <p className="mt-0.5 text-[#777B98]">
              Complete record of bulk workbook imports, assigned days, pooled excess rows, and remaining missing slots.
            </p>
          </div>
          {!importHistory || importHistory.length === 0 ? (
            <div className="p-10 text-center text-xs text-[#777B98]">
              No Excel workbooks have been imported yet.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-left text-xs">
                <thead>
                  <tr className="border-b border-[#E9E9F2] bg-[#F6F7FC] text-[11px] font-extrabold uppercase text-[#777B98]">
                    <th className="px-5 py-3">Workbook File</th>
                    <th className="px-5 py-3">Imported By</th>
                    <th className="px-5 py-3">Assigned</th>
                    <th className="px-5 py-3">Pooled</th>
                    <th className="px-5 py-3">Skipped</th>
                    <th className="px-5 py-3">Missing Slots After</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E9E9F2]">
                  {importHistory.map((batch) => (
                    <tr key={batch.id} className="hover:bg-[#F6F7FC]/75">
                      <td className="px-5 py-3 font-bold text-[#252640]">
                        {batch.filename}
                        <span className="block text-[10px] font-normal text-[#777B98]">
                          {batch.created_at}
                        </span>
                      </td>
                      <td className="px-5 py-3 font-semibold text-[#5741C8]">
                        {batch.admin_name}
                      </td>
                      <td className="px-5 py-3 font-extrabold text-[#1E8E68]">
                        {batch.assigned_count}
                      </td>
                      <td className="px-5 py-3 font-extrabold text-[#1D5FA8]">
                        {batch.pooled_count}
                      </td>
                      <td className="px-5 py-3 font-semibold text-[#777B98]">
                        {(batch.skipped_conflicts_count ?? 0) + (batch.skipped_invalid_count ?? 0)}
                      </td>
                      <td className="px-5 py-3 font-bold text-[#A26E00]">
                        {batch.missing_slots_remaining}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}

      {/* Create/Edit/Override Modal */}
      {modalState && modalState.mode && modalState.mode !== 'replace' && (
        <ProblemEditorModal
          mode={modalState.mode}
          dayItem={modalState.dayItem}
          schedule={schedule}
          onClose={() => setModalState(null)}
          onCreate={createProblem}
          onEdit={editProblem}
        />
      )}

      {/* Upcoming Challenge Replace Modal */}
      {modalState && modalState.mode === 'replace' && (
        <ReplaceChallengeModal
          dayItem={modalState.dayItem}
          poolChallenges={poolChallenges || []}
          onClose={() => setModalState(null)}
          onReplace={replaceUpcomingDayChallenge}
        />
      )}

      {excelModalOpen && (
        <ExcelBulkUploadModal
          settings={settings}
          totalDays={totalDays}
          onClose={() => setExcelModalOpen(false)}
          onDownloadTemplate={downloadExcelTemplate}
          onPreview={previewExcelBulkUpload}
          onCommit={commitExcelBulkUpload}
        />
      )}

      {truncateModalOpen && (
        <TruncateProblemsModal
          isOpen={truncateModalOpen}
          onClose={() => setTruncateModalOpen(false)}
          onExecuteTruncate={truncateProblems}
          futureCount={
            schedule.filter(
              (d) =>
                d.assigned &&
                (windowState === 'pre_season' ? d.day >= 1 : d.day > currentCompDay)
            ).length
          }
          totalScheduledAndPoolCount={
            schedule.filter((d) => d.assigned).length + (poolChallenges?.length || 0)
          }
          onCompleted={(result) => setLastTruncateResult(result)}
        />
      )}
    </div>
  );
}

function ProblemEditorModal({ mode, dayItem, schedule, onClose, onCreate, onEdit }) {
  const isOverride = mode === 'override';
  const isCreate = mode === 'create';

  const [day, setDay] = useState(
    dayItem?.day !== undefined && dayItem?.day !== null ? String(dayItem.day) : 'auto'
  );
  const [title, setTitle] = useState(dayItem?.title || '');
  const [leetcodeUrl, setLeetcodeUrl] = useState(dayItem?.leetcodeUrl || '');
  const [difficulty, setDifficulty] = useState(dayItem?.difficulty || 'Medium');
  const [topic, setTopic] = useState(dayItem?.topic || '');
  const [summary, setSummary] = useState(dayItem?.summary || '');
  const [descriptionTab, setDescriptionTab] = useState('write'); // 'write' | 'preview'
  const [inputFormat, setInputFormat] = useState(dayItem?.inputFormat || '');
  const [outputFormat, setOutputFormat] = useState(dayItem?.outputFormat || '');
  const [constraintsText, setConstraintsText] = useState(dayItem?.constraintsText || '');
  const [examples, setExamples] = useState(
    Array.isArray(dayItem?.examples) && dayItem.examples.length > 0 ? dayItem.examples : []
  );
  const [supportedLanguages, setSupportedLanguages] = useState(
    Array.isArray(dayItem?.supportedLanguages) && dayItem.supportedLanguages.length > 0
      ? dayItem.supportedLanguages
      : SUPPORTED_LANGUAGES.map((l) => l.id)
  );
  const [starterCode, setStarterCode] = useState(
    dayItem?.starterCode && typeof dayItem.starterCode === 'object' ? { ...dayItem.starterCode } : {}
  );
  const [activeStarterLang, setActiveStarterLang] = useState('python3');
  const [internalNotes, setInternalNotes] = useState(dayItem?.internalNotes || '');
  const [scheduleStatus, setScheduleStatus] = useState(
    dayItem?.status === 'draft' ? 'draft' : 'scheduled'
  );
  const [overrideReason, setOverrideReason] = useState('');
  const [confirmedOverride, setConfirmedOverride] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');

    if (isCreate) {
      const saveToPool = day === 'pool';
      const numericDay = day === 'auto' || day === 'pool' ? null : Number(day);
      const res = await onCreate({
        day: numericDay,
        saveToPool,
        title,
        leetcodeUrl,
        difficulty,
        topic,
        summary,
        inputFormat,
        outputFormat,
        constraintsText,
        examples,
        supportedLanguages,
        starterCode,
        internalNotes,
        scheduleStatus,
      });
      if (!res.ok) {
        setError(res.error);
        return;
      }
      const createdDay = res.challenge?.day_number;
      toast.success(
        saveToPool
          ? 'Saved problem to Problem Pool!'
          : createdDay
          ? `Scheduled problem for Day ${createdDay}!`
          : 'Problem saved!'
      );
      onClose();
      return;
    }

    if (isOverride && !confirmedOverride) {
      setError('Please check the confirmation box to authorize overriding a published/past day.');
      return;
    }

    const res = await onEdit(
      Number(day),
      {
        title,
        leetcodeUrl,
        difficulty,
        topic,
        summary,
        inputFormat,
        outputFormat,
        constraintsText,
        examples,
        supportedLanguages,
        starterCode,
        internalNotes,
        scheduleStatus: isOverride ? null : scheduleStatus,
      },
      { overrideReason, override: isOverride }
    );
    if (!res.ok) {
      setError(res.error);
      return;
    }
    toast.success(isOverride ? `Override saved for Day ${day} (logged in Audit Logs).` : `Updated Day ${day}.`);
    onClose();
  };

  return (
    <AnimatePresence>
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        className="fixed inset-0 z-50 flex items-center justify-center bg-[#252640]/40 p-4 backdrop-blur-xs"
        onClick={onClose}
      >
        <motion.div
          initial={{ opacity: 0, scale: 0.95, y: 12 }}
          animate={{ opacity: 1, scale: 1, y: 0 }}
          onClick={(e) => e.stopPropagation()}
          className="relative max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-3xl border border-[#E9E9F2] bg-white p-6 shadow-2xl sm:p-7"
        >
          <button
            type="button"
            onClick={onClose}
            className="absolute top-5 right-5 rounded-xl p-1.5 text-[#777B98] hover:bg-[#F0F1FA]"
          >
            <X className="h-5 w-5" />
          </button>

          <div className="flex items-center gap-2">
            <Calendar className="h-5 w-5 text-[#7357E8]" />
            <h3 className="text-lg font-extrabold text-[#252640]">
              {isCreate
                ? 'Schedule Daily Problem'
                : isOverride
                ? `Exceptional Override • Day ${day}`
                : `Edit Upcoming Problem • Day ${day}`}
            </h3>
          </div>

          {isOverride && (
            <div className="mt-3 rounded-2xl border border-[#FFC7C4] bg-[#FFEBE9] p-3.5 text-xs text-[#9F332F]">
              <p className="font-extrabold text-[#C8433E]">
                Warning: Modifying a Published or Past Challenge
              </p>
              <p className="mt-0.5">
                Day {day} has already started or completed. Changes require a mandatory reason and
                are permanently recorded in Audit Logs.
              </p>
            </div>
          )}

          {error && (
            <div className="mt-4 rounded-xl border border-[#FFC7C4] bg-[#FFEBE9] px-4 py-2.5 text-xs font-bold text-[#C8433E]">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="mt-4 space-y-3.5 text-xs">
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="mb-1 block font-bold text-[#252640]">Assignment Target</label>
                {isCreate ? (
                  <select
                    value={day}
                    onChange={(e) => setDay(e.target.value)}
                    className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 font-bold outline-none focus:border-[#7357E8]"
                  >
                    <option value="auto">Auto-Assign Next Open Competition Day</option>
                    <option value="pool">Save to Problem Pool (Unassigned Queue)</option>
                    {schedule.map((slot) => (
                      <option key={slot.day} value={String(slot.day)}>
                        Day {slot.day} ({getDecDateString(slot.day)}){slot.assigned ? ' — Assigned' : ''}
                      </option>
                    ))}
                  </select>
                ) : (
                  <input
                    type="text"
                    disabled
                    value={`Day ${day} (${getDecDateString(day)})`}
                    className="w-full cursor-not-allowed rounded-xl border border-[#E9E9F2] bg-[#F0F1FA] px-3 py-2 font-bold text-[#777B98]"
                  />
                )}
              </div>

              <div>
                <label className="mb-1 block font-bold text-[#252640]">Difficulty</label>
                <select
                  value={difficulty}
                  onChange={(e) => setDifficulty(e.target.value)}
                  className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 font-bold outline-none focus:border-[#7357E8]"
                >
                  <option value="Easy">Easy</option>
                  <option value="Medium">Medium</option>
                  <option value="Hard">Hard</option>
                </select>
              </div>
            </div>

            <div>
              <label className="mb-1 block font-bold text-[#252640]">Problem Title</label>
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g. Koko Eating Bananas"
                className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 outline-none focus:border-[#7357E8] focus:bg-white"
              />
            </div>

            <div>
              <label className="mb-1 block font-bold text-[#252640]">LeetCode Problem URL</label>
              <input
                type="url"
                value={leetcodeUrl}
                onChange={(e) => setLeetcodeUrl(e.target.value)}
                placeholder="https://leetcode.com/problems/koko-eating-bananas/"
                className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 outline-none focus:border-[#7357E8] focus:bg-white"
              />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="mb-1 block font-bold text-[#252640]">Topic / Pattern</label>
                <input
                  type="text"
                  value={topic}
                  onChange={(e) => setTopic(e.target.value)}
                  placeholder="Binary Search"
                  className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 outline-none focus:border-[#7357E8]"
                />
              </div>

              {!isOverride && (
                <div>
                  <label className="mb-1 block font-bold text-[#252640]">Schedule Status</label>
                  <select
                    value={scheduleStatus}
                    onChange={(e) => setScheduleStatus(e.target.value)}
                    className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 font-bold outline-none focus:border-[#7357E8]"
                  >
                    <option value="scheduled">Scheduled (Auto-Publish on Date)</option>
                    <option value="draft">Draft (Hold Internally)</option>
                  </select>
                </div>
              )}
            </div>

            <div>
              <div className="mb-1 flex items-center justify-between gap-2">
                <label className="font-bold text-[#252640]">
                  Problem Statement (Markdown, Code &amp; Math Supported)
                </label>
                <div className="inline-flex rounded-lg border border-[#E9E9F2] bg-[#F6F7FC] p-0.5 text-[11px] font-bold">
                  <button
                    type="button"
                    onClick={() => setDescriptionTab('write')}
                    className={`rounded-md px-2.5 py-0.5 ${
                      descriptionTab === 'write' ? 'bg-white text-[#5741C8] shadow-2xs' : 'text-[#777B98]'
                    }`}
                  >
                    Write
                  </button>
                  <button
                    type="button"
                    onClick={() => setDescriptionTab('preview')}
                    className={`rounded-md px-2.5 py-0.5 ${
                      descriptionTab === 'preview' ? 'bg-white text-[#5741C8] shadow-2xs' : 'text-[#777B98]'
                    }`}
                  >
                    Preview
                  </button>
                </div>
              </div>
              {descriptionTab === 'write' ? (
                <textarea
                  rows={4}
                  value={summary}
                  onChange={(e) => setSummary(e.target.value)}
                  placeholder="Supports Markdown (**bold**, `inline code`, fenced ```python code blocks, lists, and $O(n)$ math)..."
                  className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 font-mono text-[11px] outline-none focus:border-[#7357E8]"
                />
              ) : (
                <div className="min-h-[96px] rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] p-3">
                  <MarkdownContent content={summary || '_Nothing to preview yet._'} className="text-xs" />
                </div>
              )}
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div>
                <label className="mb-1 block font-bold text-[#252640]">Input Format</label>
                <textarea
                  rows={2}
                  value={inputFormat}
                  onChange={(e) => setInputFormat(e.target.value)}
                  placeholder="Optional input structure description..."
                  className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 outline-none focus:border-[#7357E8]"
                />
              </div>
              <div>
                <label className="mb-1 block font-bold text-[#252640]">Output Format</label>
                <textarea
                  rows={2}
                  value={outputFormat}
                  onChange={(e) => setOutputFormat(e.target.value)}
                  placeholder="Optional expected output format..."
                  className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 outline-none focus:border-[#7357E8]"
                />
              </div>
            </div>

            <div>
              <label className="mb-1 block font-bold text-[#252640]">Constraints</label>
              <textarea
                rows={2}
                value={constraintsText}
                onChange={(e) => setConstraintsText(e.target.value)}
                placeholder="e.g. 1 <= nums.length <= 10^5"
                className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 font-mono outline-none focus:border-[#7357E8]"
              />
            </div>

            {/* Examples Builder */}
            <div className="rounded-2xl border border-[#E9E9F2] bg-[#F6F7FC] p-3.5">
              <div className="flex items-center justify-between gap-2">
                <span className="font-bold text-[#252640]">
                  Examples ({examples.length})
                </span>
                <button
                  type="button"
                  onClick={() =>
                    setExamples((prev) => [...prev, { input: '', output: '', explanation: '' }])
                  }
                  className="inline-flex items-center gap-1 rounded-lg bg-[#EEE9FF] px-2.5 py-1 text-[11px] font-extrabold text-[#5741C8]"
                >
                  <Plus className="h-3 w-3" /> Add Example
                </button>
              </div>
              {examples.length > 0 && (
                <div className="mt-2.5 space-y-2">
                  {examples.map((ex, idx) => (
                    <div
                      key={idx}
                      className="grid grid-cols-1 gap-2 rounded-xl border border-[#E9E9F2] bg-white p-2.5 sm:grid-cols-12"
                    >
                      <input
                        type="text"
                        value={ex.input || ''}
                        onChange={(e) =>
                          setExamples((prev) =>
                            prev.map((row, r) => (r === idx ? { ...row, input: e.target.value } : row))
                          )
                        }
                        placeholder="Input"
                        className="rounded-lg border border-[#E9E9F2] px-2 py-1 font-mono sm:col-span-5"
                      />
                      <input
                        type="text"
                        value={ex.output || ''}
                        onChange={(e) =>
                          setExamples((prev) =>
                            prev.map((row, r) => (r === idx ? { ...row, output: e.target.value } : row))
                          )
                        }
                        placeholder="Output"
                        className="rounded-lg border border-[#E9E9F2] px-2 py-1 font-mono sm:col-span-3"
                      />
                      <input
                        type="text"
                        value={ex.explanation || ''}
                        onChange={(e) =>
                          setExamples((prev) =>
                            prev.map((row, r) =>
                              r === idx ? { ...row, explanation: e.target.value } : row
                            )
                          )
                        }
                        placeholder="Explanation (optional)"
                        className="rounded-lg border border-[#E9E9F2] px-2 py-1 sm:col-span-3"
                      />
                      <button
                        type="button"
                        onClick={() => setExamples((prev) => prev.filter((_, r) => r !== idx))}
                        className="text-center font-bold text-[#C8433E] sm:col-span-1"
                      >
                        ×
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Enabled Arena Languages + Per-Language Starter Template */}
            <div className="rounded-2xl border border-[#E9E9F2] bg-[#F6F7FC] p-3.5 space-y-2.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-bold text-[#252640]">
                  Allowed Coding Arena Languages
                </span>
                <div className="flex flex-wrap gap-2">
                  {SUPPORTED_LANGUAGES.map((lang) => {
                    const checked = supportedLanguages.includes(lang.id);
                    return (
                      <label
                        key={lang.id}
                        className={`flex cursor-pointer items-center gap-1.5 rounded-lg border px-2.5 py-1 text-[11px] font-bold ${
                          checked
                            ? 'border-[#7357E8] bg-[#EEE9FF] text-[#5741C8]'
                            : 'border-[#E9E9F2] bg-white text-[#777B98]'
                        }`}
                      >
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={(e) => {
                            if (e.target.checked) {
                              setSupportedLanguages((prev) => [...prev, lang.id]);
                            } else if (supportedLanguages.length > 1) {
                              setSupportedLanguages((prev) => prev.filter((id) => id !== lang.id));
                            } else {
                              toast.error('At least one language must remain enabled.');
                            }
                          }}
                          className="accent-[#7357E8]"
                        />
                        {lang.label}
                      </label>
                    );
                  })}
                </div>
              </div>

              <div>
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[11px] font-bold text-[#525573]">
                    Starter Code Template (Optional Override)
                  </span>
                  <select
                    value={activeStarterLang}
                    onChange={(e) => setActiveStarterLang(e.target.value)}
                    className="rounded-lg border border-[#E9E9F2] bg-white px-2 py-1 text-[11px] font-bold"
                  >
                    {SUPPORTED_LANGUAGES.map((l) => (
                      <option key={l.id} value={l.id}>
                        {l.label}
                      </option>
                    ))}
                  </select>
                </div>
                <textarea
                  rows={3}
                  value={starterCode[activeStarterLang] || ''}
                  onChange={(e) =>
                    setStarterCode((prev) => ({
                      ...prev,
                      [activeStarterLang]: e.target.value,
                    }))
                  }
                  placeholder={`Optional ${activeStarterLang} starter template for Coding Arena...`}
                  className="mt-1.5 w-full rounded-xl border border-[#E9E9F2] bg-white px-3 py-2 font-mono text-[11px] outline-none focus:border-[#7357E8]"
                />
              </div>
            </div>

            <div>
              <label className="mb-1 block font-bold text-[#252640]">
                Internal Club Notes (Admin Only)
              </label>
              <input
                type="text"
                value={internalNotes}
                onChange={(e) => setInternalNotes(e.target.value)}
                placeholder="Optional editorial or reviewer notes"
                className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 outline-none focus:border-[#7357E8]"
              />
            </div>

            {isOverride && (
              <div className="space-y-2.5 rounded-2xl border border-[#FFC7C4] bg-[#FFEBE9]/50 p-3.5">
                <div>
                  <label className="mb-1 block font-bold text-[#C8433E]">
                    Mandatory Override Reason
                  </label>
                  <input
                    type="text"
                    value={overrideReason}
                    onChange={(e) => setOverrideReason(e.target.value)}
                    placeholder="e.g. Fixed broken LeetCode URL slug"
                    className="w-full rounded-xl border border-[#FFC7C4] bg-white px-3 py-2 outline-none focus:border-[#C8433E]"
                  />
                </div>
                <label className="flex items-center gap-2 font-bold text-[#9F332F]">
                  <input
                    type="checkbox"
                    checked={confirmedOverride}
                    onChange={(e) => setConfirmedOverride(e.target.checked)}
                    className="accent-[#C8433E]"
                  />
                  Confirm exceptional override (will be recorded in Audit Logs)
                </label>
              </div>
            )}

            <div className="flex items-center justify-end gap-2.5 pt-2">
              <button
                type="button"
                onClick={onClose}
                className="rounded-xl border border-[#E9E9F2] px-4 py-2 font-bold text-[#525573] hover:bg-[#F6F7FC]"
              >
                Cancel
              </button>
              <button
                type="submit"
                className={`inline-flex items-center gap-1.5 rounded-xl px-5 py-2 font-bold text-white shadow-sm ${
                  isOverride ? 'bg-[#C8433E] hover:brightness-95' : 'btn-primary-gradient'
                }`}
              >
                <CheckCircle2 className="h-4 w-4" />
                {isCreate ? 'Save Problem' : isOverride ? 'Confirm Override' : 'Update Problem'}
              </button>
            </div>
          </form>
        </motion.div>
      </motion.div>
    </AnimatePresence>
  );
}

function ReplaceChallengeModal({ dayItem, poolChallenges, onClose, onReplace }) {
  const [sourceMode, setSourceMode] = useState(poolChallenges.length > 0 ? 'pool' : 'new');
  const [selectedPoolId, setSelectedPoolId] = useState(poolChallenges[0]?.id || '');
  const [title, setTitle] = useState('');
  const [leetcodeUrl, setLeetcodeUrl] = useState('');
  const [difficulty, setDifficulty] = useState('Medium');
  const [topic, setTopic] = useState('');
  const [summary, setSummary] = useState('');
  const [hint, setHint] = useState('');
  const [confirmed, setConfirmed] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    if (!confirmed) {
      setError('Please confirm that you want to replace this scheduled challenge.');
      return;
    }
    if (sourceMode === 'pool' && !selectedPoolId) {
      setError('Please select a problem from the Problem Pool.');
      return;
    }
    if (sourceMode === 'new' && (!title.trim() || !leetcodeUrl.trim() || !summary.trim())) {
      setError('Replacement problem title, LeetCode URL (admin only), and description are required.');
      return;
    }

    setSaving(true);
    const res = await onReplace(
      dayItem.day,
      sourceMode === 'pool'
        ? { sourceChallengeId: selectedPoolId }
        : {
            title: title.trim(),
            leetcodeUrl: leetcodeUrl.trim() || undefined,
            difficulty,
            topic: topic.trim() || 'Algorithms',
            summary: summary.trim(),
            hint: hint.trim() || undefined,
          }
    );
    setSaving(false);

    if (!res.ok) {
      setError(res.error || 'Failed to replace upcoming challenge.');
      return;
    }
    toast.success(`Replaced Day ${dayItem.day} problem cleanly!`);
    onClose();
  };

  return (
    <AnimatePresence>
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        className="fixed inset-0 z-50 flex items-center justify-center bg-[#252640]/45 p-4 backdrop-blur-xs"
        onClick={onClose}
      >
        <motion.div
          initial={{ opacity: 0, scale: 0.95, y: 12 }}
          animate={{ opacity: 1, scale: 1, y: 0 }}
          onClick={(e) => e.stopPropagation()}
          className="relative max-h-[90vh] w-full max-w-xl overflow-y-auto rounded-3xl border border-[#E9E9F2] bg-white p-6 shadow-2xl sm:p-7 text-xs"
        >
          <button
            type="button"
            onClick={onClose}
            className="absolute top-5 right-5 rounded-xl p-1.5 text-[#777B98] hover:bg-[#F0F1FA]"
          >
            <X className="h-5 w-5" />
          </button>

          <div className="flex items-center gap-2">
            <RefreshCw className="h-5 w-5 text-[#7357E8]" />
            <h3 className="text-lg font-extrabold text-[#252640]">
              Replace Upcoming Problem • Day {dayItem.day}
            </h3>
          </div>

          <div className="mt-3 rounded-2xl border border-[#FDE29B] bg-[#FFF5D9] p-3.5 text-[#8A5D00]">
            <p className="font-extrabold">Currently Scheduled: {dayItem.title}</p>
            <p className="mt-1">
              Replacing this upcoming problem will move the previous entry back to the Problem Pool (or safely archive it if historical records exist). Existing dates for all other days remain untouched.
            </p>
          </div>

          {error && (
            <div className="mt-3 rounded-xl border border-[#FFC7C4] bg-[#FFEBE9] px-4 py-2.5 font-bold text-[#C8433E]">
              {error}
            </div>
          )}

          <div className="mt-4 flex gap-2">
            <button
              type="button"
              onClick={() => setSourceMode('pool')}
              className={`flex-1 rounded-xl border px-3 py-2 font-bold ${
                sourceMode === 'pool'
                  ? 'border-[#7357E8] bg-[#EEE9FF] text-[#5741C8]'
                  : 'border-[#E9E9F2] bg-[#F6F7FC] text-[#525573]'
              }`}
            >
              Choose from Pool ({poolChallenges.length})
            </button>
            <button
              type="button"
              onClick={() => setSourceMode('new')}
              className={`flex-1 rounded-xl border px-3 py-2 font-bold ${
                sourceMode === 'new'
                  ? 'border-[#7357E8] bg-[#EEE9FF] text-[#5741C8]'
                  : 'border-[#E9E9F2] bg-[#F6F7FC] text-[#525573]'
              }`}
            >
              Enter New Problem
            </button>
          </div>

          <form onSubmit={handleSubmit} className="mt-4 space-y-3.5">
            {sourceMode === 'pool' ? (
              <div>
                <label className="mb-1 block font-bold text-[#252640]">
                  Select Replacement from Problem Pool
                </label>
                {poolChallenges.length === 0 ? (
                  <p className="rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] p-3 text-[#777B98]">
                    Problem Pool is empty. Switch to &ldquo;Enter New Problem&rdquo; above.
                  </p>
                ) : (
                  <select
                    value={selectedPoolId}
                    onChange={(e) => setSelectedPoolId(e.target.value)}
                    className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 font-bold outline-none focus:border-[#7357E8]"
                  >
                    {poolChallenges.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.title} ({p.difficulty} • {p.topic || 'General'})
                      </option>
                    ))}
                  </select>
                )}
              </div>
            ) : (
              <>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="mb-1 block font-bold text-[#252640]">Problem Title</label>
                    <input
                      type="text"
                      value={title}
                      onChange={(e) => setTitle(e.target.value)}
                      placeholder="Replacement title..."
                      className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 outline-none focus:border-[#7357E8]"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block font-bold text-[#252640]">Difficulty</label>
                    <select
                      value={difficulty}
                      onChange={(e) => setDifficulty(e.target.value)}
                      className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 font-bold outline-none focus:border-[#7357E8]"
                    >
                      <option value="Easy">Easy</option>
                      <option value="Medium">Medium</option>
                      <option value="Hard">Hard</option>
                    </select>
                  </div>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="mb-1 block font-bold text-[#252640]">
                      Admin LeetCode URL
                    </label>
                    <input
                      type="url"
                      value={leetcodeUrl}
                      onChange={(e) => setLeetcodeUrl(e.target.value)}
                      placeholder="https://leetcode.com/problems/..."
                      className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 outline-none focus:border-[#7357E8]"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block font-bold text-[#252640]">Topic</label>
                    <input
                      type="text"
                      value={topic}
                      onChange={(e) => setTopic(e.target.value)}
                      placeholder="Dynamic Programming"
                      className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 outline-none focus:border-[#7357E8]"
                    />
                  </div>
                </div>
                <div>
                  <label className="mb-1 block font-bold text-[#252640]">
                    Problem Statement (Markdown Supported)
                  </label>
                  <textarea
                    rows={3}
                    value={summary}
                    onChange={(e) => setSummary(e.target.value)}
                    placeholder="Full problem statement for Coding Arena..."
                    className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 outline-none focus:border-[#7357E8]"
                  />
                </div>
                <div>
                  <label className="mb-1 block font-bold text-[#252640]">Hint (Optional)</label>
                  <input
                    type="text"
                    value={hint}
                    onChange={(e) => setHint(e.target.value)}
                    placeholder="Strategy hint..."
                    className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 outline-none focus:border-[#7357E8]"
                  />
                </div>
              </>
            )}

            <label className="flex cursor-pointer items-center gap-2 rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] p-3 font-bold text-[#252640]">
              <input
                type="checkbox"
                checked={confirmed}
                onChange={(e) => setConfirmed(e.target.checked)}
                className="accent-[#7357E8]"
              />
              I confirm replacing Day {dayItem.day}&apos;s scheduled problem.
            </label>

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={onClose}
                className="rounded-xl border border-[#E9E9F2] px-4 py-2 font-bold text-[#525573]"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={saving}
                className="inline-flex items-center gap-1.5 rounded-xl btn-primary-gradient px-5 py-2 font-bold text-white shadow-sm disabled:opacity-50"
              >
                <RefreshCw className="h-4 w-4" />
                {saving ? 'Replacing...' : 'Confirm Replacement'}
              </button>
            </div>
          </form>
        </motion.div>
      </motion.div>
    </AnimatePresence>
  );
}
