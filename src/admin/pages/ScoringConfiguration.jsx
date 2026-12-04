import {
  AlertCircle,
  Calculator,
  CheckCircle2,
  Lock,
  Plus,
  RotateCcw,
  Save,
  Trash2,
} from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { toast } from 'sonner';
import { hasPermission, PERMISSIONS } from '../../utils/permissions';
import {
  calculateCodingActiveTimeBonus,
  calculateStreakMilestonesBreakdown,
  DEFAULT_CODING_TIME_BONUS_TIERS,
  DEFAULT_SCORING_CONFIG,
  getDifficultyPoints,
  validateCodingTimeBonusTiers,
} from '../../utils/scoring';
import { formatDurationClock } from '../../utils/arenaConstants';
import { useAdminAuth } from '../auth/AdminAuthContext';
import { useAdminData } from '../context/AdminDataContext';

export default function ScoringConfiguration() {
  const { adminUser } = useAdminAuth();
  const { scoringConfig, settings, updateScoring } = useAdminData();

  const canEdit = hasPermission(adminUser, PERMISSIONS.EDIT_SCORING_CONFIG, settings);

  const [easyPoints, setEasyPoints] = useState(scoringConfig.easyPoints);
  const [mediumPoints, setMediumPoints] = useState(scoringConfig.mediumPoints);
  const [hardPoints, setHardPoints] = useState(scoringConfig.hardPoints);
  const [loginPoints, setLoginPoints] = useState(scoringConfig.loginPoints);
  const [milestones, setMilestones] = useState(scoringConfig.streakMilestones);
  const [codingTimeBonusEnabled, setCodingTimeBonusEnabled] = useState(
    scoringConfig.codingTimeBonusEnabled ?? true
  );
  const [tiers, setTiers] = useState(
    scoringConfig.codingTimeBonusTiers && scoringConfig.codingTimeBonusTiers.length > 0
      ? scoringConfig.codingTimeBonusTiers
      : DEFAULT_CODING_TIME_BONUS_TIERS
  );

  const [applyMode, setApplyMode] = useState('future');
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [recalcReason, setRecalcReason] = useState('');

  useEffect(() => {
    setEasyPoints(scoringConfig.easyPoints);
    setMediumPoints(scoringConfig.mediumPoints);
    setHardPoints(scoringConfig.hardPoints);
    setLoginPoints(scoringConfig.loginPoints);
    setMilestones(scoringConfig.streakMilestones);
    setCodingTimeBonusEnabled(scoringConfig.codingTimeBonusEnabled ?? true);
    setTiers(
      scoringConfig.codingTimeBonusTiers && scoringConfig.codingTimeBonusTiers.length > 0
        ? scoringConfig.codingTimeBonusTiers
        : DEFAULT_CODING_TIME_BONUS_TIERS
    );
  }, [scoringConfig]);

  // Scoring Preview Simulator state
  const [previewDiff, setPreviewDiff] = useState('Medium');
  const [previewLogin, setPreviewLogin] = useState(true);
  const [previewStreak, setPreviewStreak] = useState(7);
  const [previewActiveMinutes, setPreviewActiveMinutes] = useState(12);

  const tierValidation = useMemo(
    () => (codingTimeBonusEnabled ? validateCodingTimeBonusTiers(tiers) : { ok: true }),
    [tiers, codingTimeBonusEnabled]
  );

  const draftConfig = useMemo(
    () => ({
      ...scoringConfig,
      easyPoints: Number(easyPoints),
      mediumPoints: Number(mediumPoints),
      hardPoints: Number(hardPoints),
      loginPoints: Number(loginPoints),
      difficultyPoints: {
        Easy: Number(easyPoints),
        Medium: Number(mediumPoints),
        Hard: Number(hardPoints),
      },
      streakMilestones: milestones.map((m) => ({ ...m, bonus: Number(m.bonus) })),
      codingTimeBonusEnabled: Boolean(codingTimeBonusEnabled),
      codingTimeBonusTiers: tiers.map((t) => ({
        ...t,
        min_seconds: Number(t.min_seconds ?? 0),
        max_seconds:
          t.max_seconds === '' || t.max_seconds === null || t.max_seconds === undefined
            ? null
            : Number(t.max_seconds),
        bonus: Number(t.bonus ?? 0),
      })),
    }),
    [
      scoringConfig,
      easyPoints,
      mediumPoints,
      hardPoints,
      loginPoints,
      milestones,
      codingTimeBonusEnabled,
      tiers,
    ]
  );

  const previewResult = useMemo(() => {
    const diffPts = getDifficultyPoints(previewDiff, draftConfig);
    const loginPts = previewLogin ? Number(loginPoints) || 0 : 0;
    const activeSecs = Math.max(0, Math.round((Number(previewActiveMinutes) || 0) * 60));
    const timePts = codingTimeBonusEnabled
      ? calculateCodingActiveTimeBonus(activeSecs, draftConfig)
      : 0;

    // Compute milestone unlocked if reaching previewStreak
    const prevStreak = Math.max(0, Number(previewStreak) - 1);
    const beforeM = calculateStreakMilestonesBreakdown(prevStreak, draftConfig);
    const afterM = calculateStreakMilestonesBreakdown(Number(previewStreak), draftConfig);
    const streakDelta = Math.max(0, afterM.totalStreakBonus - beforeM.totalStreakBonus);

    return {
      diffPts,
      loginPts,
      timePts,
      streakDelta,
      activeSecs,
      total: diffPts + loginPts + timePts + streakDelta,
    };
  }, [
    previewDiff,
    previewLogin,
    previewStreak,
    previewActiveMinutes,
    loginPoints,
    codingTimeBonusEnabled,
    draftConfig,
  ]);

  const handleAddTier = () => {
    const last = tiers[tiers.length - 1];
    const nextMin =
      last && last.max_seconds !== null && last.max_seconds !== undefined
        ? Number(last.max_seconds) + 1
        : 0;
    setTiers((prev) => [
      ...prev,
      {
        id: `tier-${Date.now()}`,
        min_seconds: nextMin,
        max_seconds: nextMin + 899,
        label: `Custom Tier ${prev.length + 1}`,
        bonus: 0,
      },
    ]);
  };

  const handleUpdateTier = (id, field, value) => {
    setTiers((prev) =>
      prev.map((item) => (item.id === id ? { ...item, [field]: value } : item))
    );
  };

  const handleRemoveTier = (id) => {
    setTiers((prev) => prev.filter((item) => item.id !== id));
  };

  const handleResetDefaults = () => {
    setEasyPoints(DEFAULT_SCORING_CONFIG.easyPoints);
    setMediumPoints(DEFAULT_SCORING_CONFIG.mediumPoints);
    setHardPoints(DEFAULT_SCORING_CONFIG.hardPoints);
    setLoginPoints(DEFAULT_SCORING_CONFIG.loginPoints);
    setMilestones(DEFAULT_SCORING_CONFIG.streakMilestones);
    setCodingTimeBonusEnabled(true);
    setTiers(DEFAULT_CODING_TIME_BONUS_TIERS);
  };

  const handleSaveConfirmed = async () => {
    if (applyMode === 'recalculate' && !recalcReason.trim()) {
      toast.error('Please enter a reason to recalculate existing standings.');
      return;
    }
    const res = await updateScoring(draftConfig, applyMode, recalcReason.trim());
    if (!res.ok) {
      toast.error(res.error);
      return;
    }
    setConfirmOpen(false);
    setRecalcReason('');
    toast.success('Scoring rules saved and logged to Audit Trail.');
  };

  const changedSummary = [];
  if (Number(easyPoints) !== scoringConfig.easyPoints) {
    changedSummary.push(`Easy: ${scoringConfig.easyPoints} → ${easyPoints}`);
  }
  if (Number(mediumPoints) !== scoringConfig.mediumPoints) {
    changedSummary.push(`Medium: ${scoringConfig.mediumPoints} → ${mediumPoints}`);
  }
  if (Number(hardPoints) !== scoringConfig.hardPoints) {
    changedSummary.push(`Hard: ${scoringConfig.hardPoints} → ${hardPoints}`);
  }
  if (Number(loginPoints) !== scoringConfig.loginPoints) {
    changedSummary.push(`Daily Login: ${scoringConfig.loginPoints} → ${loginPoints}`);
  }

  return (
    <div className="space-y-6">
      {!canEdit && (
        <div className="flex items-center gap-2.5 rounded-2xl border border-[#FDE29B] bg-[#FFF5D9] px-5 py-3.5 text-xs font-bold text-[#A26E00]">
          <Lock className="h-4 w-4 shrink-0" />
          <span>
            Read-Only View: Only Super Admins can modify competition scoring configuration.
          </span>
        </div>
      )}

      {/* A, B, C: Difficulty, Login, Streaks */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <section className="card-surface rounded-3xl p-6 lg:col-span-6 space-y-5">
          <div>
            <h2 className="text-base font-extrabold text-[#252640]">
              Difficulty &amp; Daily Login Points
            </h2>
            <p className="text-xs text-[#777B98]">
              Configurable base points awarded upon acceptance + single daily login reward
            </p>
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs">
            <div>
              <label className="mb-1 block font-bold text-[#1E8E68]">Easy Points</label>
              <input
                type="number"
                min={0}
                disabled={!canEdit}
                value={easyPoints}
                onChange={(e) => setEasyPoints(e.target.value)}
                className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 font-extrabold outline-none focus:border-[#7357E8] disabled:opacity-60"
              />
            </div>
            <div>
              <label className="mb-1 block font-bold text-[#A26E00]">Medium Points</label>
              <input
                type="number"
                min={0}
                disabled={!canEdit}
                value={mediumPoints}
                onChange={(e) => setMediumPoints(e.target.value)}
                className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 font-extrabold outline-none focus:border-[#7357E8] disabled:opacity-60"
              />
            </div>
            <div>
              <label className="mb-1 block font-bold text-[#C8433E]">Hard Points</label>
              <input
                type="number"
                min={0}
                disabled={!canEdit}
                value={hardPoints}
                onChange={(e) => setHardPoints(e.target.value)}
                className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 font-extrabold outline-none focus:border-[#7357E8] disabled:opacity-60"
              />
            </div>
            <div>
              <label className="mb-1 block font-bold text-[#2F84D6]">
                Daily Login Points (1x/day)
              </label>
              <input
                type="number"
                min={0}
                disabled={!canEdit}
                value={loginPoints}
                onChange={(e) => setLoginPoints(e.target.value)}
                className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 font-extrabold outline-none focus:border-[#7357E8] disabled:opacity-60"
              />
            </div>
          </div>

          <div className="border-t border-[#E9E9F2] pt-4">
            <h3 className="text-sm font-extrabold text-[#252640]">
              Streak Milestone Bonuses (Awarded Once Each)
            </h3>
            <div className="mt-3 grid grid-cols-2 gap-2.5 sm:grid-cols-4 text-xs">
              {milestones.map((m, idx) => (
                <div key={m.days} className="rounded-2xl bg-[#F6F7FC] p-3">
                  <p className="text-[11px] font-bold text-[#777B98]">{m.days} Days</p>
                  <input
                    type="number"
                    min={0}
                    disabled={!canEdit}
                    value={m.bonus}
                    onChange={(e) =>
                      setMilestones((prev) =>
                        prev.map((row, i) =>
                          i === idx ? { ...row, bonus: Number(e.target.value) } : row
                        )
                      )
                    }
                    className="mt-1 w-full rounded-lg border border-[#E9E9F2] bg-white px-2 py-1 font-extrabold text-[#5741C8] outline-none disabled:opacity-60"
                  />
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* E. Live Scoring Preview Calculator */}
        <section className="card-surface rounded-3xl p-6 lg:col-span-6 space-y-4">
          <div className="flex items-center gap-2">
            <Calculator className="h-5 w-5 text-[#7357E8]" />
            <div>
              <h2 className="text-base font-extrabold text-[#252640]">Live Scoring Preview</h2>
              <p className="text-xs text-[#777B98]">
                Uses the exact centralized scoring engine with current rules
              </p>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs">
            <div>
              <label className="mb-1 block font-bold text-[#252640]">Difficulty</label>
              <select
                value={previewDiff}
                onChange={(e) => setPreviewDiff(e.target.value)}
                className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 font-bold outline-none"
              >
                <option value="Easy">Easy</option>
                <option value="Medium">Medium</option>
                <option value="Hard">Hard</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block font-bold text-[#252640]">
                Active Coding Time (minutes)
              </label>
              <input
                type="number"
                min={0}
                step={1}
                value={previewActiveMinutes}
                onChange={(e) => setPreviewActiveMinutes(Number(e.target.value))}
                className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 font-bold outline-none"
              />
              <span className="mt-1 block text-[10px] text-[#777B98]">
                {formatDurationClock(previewResult.activeSecs)} active coding timer
              </span>
            </div>
            <div>
              <label className="mb-1 block font-bold text-[#252640]">Streak Day Reached</label>
              <input
                type="number"
                min={1}
                max={settings.totalDays || 30}
                value={previewStreak}
                onChange={(e) => setPreviewStreak(Number(e.target.value))}
                className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 font-bold outline-none"
              />
            </div>
            <div className="flex items-end pb-2">
              <label className="inline-flex cursor-pointer items-center gap-2 font-bold text-[#252640]">
                <input
                  type="checkbox"
                  checked={previewLogin}
                  onChange={(e) => setPreviewLogin(e.target.checked)}
                  className="h-4 w-4 accent-[#7357E8]"
                />
                Include Daily Login
              </label>
            </div>
          </div>

          <div className="rounded-2xl border border-[#D6CBFF] bg-[#EEE9FF]/55 p-4 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2 font-bold text-[#525573]">
              <span>Difficulty: +{previewResult.diffPts}</span>
              <span>Login: +{previewResult.loginPts}</span>
              <span>Active-Time Bonus: +{previewResult.timePts}</span>
              <span>Streak Milestone: +{previewResult.streakDelta}</span>
            </div>
            <div className="mt-3 flex items-center justify-between border-t border-[#D6CBFF] pt-3">
              <span className="font-extrabold text-[#5741C8]">Calculated Total</span>
              <span className="text-2xl font-extrabold text-[#5741C8]">
                {previewResult.total} pts
              </span>
            </div>
          </div>
        </section>
      </div>

      {/* D. Configurable Coding Active-Time Bonus Schedule */}
      <section className="card-surface rounded-3xl p-6">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E9E9F2] pb-4">
          <div>
            <h2 className="text-base font-extrabold text-[#252640]">
              Coding Active-Time Bonus Configuration
            </h2>
            <p className="text-xs text-[#777B98]">
              Calculated strictly from accumulated active coding time inside the Coding Arena (excludes pauses, locked exits, and admin review wait time).
            </p>
          </div>
          {canEdit && (
            <div className="flex flex-wrap items-center gap-2">
              <label className="inline-flex cursor-pointer items-center gap-2 rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-1.5 text-xs font-bold text-[#252640]">
                <input
                  type="checkbox"
                  checked={codingTimeBonusEnabled}
                  onChange={(e) => setCodingTimeBonusEnabled(e.target.checked)}
                  className="accent-[#7357E8]"
                />
                Enable Time Bonus
              </label>
              <button
                type="button"
                onClick={handleResetDefaults}
                className="inline-flex items-center gap-1 rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-1.5 text-xs font-bold text-[#252640]"
              >
                <RotateCcw className="h-3.5 w-3.5" /> Reset Defaults
              </button>
              <button
                type="button"
                onClick={handleAddTier}
                className="inline-flex items-center gap-1 rounded-xl bg-[#EEE9FF] px-3 py-1.5 text-xs font-bold text-[#5741C8]"
              >
                <Plus className="h-3.5 w-3.5" /> Add Tier
              </button>
            </div>
          )}
        </div>

        {!tierValidation.ok && (
          <div className="mt-4 flex items-center gap-2 rounded-xl border border-[#FFC7C4] bg-[#FFEBE9] px-4 py-3 text-xs font-bold text-[#C8433E]">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{tierValidation.error}</span>
          </div>
        )}

        <div className="mt-4 overflow-x-auto">
          <table className="w-full border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-[#E9E9F2] bg-[#F6F7FC] text-[11px] font-extrabold uppercase text-[#777B98]">
                <th className="px-3 py-2.5">Tier Label</th>
                <th className="px-3 py-2.5">Min Active Seconds</th>
                <th className="px-3 py-2.5">Max Active Seconds (Blank = ∞)</th>
                <th className="px-3 py-2.5">Human Range</th>
                <th className="px-3 py-2.5">Bonus Points</th>
                {canEdit && <th className="px-3 py-2.5 text-right">Remove</th>}
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E9E9F2]">
              {tiers.map((tier) => {
                const minMins = Math.round((Number(tier.min_seconds || 0) / 60) * 10) / 10;
                const maxMins =
                  tier.max_seconds === null || tier.max_seconds === undefined || tier.max_seconds === ''
                    ? null
                    : Math.round((Number(tier.max_seconds) / 60) * 10) / 10;
                return (
                  <tr key={tier.id}>
                    <td className="px-3 py-2">
                      <input
                        type="text"
                        disabled={!canEdit || !codingTimeBonusEnabled}
                        value={tier.label || ''}
                        onChange={(e) => handleUpdateTier(tier.id, 'label', e.target.value)}
                        className="w-full rounded-lg border border-[#E9E9F2] bg-[#F6F7FC] px-2.5 py-1.5 font-semibold outline-none disabled:opacity-60"
                      />
                    </td>
                    <td className="px-3 py-2">
                      <input
                        type="number"
                        min={0}
                        disabled={!canEdit || !codingTimeBonusEnabled}
                        value={tier.min_seconds ?? 0}
                        onChange={(e) =>
                          handleUpdateTier(tier.id, 'min_seconds', Number(e.target.value))
                        }
                        className="w-28 rounded-lg border border-[#E9E9F2] bg-[#F6F7FC] px-2.5 py-1.5 font-mono font-bold outline-none disabled:opacity-60"
                      />
                    </td>
                    <td className="px-3 py-2">
                      <input
                        type="number"
                        min={0}
                        disabled={!canEdit || !codingTimeBonusEnabled}
                        value={tier.max_seconds ?? ''}
                        placeholder="Open-ended"
                        onChange={(e) =>
                          handleUpdateTier(
                            tier.id,
                            'max_seconds',
                            e.target.value === '' ? null : Number(e.target.value)
                          )
                        }
                        className="w-28 rounded-lg border border-[#E9E9F2] bg-[#F6F7FC] px-2.5 py-1.5 font-mono font-bold outline-none disabled:opacity-60"
                      />
                    </td>
                    <td className="px-3 py-2 font-semibold text-[#525573] whitespace-nowrap">
                      {minMins}m – {maxMins !== null ? `${maxMins}m` : '∞'}
                    </td>
                    <td className="px-3 py-2">
                      <input
                        type="number"
                        min={0}
                        disabled={!canEdit || !codingTimeBonusEnabled}
                        value={tier.bonus ?? 0}
                        onChange={(e) => handleUpdateTier(tier.id, 'bonus', Number(e.target.value))}
                        className="w-24 rounded-lg border border-[#E9E9F2] bg-[#F6F7FC] px-2.5 py-1.5 font-extrabold text-[#5741C8] outline-none disabled:opacity-60"
                      />
                    </td>
                    {canEdit && (
                      <td className="px-3 py-2 text-right">
                        <button
                          type="button"
                          onClick={() => handleRemoveTier(tier.id)}
                          disabled={!codingTimeBonusEnabled || tiers.length <= 1}
                          className="rounded-lg p-1.5 text-[#C8433E] hover:bg-[#FFEBE9] disabled:opacity-40"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </td>
                    )}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>

        {canEdit && (
          <div className="mt-5 flex justify-end border-t border-[#E9E9F2] pt-4">
            <button
              type="button"
              disabled={!tierValidation.ok}
              onClick={() => setConfirmOpen(true)}
              className="inline-flex items-center gap-2 rounded-xl btn-primary-gradient px-5 py-2.5 text-xs font-bold text-white shadow-sm disabled:opacity-45"
            >
              <Save className="h-4 w-4" />
              Save Scoring Rules
            </button>
          </div>
        )}
      </section>

      {/* F. Configuration Change Confirmation */}
      {confirmOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#252640]/40 p-4 backdrop-blur-xs">
          <div className="w-full max-w-md rounded-3xl border border-[#E9E9F2] bg-white p-6 shadow-2xl text-xs">
            <h3 className="text-lg font-extrabold text-[#252640]">
              Confirm Scoring Configuration Changes
            </h3>
            <p className="mt-1 text-[#777B98]">
              Changes will be recorded in Audit Logs. Choose how to apply these rules:
            </p>

            {changedSummary.length > 0 && (
              <ul className="mt-3 space-y-1 rounded-2xl bg-[#F6F7FC] p-3 font-bold text-[#5741C8]">
                {changedSummary.map((line) => (
                  <li key={line}>• {line}</li>
                ))}
              </ul>
            )}

            <div className="mt-4 space-y-2">
              <label className="flex items-start gap-2 rounded-xl border border-[#E9E9F2] p-3 cursor-pointer">
                <input
                  type="radio"
                  name="applyMode"
                  checked={applyMode === 'future'}
                  onChange={() => setApplyMode('future')}
                  className="mt-0.5 accent-[#7357E8]"
                />
                <div>
                  <p className="font-extrabold text-[#252640]">Apply to Future Awards Only</p>
                  <p className="text-[11px] text-[#777B98]">
                    Preserves historical awarded point totals cleanly.
                  </p>
                </div>
              </label>
              <label className="flex items-start gap-2 rounded-xl border border-[#E9E9F2] p-3 cursor-pointer">
                <input
                  type="radio"
                  name="applyMode"
                  checked={applyMode === 'recalculate'}
                  onChange={() => setApplyMode('recalculate')}
                  className="mt-0.5 accent-[#7357E8]"
                />
                <div>
                  <p className="font-extrabold text-[#252640]">Recalculate Active Standings</p>
                  <p className="text-[11px] text-[#777B98]">
                    Creates compensating ledger adjustments so accepted submissions match the new rules.
                  </p>
                </div>
              </label>
            </div>

            {applyMode === 'recalculate' && (
              <div className="mt-3">
                <label className="mb-1 block font-bold text-[#252640]">
                  Recalculation Reason (Required)
                </label>
                <input
                  type="text"
                  value={recalcReason}
                  onChange={(e) => setRecalcReason(e.target.value)}
                  placeholder="Reason for creating compensating ledger entries..."
                  className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 outline-none focus:border-[#7357E8]"
                />
              </div>
            )}

            <div className="mt-5 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setConfirmOpen(false)}
                className="rounded-xl border border-[#E9E9F2] px-4 py-2 font-bold text-[#525573]"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleSaveConfirmed}
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#45CDA0] px-4 py-2 font-extrabold text-white"
              >
                <CheckCircle2 className="h-4 w-4" /> Confirm &amp; Save
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
