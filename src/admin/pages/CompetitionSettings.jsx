import { AlertTriangle, CheckCircle2, Lock, Save, Settings } from 'lucide-react';
import { useState } from 'react';
import { toast } from 'sonner';
import { hasPermission, PERMISSIONS } from '../../utils/permissions';
import { useAdminAuth } from '../auth/AdminAuthContext';
import { useAdminData } from '../context/AdminDataContext';

export default function CompetitionSettings() {
  const { adminUser } = useAdminAuth();
  const { settings, currentCompDay, updateSettings } = useAdminData();

  const canEdit = hasPermission(adminUser, PERMISSIONS.EDIT_COMPETITION_SETTINGS, settings);
  const datesLocked = settings.eventStatus === 'active' || settings.eventStatus === 'completed';

  const [form, setForm] = useState({ ...settings });
  const [confirmState, setConfirmState] = useState(null); // { actionLabel, nextPatch, summary }

  const requestSave = (e) => {
    e.preventDefault();
    if (!form.competitionName.trim() || !form.tagline.trim()) {
      toast.error('Competition name and tagline cannot be empty.');
      return;
    }
    if (form.startDate > form.endDate) {
      toast.error('Start date must not be after end date.');
      return;
    }
    setConfirmState({
      actionLabel: 'Save Competition Settings',
      nextPatch: form,
      summary: `Updated competition settings (Status: ${form.eventStatus}, Registration: ${
        form.registrationEnabled ? 'Open' : 'Closed'
      }).`,
    });
  };

  const handleLifecycleChange = (targetStatus) => {
    const label =
      targetStatus === 'active'
        ? 'Activate Decade Dash Competition'
        : 'Close Competition Season';
    setConfirmState({
      actionLabel: label,
      nextPatch: { ...form, eventStatus: targetStatus },
      summary: `${label} (Day ${currentCompDay}).`,
    });
  };

  const handleConfirmedSave = async () => {
    if (!confirmState) return;
    const res = await updateSettings(confirmState.nextPatch, confirmState.summary);
    if (!res.ok) {
      toast.error(res.error);
      return;
    }
    setForm(res.settings);
    setConfirmState(null);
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

      {/* Safeguard Warning when Active */}
      {datesLocked && (
        <div className="flex items-start gap-2.5 rounded-2xl border border-[#D6CBFF] bg-[#EEE9FF]/60 px-5 py-3.5 text-xs text-[#5741C8]">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          <p className="font-semibold">
            Competition start and end dates are locked while the event is{' '}
            <strong className="uppercase">{settings.eventStatus}</strong> to protect daily streaks
            and Day {currentCompDay} schedules.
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
              <label className="mb-1 block font-bold text-[#252640]">Competition Name</label>
              <input
                type="text"
                disabled={!canEdit}
                value={form.competitionName}
                onChange={(e) => setForm((p) => ({ ...p, competitionName: e.target.value }))}
                className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2.5 font-bold outline-none focus:border-[#7357E8] disabled:opacity-60"
              />
            </div>

            <div>
              <label className="mb-1 block font-bold text-[#252640]">Event Status</label>
              <input
                type="text"
                disabled
                value={form.eventStatus.toUpperCase()}
                className="w-full cursor-not-allowed rounded-xl border border-[#E9E9F2] bg-[#F0F1FA] px-3 py-2.5 font-extrabold text-[#5741C8]"
              />
            </div>

            <div className="sm:col-span-2">
              <label className="mb-1 block font-bold text-[#252640]">Tagline</label>
              <input
                type="text"
                disabled={!canEdit}
                value={form.tagline}
                onChange={(e) => setForm((p) => ({ ...p, tagline: e.target.value }))}
                className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2.5 outline-none focus:border-[#7357E8] disabled:opacity-60"
              />
            </div>

            <div>
              <label className="mb-1 block font-bold text-[#252640]">
                Start Date {datesLocked && '(Locked)'}
              </label>
              <input
                type="date"
                disabled={!canEdit || datesLocked}
                value={form.startDate}
                onChange={(e) => setForm((p) => ({ ...p, startDate: e.target.value }))}
                className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2.5 font-bold outline-none disabled:cursor-not-allowed disabled:opacity-60"
              />
            </div>

            <div>
              <label className="mb-1 block font-bold text-[#252640]">
                End Date {datesLocked && '(Locked)'}
              </label>
              <input
                type="date"
                disabled={!canEdit || datesLocked}
                value={form.endDate}
                onChange={(e) => setForm((p) => ({ ...p, endDate: e.target.value }))}
                className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2.5 font-bold outline-none disabled:cursor-not-allowed disabled:opacity-60"
              />
            </div>

            <div>
              <label className="mb-1 block font-bold text-[#252640]">
                Submission Window Start (IST)
              </label>
              <input
                type="time"
                step="1"
                disabled={!canEdit}
                value={form.submissionWindowStart}
                onChange={(e) => setForm((p) => ({ ...p, submissionWindowStart: e.target.value }))}
                className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2.5 font-bold outline-none disabled:opacity-60"
              />
            </div>

            <div>
              <label className="mb-1 block font-bold text-[#252640]">
                Submission Window End (IST)
              </label>
              <input
                type="time"
                step="1"
                disabled={!canEdit}
                value={form.submissionWindowEnd}
                onChange={(e) => setForm((p) => ({ ...p, submissionWindowEnd: e.target.value }))}
                className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2.5 font-bold outline-none disabled:opacity-60"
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
                  Allow Club Admins to Perform Point Adjustments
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
              <strong>Title:</strong> {form.competitionName}
            </p>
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
              <strong>Duration:</strong> Full competition day (24 hours)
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
                onClick={handleConfirmedSave}
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#7357E8] px-4 py-2 font-bold text-white"
              >
                <CheckCircle2 className="h-4 w-4" /> Confirm Change
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
