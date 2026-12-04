import { AnimatePresence, motion } from 'framer-motion';
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  FileSpreadsheet,
  ShieldAlert,
  Upload,
  X,
  XCircle,
} from 'lucide-react';
import { useState } from 'react';
import { toast } from 'sonner';
import { DifficultyBadge } from '../../components/common/StatusBadge';
import { formatCalendarCardDate } from '../../utils/dates';

const STATUS_BADGE = {
  Ready: 'border-[#B9EBD7] bg-[#E5F8F0] text-[#1E8E68]',
  'Will Assign': 'border-[#B9EBD7] bg-[#E5F8F0] text-[#1E8E68]',
  'Queued (Pool)': 'border-[#C5E3FC] bg-[#EAF4FE] text-[#1D5FA8]',
  Conflict: 'border-[#FDE29B] bg-[#FFF5D9] text-[#A26E00]',
  'Protected Conflict': 'border-[#FFC7C4] bg-[#FFEBE9] text-[#C8433E]',
  Invalid: 'border-[#FFC7C4] bg-[#FFEBE9] text-[#C8433E]',
  'Invalid (Skipped)': 'border-[#FFC7C4] bg-[#FFEBE9] text-[#C8433E]',
  'Invalid (Will Skip)': 'border-[#FFC7C4] bg-[#FFEBE9] text-[#C8433E]',
  'Extra (Skipped)': 'border-[#E9E9F2] bg-[#F0F1FA] text-[#777B98]',
  'Extra (Invalid)': 'border-[#FFC7C4] bg-[#FFEBE9] text-[#C8433E]',
};

