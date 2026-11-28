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
  Search,
  ShieldAlert,
  Trash2,
  X,
} from 'lucide-react';
import { useMemo, useState } from 'react';
import { toast } from 'sonner';
import { DifficultyBadge } from '../../components/common/StatusBadge';
import { formatDecDisplayDate, getDecDateString } from '../../utils/dates';
import { hasPermission, PERMISSIONS } from '../../utils/permissions';
import { useAdminAuth } from '../auth/AdminAuthContext';
import { ExcelBulkUploadModal } from '../components/ExcelBulkUploadModal';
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
    settings,
    schedule,
    createProblem,
    editProblem,
    deleteProblem,
    downloadExcelTemplate,
    previewExcelBulkUpload,
    commitExcelBulkUpload,
  } = useAdminData();

  const [viewMode, setViewMode] = useState('table'); // 'table' | 'calendar'
  const [statusFilter, setStatusFilter] = useState('all');
  const [search, setSearch] = useState('');
  const [modalState, setModalState] = useState(null); // { mode: 'create' | 'edit' | 'override', dayItem }
  const [excelModalOpen, setExcelModalOpen] = useState(false);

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
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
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
        <div className="col-span-2 rounded-2xl border border-[#FDE29B] bg-[#FFF5D9]/80 p-4 sm:col-span-1">
          <p className="text-[11px] font-bold uppercase text-[#A26E00]">Missing Slots</p>
          <p className="mt-1 text-2xl font-extrabold text-[#A26E00]">{summary.missing}</p>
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

            <div className="inline-flex rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] p-1 text-xs font-bold">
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
          </div>
        </div>
      </section>

      {schedule.every((d) => !d.assigned) && (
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

      {/* Schedule Table View */}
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
      ) : (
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
      )}

      {/* Modal */}
      {modalState && modalState.mode && (
        <ProblemEditorModal
          mode={modalState.mode}
          dayItem={modalState.dayItem}
          schedule={schedule}
          onClose={() => setModalState(null)}
          onCreate={createProblem}
          onEdit={editProblem}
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
    </div>
  );
}

function ProblemEditorModal({ mode, dayItem, schedule, onClose, onCreate, onEdit }) {
  const isOverride = mode === 'override';
  const isCreate = mode === 'create';

  const [day, setDay] = useState(dayItem?.day || 13);
  const [title, setTitle] = useState(dayItem?.title || '');
  const [leetcodeUrl, setLeetcodeUrl] = useState(dayItem?.leetcodeUrl || '');
  const [difficulty, setDifficulty] = useState(dayItem?.difficulty || 'Medium');
  const [topic, setTopic] = useState(dayItem?.topic || '');
  const [summary, setSummary] = useState(dayItem?.summary || '');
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
      const res = await onCreate({
        day,
        title,
        leetcodeUrl,
        difficulty,
        topic,
        summary,
        internalNotes,
        scheduleStatus,
      });
      if (!res.ok) {
        setError(res.error);
        return;
      }
      toast.success(`Scheduled problem for Day ${day}!`);
      onClose();
      return;
    }

    if (isOverride && !confirmedOverride) {
      setError('Please check the confirmation box to authorize overriding a published/past day.');
      return;
    }

    const res = await onEdit(
      day,
      {
        title,
        leetcodeUrl,
        difficulty,
        topic,
        summary,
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
          className="relative max-h-[90vh] w-full max-w-xl overflow-y-auto rounded-3xl border border-[#E9E9F2] bg-white p-6 shadow-2xl sm:p-7"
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
                <label className="mb-1 block font-bold text-[#252640]">Competition Day</label>
                {isCreate ? (
                  <select
                    value={day}
                    onChange={(e) => setDay(Number(e.target.value))}
                    className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 font-bold outline-none focus:border-[#7357E8]"
                  >
                    {schedule.map((slot) => (
                      <option key={slot.day} value={slot.day}>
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
              <label className="mb-1 block font-bold text-[#252640]">
                Student-Visible Summary (Released on Assigned Date)
              </label>
              <textarea
                rows={2}
                value={summary}
                onChange={(e) => setSummary(e.target.value)}
                placeholder="Brief summary shown to students once this day unlocks..."
                className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 outline-none focus:border-[#7357E8]"
              />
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
                {isCreate ? 'Save Schedule' : isOverride ? 'Confirm Override' : 'Update Problem'}
              </button>
            </div>
          </form>
        </motion.div>
      </motion.div>
    </AnimatePresence>
  );
}
