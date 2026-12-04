import { AnimatePresence, motion } from 'framer-motion';
import {
  AlertTriangle,
  Code2,
  Maximize2,
  ShieldAlert,
  ShieldCheck,
  X,
} from 'lucide-react';
import { useEffect, useState } from 'react';
import {
  ARENA_CONSENT_STATEMENT,
  CODING_ASSESSMENT_RULES,
  MAX_ARENA_EXITS,
  SUPPORTED_LANGUAGES,
} from '../../utils/arenaConstants';

export function InstructionsModal({
  isOpen,
  challengeTitle,
  dayNumber,
  exitsUsed = 0,
  exitsRemaining = MAX_ARENA_EXITS,
  maxExits = MAX_ARENA_EXITS,
  hasActiveSession = false,
  supportedLanguages = SUPPORTED_LANGUAGES,
  initialLanguage = 'python3',
  rulesList = CODING_ASSESSMENT_RULES,
  consentStatement = ARENA_CONSENT_STATEMENT,
  isSubmitting = false,
  errorMessage = '',
  onClose,
  onEnterArena,
}) {
  const [agreed, setAgreed] = useState(false);
  const [selectedLang, setSelectedLang] = useState(initialLanguage);

  useEffect(() => {
    if (isOpen) {
      setAgreed(false);
      setSelectedLang(initialLanguage || supportedLanguages?.[0]?.id || 'python3');
    }
  }, [isOpen, initialLanguage, supportedLanguages]);

  if (!isOpen) return null;

  const isExhausted = exitsRemaining <= 0 && !hasActiveSession;
  const rulesToRender = Array.isArray(rulesList) && rulesList.length > 0 ? rulesList : CODING_ASSESSMENT_RULES;
  const langOptions =
    Array.isArray(supportedLanguages) && supportedLanguages.length > 0
      ? supportedLanguages
      : SUPPORTED_LANGUAGES;

  const handleConfirm = async () => {
    if (!agreed || isSubmitting || isExhausted) return;
    await onEnterArena({
      selectedLanguage: selectedLang,
      consentConfirmed: true,
    });
  };

  return (
    <AnimatePresence>
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        className="fixed inset-0 z-50 flex items-center justify-center bg-[#252640]/70 p-4 backdrop-blur-sm"
      >
        <motion.div
          initial={{ scale: 0.96, opacity: 0, y: 12 }}
          animate={{ scale: 1, opacity: 1, y: 0 }}
          exit={{ scale: 0.96, opacity: 0 }}
          className="relative flex max-h-[92vh] w-full max-w-2xl flex-col overflow-hidden rounded-3xl border border-[#E9E9F2] bg-white shadow-2xl"
        >
          {/* Header */}
          <div className="flex items-start justify-between gap-4 border-b border-[#E9E9F2] bg-[#F6F7FC] px-6 py-5">
            <div>
              <span className="inline-flex items-center gap-1.5 rounded-full bg-[#EEE9FF] px-3 py-1 text-[11px] font-extrabold text-[#5741C8]">
                <ShieldCheck className="h-3.5 w-3.5" />
                Proctored Coding Assessment Instructions
              </span>
              <h2 className="mt-2 text-lg font-extrabold text-[#252640] sm:text-xl">
                {dayNumber ? `Day ${dayNumber}: ` : ''}
                {challengeTitle || "Today's Coding Challenge"}
              </h2>
            </div>
            {onClose && (
              <button
                type="button"
                onClick={onClose}
                aria-label="Close instructions"
                className="rounded-xl p-2 text-[#777B98] transition hover:bg-white hover:text-[#252640]"
              >
                <X className="h-5 w-5" />
              </button>
            )}
          </div>

          {/* Scrollable Body */}
          <div className="flex-1 space-y-4 overflow-y-auto px-6 py-5">
            {/* Attempt Counter + Fullscreen Requirement Summary */}
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div
                className={`rounded-2xl border p-3.5 text-xs ${
                  exitsRemaining <= 1
                    ? 'border-[#FFC7C4] bg-[#FFEBE9] text-[#9F332F]'
                    : 'border-[#D6CBFF] bg-[#EEE9FF]/60 text-[#5741C8]'
                }`}
              >
                <p className="font-extrabold">
                  Unsuccessful Exit Allowance: {exitsUsed} / {maxExits} used
                </p>
                <p className="mt-1 font-semibold">
                  {exitsRemaining} exit attempt{exitsRemaining === 1 ? '' : 's'} remaining.
                  {exitsRemaining === 1 ? ' Final attempt warning!' : ''}
                </p>
              </div>

              <div className="rounded-2xl border border-[#C5E3FC] bg-[#EAF4FE] p-3.5 text-xs text-[#1D5FA8]">
                <p className="flex items-center gap-1.5 font-extrabold">
                  <Maximize2 className="h-3.5 w-3.5" />
                  Fullscreen Proctoring Active
                </p>
                <p className="mt-1 font-medium">
                  The active timer pauses automatically if fullscreen is exited or the tab loses focus.
                </p>
              </div>
            </div>

            {isExhausted && (
              <div className="flex items-start gap-2.5 rounded-2xl border border-[#FFC7C4] bg-[#FFEBE9] p-4 text-xs font-semibold text-[#9F332F]">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[#C8433E]" />
                <span>
                  Maximum coding-arena exit attempts ({maxExits}/{maxExits}) reached for this challenge. The arena is locked.
                </span>
              </div>
            )}

            {/* Preferred Language */}
            <div className="rounded-2xl border border-[#E9E9F2] bg-[#F6F7FC] p-4">
              <label
                htmlFor="arena-initial-lang"
                className="flex items-center gap-2 text-xs font-extrabold text-[#252640]"
              >
                <Code2 className="h-4 w-4 text-[#7357E8]" />
                <span>Select Starting Programming Language</span>
              </label>
              <select
                id="arena-initial-lang"
                value={selectedLang}
                onChange={(e) => setSelectedLang(e.target.value)}
                disabled={isSubmitting || isExhausted}
                className="mt-2 w-full rounded-xl border border-[#E9E9F2] bg-white px-3.5 py-2.5 text-sm font-bold text-[#252640] outline-none focus:border-[#7357E8]"
              >
                {langOptions.map((lang) => (
                  <option key={lang.id} value={lang.id}>
                    {lang.label}
                  </option>
                ))}
              </select>
            </div>

            {/* Rules List */}
            <div className="rounded-2xl border border-[#E9E9F2] bg-white p-4">
              <div className="flex items-center gap-2 text-xs font-extrabold uppercase tracking-wide text-[#5741C8]">
                <ShieldAlert className="h-4 w-4" />
                <span>Mandatory Coding Assessment Rules</span>
              </div>
              <ol className="mt-3 space-y-2 text-xs leading-relaxed text-[#525573]">
                {rulesToRender.map((rule, idx) => (
                  <li key={idx} className="flex items-start gap-2.5">
                    <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-[#EEE9FF] text-[10px] font-extrabold text-[#5741C8]">
                      {idx + 1}
                    </span>
                    <span className="font-medium">{rule}</span>
                  </li>
                ))}
              </ol>
            </div>

            {errorMessage && (
              <div className="rounded-xl border border-[#FFC7C4] bg-[#FFEBE9] px-4 py-2.5 text-xs font-bold text-[#C8433E]">
                {errorMessage}
              </div>
            )}
          </div>

          {/* Consent Footer */}
          <div className="border-t border-[#E9E9F2] bg-[#F6F7FC] px-6 py-4">
            <label className="flex cursor-pointer items-start gap-3 rounded-xl border border-[#E9E9F2] bg-white p-3.5 text-xs">
              <input
                type="checkbox"
                checked={agreed}
                onChange={(e) => setAgreed(e.target.checked)}
                disabled={isSubmitting || isExhausted}
                className="mt-0.5 h-4 w-4 shrink-0 rounded accent-[#7357E8]"
              />
              <span className="font-bold leading-snug text-[#252640]">{consentStatement}</span>
            </label>

            <div className="mt-4 flex flex-wrap items-center justify-end gap-3">
              {onClose && (
                <button
                  type="button"
                  onClick={onClose}
                  disabled={isSubmitting}
                  className="rounded-xl border border-[#E9E9F2] bg-white px-4 py-2.5 text-xs font-bold text-[#525573] transition hover:bg-[#F0F1FA]"
                >
                  Cancel
                </button>
              )}
              <button
                type="button"
                disabled={!agreed || isSubmitting || isExhausted}
                onClick={handleConfirm}
                className="inline-flex items-center gap-2 rounded-xl btn-primary-gradient px-5 py-2.5 text-xs font-extrabold text-white shadow-sm transition disabled:cursor-not-allowed disabled:opacity-50"
              >
                <Maximize2 className="h-4 w-4" />
                <span>
                  {isSubmitting
                    ? 'Preparing Arena Session...'
                    : hasActiveSession
                    ? 'Agree & Resume Fullscreen Arena'
                    : 'Agree & Enter Fullscreen Arena'}
                </span>
              </button>
            </div>
          </div>
        </motion.div>
      </motion.div>
    </AnimatePresence>
  );
}
