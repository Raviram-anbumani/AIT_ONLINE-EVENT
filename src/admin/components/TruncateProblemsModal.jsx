import { AlertTriangle, ShieldCheck, Trash2, X } from 'lucide-react';
import { useState } from 'react';
import { toast } from 'sonner';

const TRUNCATE_OPTIONS = {
  future_problems: {
    key: 'future_problems',
    title: 'Option 1: Delete Future Problems',
    buttonLabel: 'Delete Future Problems',
    phrase: 'DELETE FUTURE PROBLEMS',
    description:
      'Deletes all problems assigned to future competition days that have not started yet, resetting those future day slots to Unassigned.',
    deletedScope: [
      'Unreferenced problems assigned to future competition days (Days after today / upcoming season days)',
      'Future day slot assignments (reset to Missing / Unassigned)',
      'Any future problem with historical protected references is archived rather than deleted',
    ],
    preservedScope: [
      "Today's active problem and all past problems",
      'Unassigned Problem Pool queue items',
      'All submissions, verification records, scoring history, and point transactions',
      'All student accounts, admin accounts, competition settings, and scoring configurations',
    ],
  },
  all_problems: {
    key: 'all_problems',
    title: 'Option 2: Delete All Problems',
    buttonLabel: 'Delete All Problems',
    phrase: 'DELETE ALL PROBLEMS',
    description:
      'Clears all competition problems (past, current, future, and pool) and resets every competition day slot to Unassigned while preserving historical integrity.',
    deletedScope: [
      'All unreferenced scheduled, draft, and Problem Pool challenge records',
      'All competition day slot assignments (Days 1–N reset to Missing / Unassigned)',
      'Problems referenced by historical submissions/sessions are safely archived (never orphaned) and hidden from schedules',
    ],
    preservedScope: [
      'All historical submissions, code snapshots, audit logs, and point ledger records',
      'All student accounts, streaks, and administrator credentials',
      'Competition dates, Event Settings, and active Scoring Configuration',
    ],
  },
};

