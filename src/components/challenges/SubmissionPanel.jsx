import { ShieldCheck } from 'lucide-react';
import { StatusBadge } from '../common/StatusBadge';
import { SubmissionForm } from './SubmissionForm';
import { SubmissionStatus } from './SubmissionStatus';

export function SubmissionPanel({ problem }) {
  return (
    <div className="space-y-5">
      <div className="card-surface rounded-3xl p-6 sm:p-7">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E9E9F2] pb-4">
          <div>
            <h2 className="text-lg font-extrabold text-[#252640]">Solution Submission</h2>
            <p className="mt-0.5 text-xs text-[#777B98]">
              Submission Deadline: 11:59 PM IST (12:00 AM – 11:59:59 PM IST)
            </p>
          </div>
          <StatusBadge status={problem.status} />
        </div>

        <div className="mt-4 flex items-start gap-2.5 rounded-2xl border border-[#D6CBFF] bg-[#EEE9FF]/60 p-3.5 text-xs text-[#5741C8]">
          <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0" />
          <p className="font-semibold leading-relaxed">
            Your solution is reviewed by the coding club. Difficulty points, solving-time bonus, and streak milestones calculate automatically upon acceptance using your original submission timestamp.
          </p>
        </div>

        <div className="mt-5 space-y-4">
          <SubmissionStatus problem={problem} />
          <SubmissionForm problem={problem} />
        </div>
      </div>
    </div>
  );
}
