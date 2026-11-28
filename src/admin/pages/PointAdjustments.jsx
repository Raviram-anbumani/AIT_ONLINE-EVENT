import { CheckCircle2, Lock, PlusCircle, Search, ShieldCheck } from 'lucide-react';
import { useMemo, useState } from 'react';
import { toast } from 'sonner';
import { formatISTTimeString } from '../../utils/dates';
import { hasPermission, PERMISSIONS } from '../../utils/permissions';
import { useAdminAuth } from '../auth/AdminAuthContext';
import { useAdminData } from '../context/AdminDataContext';

export default function PointAdjustments() {
  const { adminUser } = useAdminAuth();
  const { students, adjustments, settings, adjustPoints } = useAdminData();

  const canAdjust = hasPermission(adminUser, PERMISSIONS.PERFORM_POINT_ADJUSTMENTS, settings);

  const [studentQuery, setStudentQuery] = useState('');
  const [selectedStudentId, setSelectedStudentId] = useState(students[0]?.id || '');
  const [amount, setAmount] = useState('5');
  const [reason, setReason] = useState('');
  const [note, setNote] = useState('');
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [historyFilter, setHistoryFilter] = useState('');

  const matchingStudents = useMemo(() => {
    const q = studentQuery.trim().toLowerCase();
    if (!q) return students.slice(0, 25);
    return students
      .filter(
        (s) =>
          s.name.toLowerCase().includes(q) ||
          s.regNo.toLowerCase().includes(q) ||
          s.leetcodeUsername.toLowerCase().includes(q)
      )
      .slice(0, 25);
  }, [students, studentQuery]);

  const selectedStudent = useMemo(
    () => students.find((s) => s.id === selectedStudentId) || matchingStudents[0] || null,
    [students, selectedStudentId, matchingStudents]
  );

  const numericAmount = Number(amount) || 0;
  const previewNewTotal = (selectedStudent?.points || 0) + numericAmount;

  const filteredHistory = useMemo(() => {
    const q = historyFilter.trim().toLowerCase();
    if (!q) return adjustments;
    return adjustments.filter(
      (a) =>
        a.studentName.toLowerCase().includes(q) ||
        a.regNo.toLowerCase().includes(q) ||
        a.reason.toLowerCase().includes(q) ||
        a.adminName.toLowerCase().includes(q)
    );
  }, [adjustments, historyFilter]);

  const handleOpenConfirm = (e) => {
    e.preventDefault();
    if (!selectedStudent) {
      toast.error('Select a valid student.');
      return;
    }
    if (!numericAmount || Number.isNaN(numericAmount)) {
      toast.error('Enter a non-zero adjustment amount.');
      return;
    }
    if (!reason.trim()) {
      toast.error('A mandatory reason is required for every point adjustment.');
      return;
    }
    setConfirmOpen(true);
  };

  const handleConfirmApply = async () => {
    const res = await adjustPoints({
      student: selectedStudent,
      amount: numericAmount,
      reason,
      note,
    });
    if (!res.ok) {
      toast.error(res.error);
      return;
    }
    toast.success(`Adjusted ${selectedStudent.name} (${res.adjustment.previousPoints} → ${res.adjustment.newPoints}).`);
    setReason('');
    setNote('');
    setConfirmOpen(false);
  };

  return (
    <div className="space-y-6">
      {!canAdjust ? (
        <div className="flex items-center gap-2.5 rounded-2xl border border-[#FDE29B] bg-[#FFF5D9] px-5 py-4 text-xs font-bold text-[#A26E00]">
          <Lock className="h-4 w-4 shrink-0" />
          <span>
            Manual point adjustments are currently disabled in Event Settings. Automatic scoring
            from verified submissions continues normally.
          </span>
        </div>
      ) : (
        <section className="card-surface rounded-3xl p-6 sm:p-7">
          <div className="flex items-center gap-2 border-b border-[#E9E9F2] pb-4">
            <PlusCircle className="h-5 w-5 text-[#7357E8]" />
            <div>
              <h2 className="text-base font-extrabold text-[#252640]">
                Exceptional Point Correction
              </h2>
              <p className="text-xs text-[#777B98]">
                Adjustments append an immutable transaction without overwriting historical activity
              </p>
            </div>
          </div>

          <form onSubmit={handleOpenConfirm} className="mt-5 grid grid-cols-1 gap-4 lg:grid-cols-12 text-xs">
            <div className="lg:col-span-5 space-y-3">
              <div>
                <label className="mb-1 block font-bold text-[#252640]">
                  Find Student (Name / Reg No)
                </label>
                <div className="relative">
                  <Search className="pointer-events-none absolute top-1/2 left-3 h-3.5 w-3.5 -translate-y-1/2 text-[#777B98]" />
                  <input
                    type="text"
                    value={studentQuery}
                    onChange={(e) => setStudentQuery(e.target.value)}
                    placeholder="Search student by name or register number..."
                    className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] py-2 pr-3 pl-9 outline-none focus:border-[#7357E8] focus:bg-white"
                  />
                </div>
              </div>

              <div>
                <label className="mb-1 block font-bold text-[#252640]">Select Student</label>
                <select
                  value={selectedStudent?.id || ''}
                  onChange={(e) => setSelectedStudentId(e.target.value)}
                  className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 font-bold outline-none focus:border-[#7357E8]"
                >
                  {matchingStudents.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name} ({s.regNo}) — {s.points} pts
                    </option>
                  ))}
                </select>
              </div>

              {selectedStudent && (
                <div className="grid grid-cols-3 gap-2 rounded-2xl border border-[#D6CBFF] bg-[#EEE9FF]/50 p-3 text-center">
                  <div>
                    <p className="text-[10px] font-bold text-[#777B98]">Current Total</p>
                    <p className="mt-0.5 text-base font-extrabold text-[#252640]">
                      {selectedStudent.points}
                    </p>
                  </div>
                  <div>
                    <p className="text-[10px] font-bold text-[#777B98]">Adjustment</p>
                    <p
                      className={`mt-0.5 text-base font-extrabold ${
                        numericAmount >= 0 ? 'text-[#1E8E68]' : 'text-[#C8433E]'
                      }`}
                    >
                      {numericAmount > 0 ? `+${numericAmount}` : numericAmount}
                    </p>
                  </div>
                  <div>
                    <p className="text-[10px] font-bold text-[#777B98]">New Total</p>
                    <p className="mt-0.5 text-base font-extrabold text-[#5741C8]">
                      {previewNewTotal}
                    </p>
                  </div>
                </div>
              )}
            </div>

            <div className="lg:col-span-7 space-y-3">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <div>
                  <label className="mb-1 block font-bold text-[#252640]">
                    Adjustment Amount (+/-)
                  </label>
                  <input
                    type="number"
                    value={amount}
                    onChange={(e) => setAmount(e.target.value)}
                    placeholder="e.g. +10 or -5"
                    className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 font-extrabold outline-none focus:border-[#7357E8] focus:bg-white"
                  />
                </div>
                <div className="sm:col-span-2">
                  <label className="mb-1 block font-bold text-[#252640]">
                    Mandatory Reason
                  </label>
                  <input
                    type="text"
                    value={reason}
                    onChange={(e) => setReason(e.target.value)}
                    placeholder="e.g. Reverified morning submission timestamp error"
                    className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 outline-none focus:border-[#7357E8] focus:bg-white"
                  />
                </div>
              </div>

              <div>
                <label className="mb-1 block font-bold text-[#252640]">
                  Supporting Note (Optional)
                </label>
                <textarea
                  rows={2}
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                  placeholder="Optional reference link or audit note..."
                  className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2 outline-none focus:border-[#7357E8] focus:bg-white"
                />
              </div>

              <div className="flex justify-end pt-1">
                <button
                  type="submit"
                  className="inline-flex items-center gap-2 rounded-xl btn-primary-gradient px-5 py-2.5 text-xs font-bold text-white shadow-sm"
                >
                  <ShieldCheck className="h-4 w-4" />
                  Review &amp; Apply Adjustment
                </button>
              </div>
            </div>
          </form>
        </section>
      )}

      {/* Adjustment History */}
      <section className="card-surface overflow-hidden rounded-3xl">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E9E9F2] p-5">
          <div>
            <h3 className="text-base font-extrabold text-[#252640]">
              Adjustment History ({filteredHistory.length})
            </h3>
            <p className="text-xs text-[#777B98]">Full traceable history of manual score corrections</p>
          </div>
          <div className="relative w-64">
            <Search className="pointer-events-none absolute top-1/2 left-3 h-3.5 w-3.5 -translate-y-1/2 text-[#777B98]" />
            <input
              type="text"
              value={historyFilter}
              onChange={(e) => setHistoryFilter(e.target.value)}
              placeholder="Filter student, reason, admin..."
              className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] py-2 pr-3 pl-9 text-xs outline-none focus:border-[#7357E8]"
            />
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-[#E9E9F2] bg-[#F6F7FC] text-[11px] font-extrabold uppercase text-[#777B98]">
                <th className="px-4 py-3">Student</th>
                <th className="px-4 py-3">Delta</th>
                <th className="px-4 py-3">Previous → New</th>
                <th className="px-4 py-3">Reason</th>
                <th className="px-4 py-3">Admin</th>
                <th className="px-4 py-3">Timestamp (IST)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E9E9F2]">
              {filteredHistory.map((row) => (
                <tr key={row.id} className="hover:bg-[#F6F7FC]/75">
                  <td className="px-4 py-3">
                    <p className="font-bold text-[#252640]">{row.studentName}</p>
                    <p className="text-[11px] text-[#777B98]">{row.regNo}</p>
                  </td>
                  <td className="px-4 py-3">
                    <span
                      className={`rounded-full px-2.5 py-0.5 font-extrabold ${
                        row.amount >= 0
                          ? 'bg-[#E5F8F0] text-[#1E8E68]'
                          : 'bg-[#FFEBE9] text-[#C8433E]'
                      }`}
                    >
                      {row.amount > 0 ? `+${row.amount}` : row.amount}
                    </span>
                  </td>
                  <td className="px-4 py-3 font-bold text-[#252640] tabular-nums">
                    {row.previousPoints} → <span className="text-[#5741C8]">{row.newPoints}</span>
                  </td>
                  <td className="px-4 py-3">
                    <p className="font-semibold text-[#252640]">{row.reason}</p>
                    {row.note && <p className="text-[11px] text-[#777B98]">{row.note}</p>}
                  </td>
                  <td className="px-4 py-3">
                    <p className="font-bold text-[#252640]">{row.adminName}</p>
                    <p className="text-[10px] text-[#777B98]">{row.adminRole}</p>
                  </td>
                  <td className="px-4 py-3 whitespace-nowrap text-[#777B98]">
                    {formatISTTimeString(row.timestamp)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Confirmation Modal */}
      {confirmOpen && selectedStudent && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#252640]/40 p-4 backdrop-blur-xs">
          <div className="w-full max-w-md rounded-3xl border border-[#E9E9F2] bg-white p-6 shadow-2xl text-xs">
            <h3 className="text-lg font-extrabold text-[#252640]">Confirm Point Adjustment</h3>
            <p className="mt-1 text-[#777B98]">
              Applying to <strong>{selectedStudent.name}</strong> ({selectedStudent.regNo}):
            </p>
            <div className="mt-3 rounded-2xl bg-[#F6F7FC] p-4 space-y-1">
              <p>
                <strong>Change:</strong> {numericAmount > 0 ? `+${numericAmount}` : numericAmount} pts
              </p>
              <p>
                <strong>Score Transition:</strong> {selectedStudent.points} →{' '}
                <strong className="text-[#5741C8]">{previewNewTotal} pts</strong>
              </p>
              <p>
                <strong>Reason:</strong> {reason}
              </p>
            </div>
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
                onClick={handleConfirmApply}
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#45CDA0] px-4 py-2 font-extrabold text-white"
              >
                <CheckCircle2 className="h-4 w-4" /> Confirm &amp; Log
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
