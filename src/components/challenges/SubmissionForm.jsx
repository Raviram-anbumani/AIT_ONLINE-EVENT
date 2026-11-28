import { AlertCircle, Code2, ExternalLink, Link2, Send } from 'lucide-react';
import { useState } from 'react';
import { useAuth } from '../../context/AuthContext';
import { useChallenges } from '../../context/ChallengeContext';
import { SUBMISSION_STATUS } from '../../utils/calendarStatus';
import { evaluateSubmissionEligibility } from '../../utils/submissionRules';

export function SubmissionForm({ problem }) {
  const { user } = useAuth();
  const { now, submitSolution } = useChallenges();

  const existing = problem.submission;
  const eligibility = evaluateSubmissionEligibility({
    day: problem.day,
    now,
    existingSubmission: existing,
  });

  const [leetcodeUsername, setLeetcodeUsername] = useState(
    existing?.leetcodeUsername || user?.leetcodeUsername || ''
  );
  const [submissionUrl, setSubmissionUrl] = useState(existing?.submissionUrl || '');
  const [error, setError] = useState('');

  if (!eligibility.allowed) {
    if (
      problem.status === SUBMISSION_STATUS.CLOSED ||
      problem.status === SUBMISSION_STATUS.MISSED
    ) {
      return (
        <div className="pt-2">
          <a
            href={problem.leetcodeUrl}
            target="_blank"
            rel="noreferrer"
            className="flex w-full items-center justify-center gap-2 rounded-xl border border-[#7357E8] bg-[#EEE9FF]/60 px-5 py-3 text-sm font-bold text-[#5741C8] transition hover:bg-[#EEE9FF]"
          >
            <span>Practice on LeetCode</span>
            <ExternalLink className="h-4 w-4" />
          </a>
        </div>
      );
    }
    return null;
  }

  const sampleSubmissionUrl = `https://leetcode.com/problems/${problem.slug}/submissions/1476543210/`;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    const result = await submitSolution({
      day: problem.day,
      leetcodeUsername,
      submissionUrl,
    });
    if (!result.ok && result.error) {
      setError(result.error);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      {error && (
        <div className="flex items-start gap-2 rounded-xl border border-[#FFC7C4] bg-[#FFEBE9] px-4 py-3 text-xs font-semibold text-[#C8433E]">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <div>
        <label
          htmlFor="quest-lc-username"
          className="mb-1.5 block text-xs font-bold text-[#252640]"
        >
          LeetCode Username
        </label>
        <div className="relative">
          <Code2 className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-[#777B98]" />
          <input
            id="quest-lc-username"
            type="text"
            value={leetcodeUsername}
            onChange={(e) => setLeetcodeUsername(e.target.value)}
            placeholder="raviram"
            className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] py-2.5 pr-4 pl-10 text-sm outline-none transition focus:border-[#7357E8] focus:bg-white focus:ring-3 focus:ring-[#EEE9FF]"
          />
        </div>
      </div>

      <div>
        <div className="mb-1.5 flex items-center justify-between gap-2">
          <label
            htmlFor="quest-submission-url"
            className="block text-xs font-bold text-[#252640]"
          >
            LeetCode Submission URL
          </label>
          <button
            type="button"
            onClick={() => setSubmissionUrl(sampleSubmissionUrl)}
            className="text-[11px] font-bold text-[#7357E8] hover:underline"
          >
            Fill sample URL
          </button>
        </div>
        <div className="relative">
          <Link2 className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-[#777B98]" />
          <input
            id="quest-submission-url"
            type="url"
            value={submissionUrl}
            onChange={(e) => setSubmissionUrl(e.target.value)}
            placeholder={sampleSubmissionUrl}
            className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] py-2.5 pr-4 pl-10 text-sm outline-none transition focus:border-[#7357E8] focus:bg-white focus:ring-3 focus:ring-[#EEE9FF]"
          />
        </div>
        <p className="mt-1.5 text-[11px] text-[#777B98]">
          Submission Deadline: 11:59 PM IST. Accepted format: https://leetcode.com/problems/&lt;slug&gt;/submissions/&lt;id&gt;/
        </p>
      </div>

      <button
        type="submit"
        className="flex w-full items-center justify-center gap-2 rounded-xl btn-primary-gradient px-5 py-3 text-sm font-bold text-white shadow-md shadow-[#7357E8]/25 transition hover:opacity-95"
      >
        <Send className="h-4 w-4" />
        <span>
          {problem.status === SUBMISSION_STATUS.REJECTED
            ? 'Resubmit Solution'
            : 'Submit Solution for Verification'}
        </span>
      </button>
    </form>
  );
}
