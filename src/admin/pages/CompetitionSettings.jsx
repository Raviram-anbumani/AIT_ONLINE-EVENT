import { AlertTriangle, CheckCircle2, Lock, Save, Settings } from 'lucide-react';
import { useEffect, useState } from 'react';
import { toast } from 'sonner';
import { formatCompetitionCountdownText, getCompetitionCountdownSummary } from '../../utils/dates';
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

export default function CompetitionSettings() {
  const { adminUser } = useAdminAuth();
  const { now, settings, currentCompDay, previewDateChange, updateSettings } = useAdminData();

  const canEdit = hasPermission(adminUser, PERMISSIONS.EDIT_COMPETITION_SETTINGS, settings);
  const isPostLaunch = settings.eventStatus === 'active' || settings.eventStatus === 'completed';

  const [form, setForm] = useState({ ...settings });
  const [confirmState, setConfirmState] = useState(null); // { actionLabel, nextPatch, summary, preview, requiresReason }
  const [reasonText, setReasonText] = useState('');
  const [saving, setSaving] = useState(false);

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
    </div>
  );
}