export function TruncateProblemsModal({
  isOpen,
  onClose,
  onExecuteTruncate,
  futureCount = 0,
  totalScheduledAndPoolCount = 0,
  onCompleted,
}) {
  const [selectedKey, setSelectedKey] = useState(null);
  const [step, setStep] = useState('select'); // 'select' | 'phrase' | 'final'
  const [typedPhrase, setTypedPhrase] = useState('');
  const [executing, setExecuting] = useState(false);
  const [errorMessage, setErrorMessage] = useState('');

  if (!isOpen) return null;

  const selectedOption = selectedKey ? TRUNCATE_OPTIONS[selectedKey] : null;
  const phraseMatches = Boolean(selectedOption && typedPhrase === selectedOption.phrase);

  const resetAndClose = () => {
    if (executing) return;
    setSelectedKey(null);
    setStep('select');
    setTypedPhrase('');
    setErrorMessage('');
    onClose();
  };

  const handleChooseOption = (optionKey) => {
    setSelectedKey(optionKey);
    setTypedPhrase('');
    setErrorMessage('');
    setStep('phrase');
  };

  const handleConfirmExecute = async () => {
    if (!selectedOption || !phraseMatches || executing) return;
    setExecuting(true);
    setErrorMessage('');
    const res = await onExecuteTruncate(selectedOption.key, typedPhrase);
    setExecuting(false);

    if (!res.ok) {
      const msg = res.error || 'Truncate problems operation failed.';
      setErrorMessage(msg);
      toast.error(msg);
      return;
    }

    toast.success(res.result?.summary_message || `${selectedOption.buttonLabel} completed.`);
    if (onCompleted) onCompleted(res.result);
    setSelectedKey(null);
    setStep('select');
    setTypedPhrase('');
    onClose();
  };

  return (
    <div
      data-testid="truncate-problems-modal"
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#252640]/55 p-4 backdrop-blur-xs"
      onClick={resetAndClose}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="max-h-[92vh] w-full max-w-2xl overflow-y-auto rounded-3xl border border-[#FFC7C4] bg-white p-6 text-xs shadow-2xl sm:p-7"
      >
        {/* Header */}
        <div className="flex items-start justify-between gap-3 border-b border-[#FFE0DE] pb-4">
          <div className="flex items-start gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl bg-[#FFEBE9] text-[#C8433E]">
              <AlertTriangle className="h-5 w-5" />
            </div>
            <div>
              <h3 className="text-lg font-extrabold text-[#252640]">Truncate Problems</h3>
              <p className="mt-0.5 text-[#525573]">
                Safely clear future or all competition problems without deleting student accounts,
                submission history, scoring ledger, or competition settings.
              </p>
            </div>
          </div>
          <button
            type="button"
            disabled={executing}
            onClick={resetAndClose}
            aria-label="Close truncate problems dialog"
            className="rounded-xl p-1.5 text-[#777B98] hover:bg-[#F0F1FA] disabled:opacity-50"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Step 1: Select Deletion Scope */}
        {step === 'select' && (
          <div className="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-2">
            {[TRUNCATE_OPTIONS.future_problems, TRUNCATE_OPTIONS.all_problems].map((opt) => {
              const targetCount =
                opt.key === 'future_problems' ? futureCount : totalScheduledAndPoolCount;
              return (
                <div
                  key={opt.key}
                  className="flex flex-col justify-between rounded-2xl border border-[#FFD6D3] bg-[#FFF9F8] p-4"
                >
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <h4 className="text-sm font-extrabold text-[#252640]">{opt.title}</h4>
                      <span className="rounded-lg bg-[#FFEBE9] px-2 py-0.5 text-[10px] font-extrabold text-[#C8433E]">
                        {targetCount} target(s)
                      </span>
                    </div>
                    <p className="mt-2 leading-relaxed text-[#525573]">{opt.description}</p>

                    <div className="mt-3 rounded-xl border border-[#FFE0DE] bg-white p-3 text-[11px]">
                      <p className="font-extrabold text-[#C8433E]">Will Delete / Clear:</p>
                      <ul className="mt-1 space-y-1 text-[#525573]">
                        {opt.deletedScope.map((item) => (
                          <li key={item}>• {item}</li>
                        ))}
                      </ul>
                    </div>

                    <div className="mt-2.5 rounded-xl border border-[#B9EBD7] bg-[#E5F8F0]/45 p-3 text-[11px]">
                      <p className="font-extrabold text-[#1E8E68]">Will Preserve:</p>
                      <ul className="mt-1 space-y-1 text-[#252640]">
                        {opt.preservedScope.map((item) => (
                          <li key={item}>• {item}</li>
                        ))}
                      </ul>
                    </div>
                  </div>

                  <button
                    type="button"
                    onClick={() => handleChooseOption(opt.key)}
                    className="mt-4 inline-flex w-full items-center justify-center gap-1.5 rounded-xl bg-[#C8433E] px-4 py-2.5 text-xs font-extrabold text-white transition hover:bg-[#B23631]"
                  >
                    <Trash2 className="h-4 w-4" />
                    <span>{opt.buttonLabel}</span>
                  </button>
                </div>
              );
            })}
          </div>
        )}

        {/* Step 2: Mandatory Exact Phrase Confirmation */}
        {step === 'phrase' && selectedOption && (
          <div className="mt-5 space-y-4">
            <div className="rounded-2xl border border-[#FFC7C4] bg-[#FFF5F5] p-4">
              <p className="text-sm font-extrabold text-[#252640]">{selectedOption.title}</p>
              <p className="mt-1 text-[#525573]">{selectedOption.description}</p>
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div className="rounded-2xl border border-[#FFC7C4] bg-[#FFF9F8] p-3.5 text-[11px]">
                <p className="font-extrabold text-[#C8433E]">Will Be Cleared / Removed</p>
                <ul className="mt-1.5 space-y-1 text-[#525573]">
                  {selectedOption.deletedScope.map((item) => (
                    <li key={item}>• {item}</li>
                  ))}
                </ul>
              </div>
              <div className="rounded-2xl border border-[#B9EBD7] bg-[#E5F8F0]/60 p-3.5 text-[11px]">
                <p className="flex items-center gap-1.5 font-extrabold text-[#1E8E68]">
                  <ShieldCheck className="h-4 w-4" /> Strictly Preserved
                </p>
                <ul className="mt-1.5 space-y-1 text-[#252640]">
                  {selectedOption.preservedScope.map((item) => (
                    <li key={item}>• {item}</li>
                  ))}
                </ul>
              </div>
            </div>

            <div>
              <label
                htmlFor="truncate-problems-phrase"
                className="mb-1.5 block font-bold text-[#252640]"
              >
                Type <code className="rounded bg-[#FFEBE9] px-1.5 py-0.5 text-[#C8433E]">{selectedOption.phrase}</code> exactly to continue:
              </label>
              <input
                id="truncate-problems-phrase"
                type="text"
                value={typedPhrase}
                onChange={(e) => setTypedPhrase(e.target.value)}
                placeholder={selectedOption.phrase}
                autoComplete="off"
                className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3.5 py-2.5 font-mono text-xs font-bold text-[#252640] outline-none focus:border-[#C8433E] focus:bg-white"
              />
            </div>

            <div className="flex flex-wrap justify-between gap-2 pt-2">
              <button
                type="button"
                onClick={() => {
                  setStep('select');
                  setTypedPhrase('');
                  setErrorMessage('');
                }}
                className="rounded-xl border border-[#E9E9F2] px-4 py-2 font-bold text-[#525573] hover:bg-[#F6F7FC]"
              >
                Back to Options
              </button>
              <button
                type="button"
                disabled={!phraseMatches}
                onClick={() => setStep('final')}
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#C8433E] px-4 py-2 font-extrabold text-white transition hover:bg-[#B23631] disabled:cursor-not-allowed disabled:opacity-45"
              >
                Continue to Final Confirmation
              </button>
            </div>
          </div>
        )}

        {/* Step 3: Mandatory Final Confirmation Before Execution */}
        {step === 'final' && selectedOption && (
          <div className="mt-5 space-y-4">
            <div className="rounded-2xl border border-[#FFC7C4] bg-[#FFEBE9] p-4">
              <p className="text-sm font-extrabold text-[#C8433E]">
                Final Confirmation Required: {selectedOption.buttonLabel}
              </p>
              <p className="mt-1.5 leading-relaxed text-[#7A2A27]">
                You confirmed phrase <code className="font-mono font-bold">{selectedOption.phrase}</code>.
                Executing now runs an atomic database transaction and records this action permanently in Audit Logs.
              </p>
            </div>

            {errorMessage && (
              <div className="rounded-xl border border-[#FFC7C4] bg-[#FFEBE9] px-3.5 py-2.5 font-bold text-[#C8433E]">
                {errorMessage}
              </div>
            )}

            <div className="flex flex-wrap justify-between gap-2 pt-2">
              <button
                type="button"
                disabled={executing}
                onClick={() => setStep('phrase')}
                className="rounded-xl border border-[#E9E9F2] px-4 py-2 font-bold text-[#525573] hover:bg-[#F6F7FC] disabled:opacity-50"
              >
                Go Back
              </button>
              <button
                type="button"
                disabled={executing || !phraseMatches}
                onClick={handleConfirmExecute}
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#C8433E] px-5 py-2.5 font-extrabold text-white shadow-xs transition hover:bg-[#B23631] disabled:cursor-not-allowed disabled:opacity-50"
              >
                <Trash2 className="h-4 w-4" />
                <span>{executing ? 'Executing Cleanup...' : `Confirm & ${selectedOption.buttonLabel}`}</span>
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
