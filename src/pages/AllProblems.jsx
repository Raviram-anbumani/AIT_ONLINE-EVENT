import { motion } from 'framer-motion';
import { ArrowUpDown, CheckCircle2, ExternalLink, Lock, Search, Sparkles } from 'lucide-react';
import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { ProblemDetailModal } from '../components/challenges/ProblemDetailModal';
import { DifficultyBadge, StatusBadge } from '../components/common/StatusBadge';
import { useChallenges } from '../context/ChallengeContext';
import { SUBMISSION_STATUS } from '../utils/calendarStatus';
import { formatDecDisplayDate } from '../utils/dates';

export default function AllProblems() {
  const { problems } = useChallenges();
  const [search, setSearch] = useState('');
  const [difficultyFilter, setDifficultyFilter] = useState('All');
  const [statusFilter, setStatusFilter] = useState('All');
  const [sortAsc, setSortAsc] = useState(false); // Show most recent unlocked first by default
  const [selectedProblem, setSelectedProblem] = useState(null);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return problems
      .filter((p) => {
        if (difficultyFilter !== 'All' && p.difficulty !== difficultyFilter) return false;
        if (statusFilter === 'solved' && p.status !== SUBMISSION_STATUS.ACCEPTED) return false;
        if (
          statusFilter === 'missed' &&
          p.status !== SUBMISSION_STATUS.MISSED &&
          p.status !== SUBMISSION_STATUS.CLOSED
        ) {
          return false;
        }
        if (statusFilter === 'pending' && p.status !== SUBMISSION_STATUS.PENDING) return false;

        if (q) {
          const match =
            p.title.toLowerCase().includes(q) ||
            p.topic.toLowerCase().includes(q) ||
            String(p.leetcodeNumber).includes(q) ||
            `day ${p.day}`.includes(q);
          if (!match) return false;
        }
        return true;
      })
      .sort((a, b) => (sortAsc ? a.day - b.day : b.day - a.day));
  }, [problems, search, difficultyFilter, statusFilter, sortAsc]);

  return (
    <div className="space-y-6">
      {/* Confidentiality Banner */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#D6CBFF] bg-[#EEE9FF]/65 px-5 py-3.5 text-xs">
        <div className="flex items-center gap-2.5 text-[#5741C8]">
          <Lock className="h-4 w-4 shrink-0" />
          <span className="font-bold">
            {problems.length === 0
              ? 'Season opens Dec 1 at 12:00 AM IST. No problems are unlocked yet.'
              : `Showing ${problems.length} unlocked challenges (Days 1–${problems.length}). Future problems stay hidden until 12:00 AM IST!`}
          </span>
        </div>
        <span className="font-semibold text-[#777B98]">
          Missed problems remain open for LeetCode practice
        </span>
      </div>

      {/* Filter Toolbar */}
      <section className="card-surface rounded-3xl p-5">
        <div className="grid grid-cols-1 gap-3 md:grid-cols-12">
          <div className="relative md:col-span-5">
            <Search className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-[#777B98]" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search unlocked problem title, topic, or #..."
              className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] py-2.5 pr-4 pl-10 text-sm outline-none transition focus:border-[#7357E8] focus:bg-white focus:ring-3 focus:ring-[#EEE9FF]"
            />
          </div>

          <div className="md:col-span-3">
            <select
              aria-label="Filter by status"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3.5 py-2.5 text-sm font-semibold text-[#252640] outline-none focus:border-[#7357E8]"
            >
              <option value="All">All Visible Problems</option>
              <option value="solved">Solved</option>
              <option value="missed">Missed / Closed</option>
              <option value="pending">Pending Verification</option>
            </select>
          </div>

          <div className="md:col-span-2">
            <select
              aria-label="Filter by difficulty"
              value={difficultyFilter}
              onChange={(e) => setDifficultyFilter(e.target.value)}
              className="w-full rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3.5 py-2.5 text-sm font-semibold text-[#252640] outline-none focus:border-[#7357E8]"
            >
              <option value="All">All Difficulties</option>
              <option value="Easy">Easy</option>
              <option value="Medium">Medium</option>
              <option value="Hard">Hard</option>
            </select>
          </div>

          <div className="md:col-span-2">
            <button
              type="button"
              onClick={() => setSortAsc((prev) => !prev)}
              className="flex w-full items-center justify-center gap-1.5 rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2.5 text-xs font-bold text-[#252640] transition hover:bg-[#EEE9FF]/60"
            >
              <ArrowUpDown className="h-4 w-4 text-[#7357E8]" />
              <span>{sortAsc ? 'Oldest First' : 'Latest First'}</span>
            </button>
          </div>
        </div>
      </section>

      {/* Problem Cards Grid */}
      {filtered.length === 0 ? (
        <div className="card-surface rounded-3xl p-12 text-center">
          <p className="text-base font-bold text-[#252640]">No matching visible challenges</p>
          <p className="mt-1 text-xs text-[#777B98]">
            Try resetting your search or selecting &ldquo;All Visible Problems&rdquo;.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {filtered.map((problem) => {
            const isAccepted = problem.status === SUBMISSION_STATUS.ACCEPTED;
            const isMissedOrClosed =
              problem.status === SUBMISSION_STATUS.MISSED ||
              problem.status === SUBMISSION_STATUS.CLOSED;

            return (
              <motion.div
                key={problem.id}
                whileHover={{ y: -3 }}
                onClick={() => setSelectedProblem(problem)}
                className={`card-surface cursor-pointer rounded-3xl p-5 transition ${
                  problem.isToday
                    ? 'border-[#7357E8] ring-2 ring-[#EEE9FF]'
                    : isAccepted
                    ? 'border-[#B9EBD7]'
                    : ''
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-1.5 rounded-lg bg-[#F0F1FA] px-2.5 py-1 text-xs font-extrabold text-[#5741C8]">
                    Day {problem.day} •{' '}
                    {problem.challengeDate
                      ? problem.challengeDate
                      : formatDecDisplayDate(problem.day, { short: true })}
                  </span>
                  {isAccepted ? (
                    <span className="inline-flex items-center gap-1 rounded-full bg-[#E5F8F0] px-2.5 py-0.5 text-[11px] font-extrabold text-[#1E8E68]">
                      <CheckCircle2 className="h-3.5 w-3.5" /> Verified (+{Number(problem.earnedPoints ?? 0)})
                    </span>
                  ) : (
                    <StatusBadge status={problem.status} size="sm" />
                  )}
                </div>

                <h3 className="mt-3.5 text-base font-extrabold text-[#252640]">
                  {problem.leetcodeNumber ? `#${problem.leetcodeNumber}. ` : ''}
                  {problem.title}
                </h3>
                <p className="mt-1 text-xs font-semibold text-[#777B98]">{problem.topic}</p>

                <p className="mt-2.5 line-clamp-2 text-xs leading-relaxed text-[#525573]">
                  {problem.summary}
                </p>

                <div className="mt-4 flex items-center justify-between border-t border-[#E9E9F2] pt-3.5">
                  <div className="flex items-center gap-2">
                    <DifficultyBadge difficulty={problem.difficulty} size="sm" />
                    <span className="inline-flex items-center gap-1 text-xs font-extrabold text-[#A26E00]">
                      <Sparkles className="h-3 w-3" />
                      {isAccepted ? `${problem.earnedPoints} earned` : `${problem.points} base`}
                    </span>
                  </div>

                  {isMissedOrClosed ? (
                    <a
                      href={problem.leetcodeUrl}
                      target="_blank"
                      rel="noreferrer"
                      onClick={(e) => e.stopPropagation()}
                      className="inline-flex items-center gap-1 text-xs font-bold text-[#7357E8] hover:underline"
                    >
                      Practice on LeetCode <ExternalLink className="h-3 w-3" />
                    </a>
                  ) : problem.isToday ? (
                    <Link
                      to="/today"
                      onClick={(e) => e.stopPropagation()}
                      className="inline-flex items-center gap-1 text-xs font-bold text-[#5741C8] hover:underline"
                    >
                      Open Challenge →
                    </Link>
                  ) : (
                    <a
                      href={problem.leetcodeUrl}
                      target="_blank"
                      rel="noreferrer"
                      onClick={(e) => e.stopPropagation()}
                      className="inline-flex items-center gap-1 text-xs font-bold text-[#7357E8] hover:underline"
                    >
                      LeetCode <ExternalLink className="h-3 w-3" />
                    </a>
                  )}
                </div>
              </motion.div>
            );
          })}
        </div>
      )}

      <ProblemDetailModal problem={selectedProblem} onClose={() => setSelectedProblem(null)} />
    </div>
  );
}
