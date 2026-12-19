import {
  AlertTriangle,
  CheckCircle2,
  DatabaseZap,
  Lock,
  Save,
  Settings,
  ShieldCheck,
  Trash2,
} from 'lucide-react';
import { useEffect, useState } from 'react';
import { toast } from 'sonner';
import { formatCompetitionCountdownText, getCompetitionCountdownSummary } from '../../utils/dates';
import { SUPPORTED_LANGUAGES } from '../../utils/arenaConstants';
import { hasPermission, PERMISSIONS } from '../../utils/permissions';
import { useAdminAuth } from '../auth/AdminAuthContext';
import { useAdminData } from '../context/AdminDataContext';

function computeDurationDays(startDate, endDate) {
  if (!startDate || !endDate) return 0;
  const s = new Date(`${startDate}T00:00:00Z`);
  const e = new Date(`${endDate}T00:00:00Z`);
  if (Number.isNaN(s.getTime()) || Number.isNaN(e.getTime()) || s > e) return 0;
  return Math.round((e.getTime() - s.getTime()) / 86400000) + 1;
}

const CLEANUP_OPTIONS = {
  submissions_and_communications: {
    key: 'submissions_and_communications',
    title: 'Clear Submissions & Communications',
    buttonLabel: 'Clear Submissions & Messages',
    phrase: 'CLEAR SUBMISSIONS',
    description:
      'Deletes all student submissions, messages, announcements and their associated communication records. Student accounts, scores and other unrelated records will be preserved unless they are directly dependent on the deleted records.',
    deletedScope: [
      'All student LeetCode submissions (pending, accepted, rejected)',
      'All club announcements (draft, published, archived) & announcement/submission notifications',
      'Messages table records (if present; 0 in current schema)',
      'Submission-linked point transactions (difficulty, time bonus, recalculation), streak milestone awards & submission-derived achievements/activities (required by FK constraints & score integrity)',
    ],
    preservedScope: [
      'All student accounts & active student authentication sessions',
      'Daily login records, daily login points & standalone manual point adjustments',
      'Administrator credentials & active admin session',
      'All uploaded problems / LeetCode challenges & schedules',
      'Event settings, scoring rules, achievement definitions & audit logs',
    ],
  },
  all_student_data: {
    key: 'all_student_data',
    title: 'Clear All Student Data',
    buttonLabel: 'Clear All Student Data',
    phrase: 'DELETE ALL STUDENT DATA',
    description:
      'Deletes all student accounts and their associated competition activity, submissions, scores, messages and announcements. Administrator access, event settings and all problem records will be preserved.',
    deletedScope: [
      'All student accounts & student authentication sessions',
      'All student submissions & leaderboard snapshots',
      'All student point transactions, manual point adjustments, daily logins & streak milestone awards',
      'All unlocked student achievements, student notifications & activity feed history',
      'All announcements & messages (if applicable)',
    ],
    preservedScope: [
      'Administrator account, credentials & active admin session',
      'All uploaded problems / LeetCode challenges, URLs & schedules',
      'Competition name, tagline, dates & all Event Settings toggles',
      'All scoring configurations & version history',
      'All achievement badge definitions, Alembic migrations & historical Audit Logs',
    ],
  },
  reset_all_event_data: {
    key: 'reset_all_event_data',
    title: 'Reset All Event Data',
    subtitle: 'For fresh testing runs',
    buttonLabel: 'Reset All Event Data',
    phrase: 'RESET FOR TESTING',
    description:
      'Deletes all students, coding sessions, submissions, problem statements, announcements, messages, and audit logs for a fresh test run. Administrator credentials, event dates, settings, and scoring rules will be preserved.',
    deletedScope: [
      'All student accounts & student authentication sessions',
      'All uploaded problem statements / LeetCode challenges, URLs & schedules',
      'All student submissions, coding sessions, drafts & exit-attempt logs',
      'All point transactions, manual adjustments, daily logins, streaks & leaderboard snapshots',
      'All unlocked achievements, notifications, activity feed history, messages & announcements',
      'All historical Audit Logs',
    ],
    preservedScope: [
      'Administrator account, credentials & active admin session',
      'Event settings, competition dates & all rule toggles',
      'Scoring rules, configurations & version history',
      'Achievement badge definitions & Alembic migrations',
    ],
  },
};