export function ExcelBulkUploadModal({
  settings,
  totalDays,
  onClose,
  onDownloadTemplate,
  onPreview,
  onCommit,
}) {
  const [selectedFile, setSelectedFile] = useState(null);
  const [preview, setPreview] = useState(null);
  const [loadingPreview, setLoadingPreview] = useState(false);
  const [committing, setCommitting] = useState(false);
  const [conflictMode, setConflictMode] = useState('cancel');
  const [skipInvalidRows, setSkipInvalidRows] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');

  const handleFileChange = (e) => {
    const file = e.target.files?.[0] || null;
    setSelectedFile(file);
    setPreview(null);
    setConflictMode('cancel');
    setSkipInvalidRows(false);
    setErrorMsg('');
  };

  const handlePreviewClick = async () => {
    if (!selectedFile) {
      setErrorMsg('Please select a .xlsx Excel file first.');
      return;
    }
    setErrorMsg('');
    setLoadingPreview(true);
    const res = await onPreview(selectedFile);
    setLoadingPreview(false);
    if (!res.ok) {
      setErrorMsg(res.error);
      return;
    }
    setPreview(res.preview);
    setConflictMode(res.preview?.conflicts_count > 0 ? 'cancel' : 'skip_conflicts');
    setSkipInvalidRows(false);
  };

  const handleCommitClick = async () => {
    if (!selectedFile || !preview) return;
    if (preview.workbook_errors?.length > 0) {
      setErrorMsg(preview.workbook_errors.join(' '));
      return;
    }
    if (preview.conflicts_count > 0 && conflictMode === 'cancel') {
      toast.info('Excel import cancelled — existing scheduled challenges were preserved.');
      onClose();
      return;
    }
    if (preview.invalid_in_window_count > 0 && !skipInvalidRows) {
      setErrorMsg(
        'Please resolve validation errors in your Excel file or check the option to skip invalid rows without shifting later days.'
      );
      return;
    }
    setErrorMsg('');
    setCommitting(true);
    const res = await onCommit(selectedFile, {
      conflictMode: preview.conflicts_count > 0 ? conflictMode : 'cancel',
      skipInvalidRows,
    });
    setCommitting(false);
    if (!res.ok) {
      setErrorMsg(res.error);
      return;
    }
    toast.success(res.result?.summary_message || 'Excel problems imported cleanly!');
    onClose();
  };

  const startLabel = formatCalendarCardDate(settings.startDate);
  const endLabel = formatCalendarCardDate(settings.endDate);
  const hasBlockingInvalid =
    Boolean(preview?.workbook_errors?.length) ||
    (Number(preview?.invalid_in_window_count || 0) > 0 && !skipInvalidRows);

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
          initial={{ opacity: 0, scale: 0.96, y: 12 }}
          animate={{ opacity: 1, scale: 1, y: 0 }}
          onClick={(e) => e.stopPropagation()}
          className="relative flex max-h-[92vh] w-full max-w-4xl flex-col overflow-hidden rounded-3xl border border-[#E9E9F2] bg-white shadow-2xl"
        >
          {/* Header */}
          <div className="flex items-start justify-between gap-3 border-b border-[#E9E9F2] px-6 py-5">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-[#EEE9FF] text-[#5741C8]">
                <FileSpreadsheet className="h-5 w-5" />
              </div>
              <div>
                <h3 className="text-lg font-extrabold text-[#252640]">
                  Upload Problems from Excel
                </h3>
                <p className="text-xs text-[#777B98]">
                  Bulk schedule consecutive competition days cleanly from an `.xlsx` workbook
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={onClose}
              aria-label="Close Excel upload modal"
              className="rounded-xl p-1.5 text-[#777B98] hover:bg-[#F0F1FA]"
            >
              <X className="h-5 w-5" />
            </button>
          </div>

          <div className="flex-1 space-y-5 overflow-y-auto px-6 py-5 text-xs">
            {/* Competition Scope Summary */}
            <div className="grid grid-cols-1 gap-3 rounded-2xl border border-[#D6CBFF] bg-[#F6F7FC] p-4 sm:grid-cols-3">
              <div>
                <p className="text-[11px] font-bold uppercase text-[#777B98]">
                  Competition Start Date
                </p>
                <p className="mt-0.5 text-sm font-extrabold text-[#252640]">
                  {startLabel}{' '}
                  <span className="text-[11px] font-semibold text-[#777B98]">
                    ({settings.startDate})
                  </span>
                </p>
              </div>
              <div>
                <p className="text-[11px] font-bold uppercase text-[#777B98]">
                  Competition End Date
                </p>
                <p className="mt-0.5 text-sm font-extrabold text-[#252640]">
                  {endLabel}{' '}
                  <span className="text-[11px] font-semibold text-[#777B98]">
                    ({settings.endDate})
                  </span>
                </p>
              </div>
              <div>
                <p className="text-[11px] font-bold uppercase text-[#777B98]">
                  Total Competition Days
                </p>
                <p className="mt-0.5 text-sm font-extrabold text-[#5741C8]">
                  {totalDays} {totalDays === 1 ? 'Day' : 'Days'} (Max {totalDays} imported)
                </p>
              </div>
            </div>

            {/* File Selector & Format Info */}
            <div className="rounded-2xl border border-dashed border-[#D6CBFF] bg-white p-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="font-extrabold text-[#252640]">
                    Select Excel Workbook (.xlsx only)
                  </p>
                  <p className="mt-0.5 text-[11px] text-[#777B98]">
                    17-column `.xlsx` template: Required <strong>Problem Title</strong>,{' '}
                    <strong>Difficulty</strong> (Easy / Medium / Hard) &amp;{' '}
                    <strong>Problem Description</strong> + optional LeetCode URL, IO formats, examples, constraints, starter templates &amp; notes. First N valid problems fill Days 1–{totalDays}; extra valid problems queue to Problem Pool.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={onDownloadTemplate}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-[#D6CBFF] bg-[#EEE9FF]/70 px-3 py-1.5 font-bold text-[#5741C8] hover:bg-[#EEE9FF]"
                >
                  <Download className="h-3.5 w-3.5" />
                  Download Template
                </button>
              </div>

              <div className="mt-3 flex flex-wrap items-center gap-3">
                <label className="inline-flex cursor-pointer items-center gap-2 rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-4 py-2 font-bold text-[#252640] hover:border-[#7357E8]">
                  <Upload className="h-4 w-4 text-[#7357E8]" />
                  <span>{selectedFile ? 'Choose Another File' : 'Select .xlsx File'}</span>
                  <input
                    type="file"
                    accept=".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                    onChange={handleFileChange}
                    className="hidden"
                  />
                </label>

                <span className="font-semibold text-[#525573]">
                  {selectedFile ? (
                    <>
                      Selected: <strong className="text-[#252640]">{selectedFile.name}</strong> (
                      {(selectedFile.size / 1024).toFixed(1)} KB)
                    </>
                  ) : (
                    'No file chosen yet'
                  )}
                </span>

                <button
                  type="button"
                  disabled={!selectedFile || loadingPreview}
                  onClick={handlePreviewClick}
                  className="ml-auto inline-flex items-center gap-1.5 rounded-xl btn-primary-gradient px-4 py-2 font-bold text-white shadow-sm disabled:opacity-50"
                >
                  <FileSpreadsheet className="h-4 w-4" />
                  {loadingPreview ? 'Parsing Workbook...' : 'Upload and Preview'}
                </button>
              </div>
            </div>

            {errorMsg && (
              <div className="flex items-start gap-2 rounded-2xl border border-[#FFC7C4] bg-[#FFEBE9] px-4 py-3 font-bold text-[#C8433E]">
                <XCircle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{errorMsg}</span>
              </div>
            )}

            {/* Preview Section */}
            {preview && (
              <div className="space-y-4">
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
                  <div className="rounded-2xl border border-[#E9E9F2] bg-[#F6F7FC] p-3">
                    <p className="text-[10px] font-bold uppercase text-[#777B98]">
                      Valid Problems
                    </p>
                    <p className="mt-1 text-xl font-extrabold text-[#1E8E68]">
                      {preview.valid_problems_detected}
                    </p>
                  </div>
                  <div className="rounded-2xl border border-[#E9E9F2] bg-[#F6F7FC] p-3">
                    <p className="text-[10px] font-bold uppercase text-[#777B98]">
                      Competition Days
                    </p>
                    <p className="mt-1 text-xl font-extrabold text-[#252640]">
                      {preview.total_competition_days}
                    </p>
                  </div>
                  <div className="rounded-2xl border border-[#D6CBFF] bg-[#EEE9FF]/55 p-3">
                    <p className="text-[10px] font-bold uppercase text-[#5741C8]">
                      Will Be Scheduled
                    </p>
                    <p className="mt-1 text-xl font-extrabold text-[#5741C8]">
                      {preview.problems_to_schedule}
                    </p>
                  </div>
                  <div className="rounded-2xl border border-[#FDE29B] bg-[#FFF5D9]/70 p-3">
                    <p className="text-[10px] font-bold uppercase text-[#A26E00]">
                      Remaining Empty
                    </p>
                    <p className="mt-1 text-xl font-extrabold text-[#A26E00]">
                      {preview.remaining_empty_slots}
                    </p>
                  </div>
                  <div className="col-span-2 rounded-2xl border border-[#E9E9F2] bg-[#F6F7FC] p-3 sm:col-span-1">
                    <p className="text-[10px] font-bold uppercase text-[#777B98]">
                      Queued to Pool
                    </p>
                    <p className="mt-1 text-xl font-extrabold text-[#1D5FA8]">
                      {preview.pooled_count ?? preview.pooled_problems_count ?? preview.extra_problems_skipped ?? 0}
                    </p>
                  </div>
                </div>

                {preview.workbook_errors?.length > 0 && (
                  <div className="space-y-1 rounded-2xl border border-[#FFC7C4] bg-[#FFEBE9] p-4 text-[#9F332F]">
                    <p className="font-extrabold text-[#C8433E]">Workbook Validation Errors</p>
                    {preview.workbook_errors.map((err) => (
                      <p key={err} className="font-semibold">
                        • {err}
                      </p>
                    ))}
                  </div>
                )}

                {preview.warnings?.length > 0 && (
                  <div className="space-y-1 rounded-2xl border border-[#FDE29B] bg-[#FFF5D9] p-4 text-[#8A5D00]">
                    {preview.warnings.map((w) => (
                      <p key={w} className="flex items-start gap-1.5 font-semibold">
                        <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                        <span>{w}</span>
                      </p>
                    ))}
                  </div>
                )}

                {preview.invalid_in_window_count > 0 && (
                  <label className="flex cursor-pointer items-start gap-2.5 rounded-2xl border border-[#FFC7C4] bg-[#FFEBE9]/70 p-3.5 font-semibold text-[#9F332F]">
                    <input
                      type="checkbox"
                      checked={skipInvalidRows}
                      onChange={(e) => setSkipInvalidRows(e.target.checked)}
                      className="mt-0.5 accent-[#C8433E]"
                    />
                    <span>
                      Explicitly skip {preview.invalid_in_window_count} invalid row(s) so the First-N valid problems fill consecutive competition days in order without leaving unintended gaps.
                    </span>
                  </label>
                )}

                {/* Conflict Decision Panel */}
                {preview.conflicts_count > 0 && (
                  <div className="space-y-2.5 rounded-2xl border border-[#FDE29B] bg-[#FFF5D9]/65 p-4">
                    <div className="flex items-center gap-2 font-extrabold text-[#8A5D00]">
                      <ShieldAlert className="h-4 w-4 shrink-0" />
                      <span>
                        {preview.conflicts_count} competition day(s) already have scheduled challenges (
                        {preview.protected_conflicts_count} protected, {preview.replaceable_conflicts_count} future unsubmitted)
                      </span>
                    </div>
                    <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                      <label className="flex cursor-pointer items-start gap-2 rounded-xl border border-[#E9E9F2] bg-white p-3">
                        <input
                          type="radio"
                          name="conflictMode"
                          checked={conflictMode === 'cancel'}
                          onChange={() => setConflictMode('cancel')}
                          className="mt-0.5 accent-[#C8433E]"
                        />
                        <div>
                          <p className="font-extrabold text-[#252640]">Cancel Import</p>
                          <p className="text-[11px] text-[#777B98]">
                            Leave all existing challenges unchanged.
                          </p>
                        </div>
                      </label>
                      <label className="flex cursor-pointer items-start gap-2 rounded-xl border border-[#E9E9F2] bg-white p-3">
                        <input
                          type="radio"
                          name="conflictMode"
                          checked={conflictMode === 'skip_conflicts'}
                          onChange={() => setConflictMode('skip_conflicts')}
                          className="mt-0.5 accent-[#7357E8]"
                        />
                        <div>
                          <p className="font-extrabold text-[#252640]">Skip Conflicting Days</p>
                          <p className="text-[11px] text-[#777B98]">
                            Import only unassigned competition days.
                          </p>
                        </div>
                      </label>
                      <label
                        className={`flex items-start gap-2 rounded-xl border border-[#E9E9F2] bg-white p-3 ${
                          preview.protected_conflicts_count > 0
                            ? 'cursor-not-allowed opacity-55'
                            : 'cursor-pointer'
                        }`}
                      >
                        <input
                          type="radio"
                          name="conflictMode"
                          disabled={preview.protected_conflicts_count > 0}
                          checked={conflictMode === 'replace_future'}
                          onChange={() => setConflictMode('replace_future')}
                          className="mt-0.5 accent-[#7357E8]"
                        />
                        <div>
                          <p className="font-extrabold text-[#252640]">
                            Replace Future Unsubmitted
                          </p>
                          <p className="text-[11px] text-[#777B98]">
                            {preview.protected_conflicts_count > 0
                              ? 'Blocked: some conflicting days have submissions or are opened.'
                              : 'Explicitly overwrite unsubmitted future challenges.'}
                          </p>
                        </div>
                      </label>
                    </div>
                  </div>
                )}

                {/* Preview Table */}
                {preview.rows?.length > 0 && (
                  <div className="overflow-hidden rounded-2xl border border-[#E9E9F2]">
                    <div className="max-h-72 overflow-x-auto overflow-y-auto">
                      <table className="w-full border-collapse text-left text-xs">
                        <thead className="sticky top-0 z-10 border-b border-[#E9E9F2] bg-[#F6F7FC] text-[11px] font-extrabold uppercase text-[#777B98]">
                          <tr>
                            <th className="px-4 py-2.5">Competition Day</th>
                            <th className="px-4 py-2.5">Competition Date</th>
                            <th className="px-4 py-2.5">Problem Title</th>
                            <th className="px-4 py-2.5">Difficulty</th>
                            <th className="px-4 py-2.5">Import Status</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-[#E9E9F2]">
                          {preview.rows.map((row) => (
                            <tr key={`${row.excel_row}-${row.sequence_index}`} className="align-top">
                              <td className="px-4 py-2.5 font-extrabold text-[#5741C8] whitespace-nowrap">
                                {row.competition_day ? `Day ${row.competition_day}` : '—'}
                                <span className="block text-[10px] font-medium text-[#777B98]">
                                  Excel Row {row.excel_row}
                                </span>
                              </td>
                              <td className="px-4 py-2.5 font-semibold text-[#525573] whitespace-nowrap">
                                {row.competition_date
                                  ? formatCalendarCardDate(row.competition_date, row.competition_day)
                                  : 'Not imported'}
                              </td>
                              <td className="px-4 py-2.5">
                                <p className="font-bold text-[#252640]">{row.title}</p>
                                {row.leetcode_url && (
                                  <p className="truncate max-w-[260px] text-[11px] text-[#777B98]">
                                    {row.leetcode_url}
                                  </p>
                                )}
                                {row.existing_challenge && (
                                  <p className="mt-1 rounded-lg bg-[#FFF5D9]/80 px-2 py-1 text-[10px] font-semibold text-[#8A5D00]">
                                    Existing Day {row.existing_challenge.day_number}:{' '}
                                    <strong>{row.existing_challenge.title}</strong> (
                                    {row.existing_challenge.difficulty}
                                    {row.existing_challenge.submission_count > 0
                                      ? `, ${row.existing_challenge.submission_count} sub(s)`
                                      : ''}
                                    )
                                  </p>
                                )}
                                {row.errors?.map((err) => (
                                  <p key={err} className="mt-1 text-[11px] font-bold text-[#C8433E]">
                                    {err}
                                  </p>
                                ))}
                              </td>
                              <td className="px-4 py-2.5">
                                {row.difficulty === 'Easy' ||
                                row.difficulty === 'Medium' ||
                                row.difficulty === 'Hard' ? (
                                  <DifficultyBadge difficulty={row.difficulty} size="sm" />
                                ) : (
                                  <span className="font-bold text-[#C8433E]">{row.difficulty}</span>
                                )}
                              </td>
                              <td className="px-4 py-2.5 whitespace-nowrap">
                                <span
                                  className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-bold ${
                                    STATUS_BADGE[row.import_status] || STATUS_BADGE.Invalid
                                  }`}
                                >
                                  {row.import_status}
                                </span>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Footer */}
          <div className="flex items-center justify-end gap-2.5 border-t border-[#E9E9F2] bg-[#F6F7FC] px-6 py-4 text-xs">
            <button
              type="button"
              onClick={onClose}
              className="rounded-xl border border-[#E9E9F2] bg-white px-4 py-2 font-bold text-[#525573] hover:bg-[#F0F1FA]"
            >
              Cancel
            </button>
            {preview && (
              <button
                type="button"
                disabled={committing || hasBlockingInvalid}
                onClick={handleCommitClick}
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#45CDA0] px-5 py-2 font-extrabold text-white shadow-sm hover:brightness-95 disabled:opacity-45"
              >
                <CheckCircle2 className="h-4 w-4" />
                {committing
                  ? 'Importing...'
                  : preview.conflicts_count > 0 && conflictMode === 'cancel'
                  ? 'Close Without Importing'
                  : 'Confirm & Schedule Problems'}
              </button>
            )}
          </div>
        </motion.div>
      </motion.div>
    </AnimatePresence>
  );
}