export default function CompetitionSettings() {
  const { adminUser } = useAdminAuth();
  const {
    now,
    settings,
    currentCompDay,
    previewDateChange,
    updateSettings,
    executeDatabaseCleanup,
  } = useAdminData();

  const canEdit = hasPermission(adminUser, PERMISSIONS.EDIT_COMPETITION_SETTINGS, settings);
  const isPostLaunch = settings.eventStatus === 'active' || settings.eventStatus === 'completed';

  const [form, setForm] = useState({ ...settings });
  const [confirmState, setConfirmState] = useState(null); // { actionLabel, nextPatch, summary, preview, requiresReason }
  const [reasonText, setReasonText] = useState('');
  const [saving, setSaving] = useState(false);

  const [cleanupModal, setCleanupModal] = useState(null); // CLEANUP_OPTIONS[key]
  const [cleanupPhrase, setCleanupPhrase] = useState('');
  const [cleanupLoading, setCleanupLoading] = useState(false);
  const [cleanupError, setCleanupError] = useState('');
  const [lastCleanupResult, setLastCleanupResult] = useState(null);

  useEffect(() => {
    setForm({ ...settings });
  }, [settings]);

  const computedDays = computeDurationDays(form.startDate, form.endDate);
  const datesChanged =
    form.startDate !== settings.startDate || form.endDate !== settings.endDate;

  const requestSave = async (e) => {
    e.preventDefault();
    if (form.startDate > form.endDate) {
      toast.error('Start date must not be after end date.');
      return;
    }

    let preview = null;
    if (datesChanged) {
      const res = await previewDateChange(form.startDate, form.endDate);
      if (!res.ok) {
        toast.error(res.error);
        return;
      }
      preview = res.preview;
    }

    setReasonText('');
    const { eventStatus: _ignoredStatus, ...settingsPatch } = form;
    setConfirmState({
      actionLabel: datesChanged ? 'Confirm Competition Date Change' : 'Save Competition Settings',
      nextPatch: { ...settingsPatch, confirmDateChange: datesChanged },
      summary: datesChanged
        ? `Update dates from ${settings.startDate}..${settings.endDate} to ${form.startDate}..${form.endDate} (${computedDays} days).`
        : `Updated competition settings (Status: ${form.eventStatus}, Registration: ${
            form.registrationEnabled ? 'Open' : 'Closed'
          }).`,
      preview,
      requiresReason: Boolean(preview?.requires_reason),
    });
  };

  const handleLifecycleChange = (targetStatus) => {
    const label =
      targetStatus === 'active'
        ? 'Activate Decade Dash Competition'
        : 'Close Competition Season';
    setReasonText('');
    setConfirmState({
      actionLabel: label,
      nextPatch: { ...form, eventStatus: targetStatus, confirmDateChange: false },
      summary: `${label} (Day ${currentCompDay}).`,
      preview: null,
      requiresReason: false,
    });
  };

  const handleConfirmedSave = async () => {
    if (!confirmState || saving) return;
    if (confirmState.requiresReason && !reasonText.trim()) {
      toast.error('Please enter a reason for changing competition dates.');
      return;
    }
    setSaving(true);
    const res = await updateSettings(
      confirmState.nextPatch,
      reasonText.trim() || confirmState.summary
    );
    setSaving(false);
    if (!res.ok) {
      toast.error(res.error);
      return;
    }
    setForm(res.settings);
    setConfirmState(null);
    setReasonText('');
    toast.success('Competition settings updated and recorded in Audit Logs.');
  };

  const openCleanupModal = (optionKey) => {
    if (!canEdit || cleanupLoading) return;
    setCleanupModal(CLEANUP_OPTIONS[optionKey]);
    setCleanupPhrase('');
    setCleanupError('');
  };

  const handleConfirmCleanup = async () => {
    if (!cleanupModal || cleanupLoading) return;
    if (cleanupPhrase !== cleanupModal.phrase) {
      setCleanupError(`Confirmation phrase must match "${cleanupModal.phrase}" exactly.`);
      return;
    }

    setCleanupLoading(true);
    setCleanupError('');
    const res = await executeDatabaseCleanup(cleanupModal.key, cleanupPhrase);
    setCleanupLoading(false);

    if (!res.ok) {
      setCleanupError(res.error);
      toast.error(res.error);
      return;
    }

    const summary = res.result;
    setLastCleanupResult(summary);
    setCleanupModal(null);
    setCleanupPhrase('');
    toast.success(
      `Cleanup complete: ${summary?.total_deleted ?? 0} record(s) removed and recorded in Audit Logs.`
    );
  };

  return (
    <div className="space-y-6">
      {!canEdit && (
        <div className="flex items-center gap-2.5 rounded-2xl border border-[#FDE29B] bg-[#FFF5D9] px-5 py-3.5 text-xs font-bold text-[#A26E00]">
          <Lock className="h-4 w-4 shrink-0" />
          <span>Read-Only Mode: Only Super Admins may alter competition settings.</span>
        </div>
      )}

      {/* Post-launch Date Change Safeguard Notice */}
      {isPostLaunch && (
        <div className="flex items-start gap-2.5 rounded-2xl border border-[#D6CBFF] bg-[#EEE9FF]/60 px-5 py-3.5 text-xs text-[#5741C8]">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          <p className="font-semibold">
            Event status is <strong className="uppercase">{settings.eventStatus}</strong> (Day{' '}
            {currentCompDay}). Changing start or end dates triggers an impact preview and requires
            explicit Super Admin confirmation and an audit reason.
          </p>
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Main Settings Form */}
        <section className="card-surface rounded-3xl p-6 sm:p-7 lg:col-span-8">
          <div className="flex items-center gap-2 border-b border-[#E9E9F2] pb-4">
            <Settings className="h-5 w-5 text-[#7357E8]" />
            <div>
              <h2 className="text-base font-extrabold text-[#252640]">
                Event Details &amp; Safeguards
              </h2>
              <p className="text-xs text-[#777B98]">
                Timezone: Asia/Kolkata (IST) • Auto-computes active competition day
              </p>
            </div>
          </div>

          <form onSubmit={requestSave} className="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-2 text-xs">
            <div>
              <label className="mb-1 block font-bold text-[#252640]">Event Status</label>
              <input
                type="text"
                disabled
                value={(form.eventStatus || 'upcoming').toUpperCase()}
                className="w-full cursor-not-allowed rounded-xl border border-[#E9E9F2] bg-[#F0F1FA] px-3 py-2.5 font-extrabold text-[#5741C8]"
              />
            </div>

            <div>
              <label className="mb-1 block font-bold text-[#252640]">Competition Timezone</label>
              <input
                type="text"
                disabled
                value={form.timezone || 'Asia/Kolkata'}
                className="w-full cursor-not-allowed rounded-xl border border-[#E9E9F2] bg-[#F0F1FA] px-3 py-2.5 font-bold text-[#525573]"
              />
            </div>

            <div>
              <label className="mb-1 block font-bold text-[#252640]">Start Date</label>
              <input
                type="date"
                disabled={!canEdit}
                value={form.startDate}
                onChange={(e) => setForm((p) => ({ ...p, startDate: e.target.value }))}
                className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2.5 font-bold outline-none focus:border-[#7357E8] disabled:cursor-not-allowed disabled:opacity-60"
              />
            </div>

            <div>
              <label className="mb-1 block font-bold text-[#252640]">
                End Date ({computedDays} {computedDays === 1 ? 'day' : 'days'})
              </label>
              <input
                type="date"
                disabled={!canEdit}
                value={form.endDate}
                onChange={(e) => setForm((p) => ({ ...p, endDate: e.target.value }))}
                className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2.5 font-bold outline-none focus:border-[#7357E8] disabled:cursor-not-allowed disabled:opacity-60"
              />
            </div>

            <div>
              <label className="mb-1 block font-bold text-[#252640]">
                Submission Window Start (IST)
              </label>
              <input
                type="text"
                disabled
                readOnly
                value="12:00:00 AM IST"
                className="w-full cursor-not-allowed rounded-xl border border-[#E9E9F2] bg-[#F0F1FA] px-3 py-2.5 font-bold text-[#525573]"
              />
            </div>

            <div>
              <label className="mb-1 block font-bold text-[#252640]">
                Submission Window End (IST)
              </label>
              <input
                type="text"
                disabled
                readOnly
                value="11:59:59 PM IST"
                className="w-full cursor-not-allowed rounded-xl border border-[#E9E9F2] bg-[#F0F1FA] px-3 py-2.5 font-bold text-[#525573]"
              />
            </div>

            <div className="sm:col-span-2">
              <label className="mb-1 block font-bold text-[#252640]">
                Winner Announcement Period
              </label>
              <input
                type="text"
                disabled={!canEdit}
                value={form.winnerAnnouncementPeriod}
                onChange={(e) =>
                  setForm((p) => ({ ...p, winnerAnnouncementPeriod: e.target.value }))
                }
                className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2.5 outline-none disabled:opacity-60"
              />
            </div>

            <div className="sm:col-span-2 space-y-2.5 rounded-2xl bg-[#F6F7FC] p-4">
              <label className="flex cursor-pointer items-center justify-between gap-3">
                <span className="font-bold text-[#252640]">
                  Enable New Student Registration
                </span>
                <input
                  type="checkbox"
                  disabled={!canEdit}
                  checked={form.registrationEnabled}
                  onChange={(e) =>
                    setForm((p) => ({ ...p, registrationEnabled: e.target.checked }))
                  }
                  className="h-4 w-4 accent-[#7357E8]"
                />
              </label>
              <label className="flex cursor-pointer items-center justify-between gap-3">
                <span className="font-bold text-[#252640]">
                  Allow Point Adjustments
                </span>
                <input
                  type="checkbox"
                  disabled={!canEdit}
                  checked={form.allowAdminPointAdjustments}
                  onChange={(e) =>
                    setForm((p) => ({ ...p, allowAdminPointAdjustments: e.target.checked }))
                  }
                  className="h-4 w-4 accent-[#7357E8]"
                />
              </label>

              <div className="border-t border-[#E9E9F2] pt-3">
                <p className="font-bold text-[#252640]">
                  Supported Coding Arena Languages
                </p>
                <p className="mt-0.5 text-[11px] text-[#777B98]">
                  Languages enabled globally inside the Student Proctored Coding Arena (unless overridden per challenge).
                </p>
                <div className="mt-2.5 flex flex-wrap gap-2">
                  {SUPPORTED_LANGUAGES.map((lang) => {
                    const currentLangs = form.supportedLanguages || [];
                    const checked = currentLangs.includes(lang.id);
                    return (
                      <label
                        key={lang.id}
                        className={`flex cursor-pointer items-center gap-1.5 rounded-xl border px-3 py-1.5 text-xs font-bold transition ${
                          checked
                            ? 'border-[#7357E8] bg-[#EEE9FF] text-[#5741C8]'
                            : 'border-[#E9E9F2] bg-white text-[#777B98]'
                        } ${!canEdit ? 'cursor-not-allowed opacity-60' : ''}`}
                      >
                        <input
                          type="checkbox"
                          disabled={!canEdit}
                          checked={checked}
                          onChange={(e) => {
                            if (e.target.checked) {
                              setForm((p) => ({
                                ...p,
                                supportedLanguages: [...(p.supportedLanguages || []), lang.id],
                              }));
                            } else if (currentLangs.length > 1) {
                              setForm((p) => ({
                                ...p,
                                supportedLanguages: (p.supportedLanguages || []).filter(
                                  (id) => id !== lang.id
                                ),
                              }));
                            } else {
                              toast.error('At least one programming language must stay enabled.');
                            }
                          }}
                          className="h-3.5 w-3.5 accent-[#7357E8]"
                        />
                        <span>{lang.label}</span>
                      </label>
                    );
                  })}
                </div>
              </div>
            </div>

            {canEdit && (
              <div className="sm:col-span-2 flex justify-end pt-2">
                <button
                  type="submit"
                  className="inline-flex items-center gap-2 rounded-xl btn-primary-gradient px-5 py-2.5 font-bold text-white shadow-sm"
                >
                  <Save className="h-4 w-4" />
                  Save Settings
                </button>
              </div>
            )}
          </form>
        </section>

        {/* Lifecycle Controls & Preview */}
        <section className="space-y-6 lg:col-span-4">
          <div className="card-surface rounded-3xl p-6 text-xs space-y-3">
            <h3 className="text-base font-extrabold text-[#252640]">Lifecycle Controls</h3>
            <p className="text-[#777B98]">
              Current Competition Day: <strong className="text-[#5741C8]">Day {currentCompDay}</strong>
            </p>

            {canEdit && (
              <div className="space-y-2 pt-1">
                {settings.eventStatus !== 'active' && (
                  <button
                    type="button"
                    onClick={() => handleLifecycleChange('active')}
                    className="w-full rounded-xl bg-[#45CDA0] py-2.5 font-extrabold text-white hover:brightness-95"
                  >
                    Activate Competition
                  </button>
                )}
                {settings.eventStatus !== 'completed' && (
                  <button
                    type="button"
                    onClick={() => handleLifecycleChange('completed')}
                    className="w-full rounded-xl border border-[#FFC7C4] bg-[#FFEBE9] py-2.5 font-extrabold text-[#C8433E] hover:brightness-97"
                  >
                    Close Competition Season
                  </button>
                )}
              </div>
            )}
          </div>

          <div className="card-surface rounded-3xl p-6 text-xs space-y-2">
            <h3 className="text-base font-extrabold text-[#252640]">Settings Preview</h3>
            <p>
              <strong>Dates:</strong> {form.startDate} → {form.endDate}
            </p>
            <p>
              <strong>Timezone:</strong> {form.timezone}
            </p>
            <p>
              <strong>Window:</strong> {form.submissionWindowStart} – {form.submissionWindowEnd} IST
            </p>
            <p>
              <strong>Duration:</strong> {computedDays} competition days (24h daily window)
            </p>
            <p>
              <strong>Countdown ({form.startDate <= form.endDate ? 'End 11:59:59 PM IST' : 'Invalid'}):</strong>{' '}
              <span className="font-bold text-[#5741C8]">
                {formatCompetitionCountdownText(
                  getCompetitionCountdownSummary(now, {
                    startDate: form.startDate,
                    endDate: form.endDate,
                  })
                )}
              </span>
            </p>
            <p>
              <strong>Registration:</strong>{' '}
              {form.registrationEnabled ? 'Open' : 'Closed'}
            </p>
          </div>
        </section>
      </div>

      {/* Safeguard Confirmation Dialog */}
      {confirmState && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#252640]/40 p-4 backdrop-blur-xs">
          <div className="w-full max-w-md rounded-3xl border border-[#E9E9F2] bg-white p-6 shadow-2xl text-xs">
            <h3 className="text-lg font-extrabold text-[#252640]">{confirmState.actionLabel}</h3>
            <p className="mt-2 text-[#525573]">{confirmState.summary}</p>
            {confirmState.preview && (
              <div className="mt-3 space-y-1.5 rounded-2xl border border-[#D6CBFF] bg-[#F6F7FC] p-3 text-[11px] text-[#252640]">
                <p className="font-extrabold text-[#5741C8]">Date Change Impact Preview</p>
                <p>
                  Duration: {confirmState.preview.current_total_days} days →{' '}
                  <strong>{confirmState.preview.proposed_total_days} days</strong>
                </p>
                <p>Challenges aligned: {confirmState.preview.challenges_to_shift}</p>
                <p>Out-of-range challenges preserved as draft: {confirmState.preview.out_of_range_challenges}</p>
                {confirmState.preview.warnings?.map((w) => (
                  <p key={w} className="font-semibold text-[#A26E00]">
                    • {w}
                  </p>
                ))}
              </div>
            )}
            {confirmState.requiresReason && (
              <div className="mt-3">
                <label className="mb-1 block font-bold text-[#252640]">
                  Audit Reason (Required)
                </label>
                <input
                  type="text"
                  value={reasonText}
                  onChange={(e) => setReasonText(e.target.value)}
                  placeholder="Explain why competition dates are being changed..."
                  className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 outline-none focus:border-[#7357E8]"
                />
              </div>
            )}
            <p className="mt-2 rounded-xl bg-[#FFF5D9] p-3 font-semibold text-[#A26E00]">
              This administrative change will be permanently recorded in Audit Logs.
            </p>
            <div className="mt-5 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setConfirmState(null)}
                className="rounded-xl border border-[#E9E9F2] px-4 py-2 font-bold text-[#525573]"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={saving}
                onClick={handleConfirmedSave}
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#7357E8] px-4 py-2 font-bold text-white disabled:opacity-60"
              >
                <CheckCircle2 className="h-4 w-4" /> {saving ? 'Saving...' : 'Confirm Change'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Truncate Details (Safe Destructive Cleanup Section) */}
      <section className="rounded-3xl border border-[#FFC7C4] bg-white p-6 sm:p-7 shadow-2xs">
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[#FFE0DE] pb-4">
          <div className="flex items-start gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl bg-[#FFEBE9] text-[#C8433E]">
              <DatabaseZap className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-base font-extrabold text-[#252640]">Truncate Details</h2>
              <p className="mt-0.5 text-xs text-[#525573]">
                Clear selected competition data from the database. Administrator credentials, event
                settings and scoring rules always remain protected.
              </p>
            </div>
          </div>
          <span className="inline-flex items-center gap-1 rounded-full border border-[#FFC7C4] bg-[#FFEBE9] px-3 py-1 text-[11px] font-extrabold text-[#C8433E]">
            <AlertTriangle className="h-3.5 w-3.5" />
            Protected Database Action
          </span>
        </div>

        {lastCleanupResult && (
          <div className="mt-5 rounded-2xl border border-[#B9EBD7] bg-[#E5F8F0]/75 p-4 text-xs text-[#1E8E68]">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="font-extrabold">
                Last Cleanup Verified (
                {CLEANUP_OPTIONS[lastCleanupResult.operation]?.title || lastCleanupResult.operation})
              </p>
              <span className="rounded-full bg-white px-2.5 py-0.5 text-[11px] font-extrabold">
                {lastCleanupResult.total_deleted} total deleted
              </span>
            </div>
            <div className="mt-2.5 grid grid-cols-2 gap-2 sm:grid-cols-4 text-[11px]">
              {Object.entries(lastCleanupResult.deleted_counts || {}).map(([tbl, cnt]) => (
                <div
                  key={tbl}
                  className="rounded-xl border border-[#B9EBD7] bg-white/90 px-2.5 py-1.5 text-[#252640]"
                >
                  <span className="block truncate font-semibold text-[#525573]">
                    {tbl.replace(/_/g, ' ')}
                  </span>
                  <span className="font-extrabold text-[#C8433E]">{cnt} deleted</span>
                </div>
              ))}
            </div>
          </div>
        )}

        <div className="mt-5 grid grid-cols-1 gap-5 lg:grid-cols-3">
          {[
            CLEANUP_OPTIONS.submissions_and_communications,
            CLEANUP_OPTIONS.all_student_data,
            CLEANUP_OPTIONS.reset_all_event_data,
          ].map((opt) => (
            <div
              key={opt.key}
              className="flex flex-col justify-between rounded-2xl border border-[#FFD6D3] bg-[#FFF9F8] p-5 text-xs"
            >
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h3 className="text-sm font-extrabold text-[#252640]">{opt.title}</h3>
                    {opt.subtitle && (
                      <p className="mt-0.5 text-[11px] font-semibold text-[#777B98]">
                        {opt.subtitle}
                      </p>
                    )}
                  </div>
                  <span className="shrink-0 rounded-lg bg-[#FFEBE9] px-2 py-0.5 text-[10px] font-extrabold text-[#C8433E]">
                    Phrase Required
                  </span>
                </div>
                  <p className="mt-2 leading-relaxed text-[#525573]">{opt.description}</p>

                  <div className="mt-4 space-y-2 rounded-xl border border-[#FFE0DE] bg-white p-3 text-[11px]">
                    <p className="font-extrabold text-[#C8433E]">Will Delete:</p>
                    <ul className="space-y-1 text-[#525573]">
                      {opt.deletedScope.map((item) => (
                        <li key={item}>• {item}</li>
                      ))}
                    </ul>
                  </div>

                  <div className="mt-3 space-y-2 rounded-xl border border-[#B9EBD7] bg-[#E5F8F0]/45 p-3 text-[11px]">
                    <p className="font-extrabold text-[#1E8E68]">Will Preserve:</p>
                    <ul className="space-y-1 text-[#252640]">
                      {opt.preservedScope.map((item) => (
                        <li key={item}>• {item}</li>
                      ))}
                    </ul>
                  </div>
                </div>

                <div className="mt-5 pt-2">
                  <button
                    type="button"
                    disabled={!canEdit || cleanupLoading}
                    onClick={() => openCleanupModal(opt.key)}
                    className="inline-flex w-full items-center justify-center gap-2 rounded-xl border border-[#FFC7C4] bg-[#C8433E] px-4 py-2.5 text-xs font-extrabold text-white shadow-xs transition hover:bg-[#B23631] disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    <Trash2 className="h-4 w-4" />
                    {opt.buttonLabel}
                  </button>
                </div>
              </div>
          ))}
        </div>
      </section>

      {/* Cleanup Phrase Confirmation Modal */}
      {cleanupModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#252640]/50 p-4 backdrop-blur-xs">
          <div className="max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-3xl border border-[#FFC7C4] bg-white p-6 shadow-2xl text-xs">
            <div className="flex items-start gap-3">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl bg-[#FFEBE9] text-[#C8433E]">
                <AlertTriangle className="h-5 w-5" />
              </div>
              <div>
                <h3 className="text-lg font-extrabold text-[#252640]">{cleanupModal.title}</h3>
                <p className="mt-1 text-[#525573]">{cleanupModal.description}</p>
              </div>
            </div>

            <div className="mt-4 space-y-3">
              <div className="rounded-2xl border border-[#FFC7C4] bg-[#FFF5F5] p-3.5 text-[11px]">
                <p className="font-extrabold text-[#C8433E]">Records to be Permanently Deleted</p>
                <ul className="mt-1.5 space-y-1 text-[#525573]">
                  {cleanupModal.deletedScope.map((item) => (
                    <li key={item}>• {item}</li>
                  ))}
                </ul>
              </div>

              <div className="rounded-2xl border border-[#B9EBD7] bg-[#E5F8F0]/60 p-3.5 text-[11px]">
                <p className="flex items-center gap-1.5 font-extrabold text-[#1E8E68]">
                  <ShieldCheck className="h-4 w-4" /> Records Strictly Preserved
                </p>
                <ul className="mt-1.5 space-y-1 text-[#252640]">
                  {cleanupModal.preservedScope.map((item) => (
                    <li key={item}>• {item}</li>
                  ))}
                </ul>
              </div>
            </div>

            <div className="mt-4">
              <label className="mb-1.5 block font-bold text-[#252640]">
                Type{' '}
                <code className="rounded-md bg-[#FFEBE9] px-1.5 py-0.5 font-extrabold text-[#C8433E]">
                  {cleanupModal.phrase}
                </code>{' '}
                to confirm cleanup
              </label>
              <input
                type="text"
                autoFocus
                disabled={cleanupLoading}
                value={cleanupPhrase}
                onChange={(e) => {
                  setCleanupPhrase(e.target.value);
                  if (cleanupError) setCleanupError('');
                }}
                placeholder={cleanupModal.phrase}
                className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3.5 py-2.5 font-mono font-bold text-[#252640] outline-none focus:border-[#C8433E] focus:bg-white disabled:opacity-60"
              />
              {cleanupError && (
                <p className="mt-1.5 font-bold text-[#C8433E]">{cleanupError}</p>
              )}
            </div>

            <div className="mt-5 flex justify-end gap-2">
              <button
                type="button"
                disabled={cleanupLoading}
                onClick={() => {
                  setCleanupModal(null);
                  setCleanupPhrase('');
                  setCleanupError('');
                }}
                className="rounded-xl border border-[#E9E9F2] px-4 py-2 font-bold text-[#525573] disabled:opacity-50"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={cleanupLoading || cleanupPhrase !== cleanupModal.phrase}
                onClick={handleConfirmCleanup}
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#C8433E] px-4 py-2 font-extrabold text-white transition hover:bg-[#B23631] disabled:cursor-not-allowed disabled:opacity-50"
              >
                <Trash2 className="h-4 w-4" />
                {cleanupLoading ? 'Clearing Database...' : 'Confirm & Execute Cleanup'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
