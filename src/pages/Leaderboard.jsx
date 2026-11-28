import { Scale, Trophy } from 'lucide-react';
import { useMemo, useState } from 'react';
import { LeaderboardPodium } from '../components/leaderboard/LeaderboardPodium';
import { LeaderboardTable } from '../components/leaderboard/LeaderboardTable';
import { useChallenges } from '../context/ChallengeContext';

const PAGE_SIZE = 20;

export default function Leaderboard() {
  const { leaderboard, currentRank, stats } = useChallenges();
  const [search, setSearch] = useState('');
  const [sortBy, setSortBy] = useState('rank');
  const [sortDir, setSortDir] = useState('asc');
  const [page, setPage] = useState(1);

  const topThree = leaderboard.slice(0, 3);
  const currentStudent = leaderboard.find((s) => s.isCurrentUser);

  const toggleSort = (field) => {
    if (sortBy === field) {
      setSortDir((prev) => (prev === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortBy(field);
      setSortDir(field === 'rank' ? 'asc' : 'desc');
    }
    setPage(1);
  };

  const filteredAndSorted = useMemo(() => {
    const q = search.trim().toLowerCase();
    const list = leaderboard.filter((s) => {
      if (!q) return true;
      return (
        s.name.toLowerCase().includes(q) ||
        s.regNo.toLowerCase().includes(q) ||
        s.department.toLowerCase().includes(q)
      );
    });

    list.sort((a, b) => {
      const mul = sortDir === 'asc' ? 1 : -1;
      if (sortBy === 'rank') return (a.rank - b.rank) * mul;
      if (sortBy === 'points') return (a.points - b.points) * mul;
      if (sortBy === 'solvedCount') return (a.solvedCount - b.solvedCount) * mul;
      if (sortBy === 'timeBonusPoints') {
        return ((a.timeBonusPoints ?? 0) - (b.timeBonusPoints ?? 0)) * mul;
      }
      if (sortBy === 'currentStreak') return (a.currentStreak - b.currentStreak) * mul;
      return 0;
    });

    return list;
  }, [leaderboard, search, sortBy, sortDir]);

  const totalPages = Math.max(1, Math.ceil(filteredAndSorted.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const pagedRows = filteredAndSorted.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE);

  return (
    <div className="space-y-6">
      <LeaderboardPodium topThree={topThree} />

      {/* Current Student Standing Highlight */}
      {currentStudent && (
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-[#D6CBFF] bg-[#EEE9FF]/75 px-5 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#7357E8] text-white shadow-sm">
              <Trophy className="h-5 w-5" />
            </div>
            <div>
              <p className="text-xs font-bold uppercase tracking-wide text-[#5741C8]">
                Your Live Standing
              </p>
              <p className="text-sm font-extrabold text-[#252640]">
                {currentRank ? `Rank #${currentRank} of ${leaderboard.length}` : 'Unranked'} •{' '}
                {currentStudent.name} ({currentStudent.regNo})
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3 text-xs font-extrabold">
            <span className="rounded-xl bg-white px-3 py-1.5 text-[#5741C8]">
              {stats.totalPoints} pts
            </span>
            <span className="rounded-xl bg-white px-3 py-1.5 text-[#1E8E68]">
              {stats.solvedCount} solved
            </span>
            <span className="rounded-xl bg-white px-3 py-1.5 text-[#2F84D6]">
              +{stats.timeBonusPoints} time
            </span>
            <span className="rounded-xl bg-white px-3 py-1.5 text-[#D97706]">
              {stats.currentStreak}d streak
            </span>
          </div>
        </div>
      )}

      {/* Deterministic Tie-Break Explanation */}
      <div className="flex items-start gap-3 rounded-2xl border border-[#E9E9F2] bg-white px-5 py-3.5 text-xs text-[#525573]">
        <Scale className="mt-0.5 h-4 w-4 shrink-0 text-[#7357E8]" />
        <p>
          <strong className="text-[#252640]">How Rankings Work:</strong> Points combine problem
          difficulty + daily login (+2) + solving-time bonus + streak milestones. Ties are broken
          deterministically by:{' '}
          <strong>
            (1) Total Points → (2) Accepted Problems → (3) Cumulative Time Bonus → (4) Longest
            Streak → (5) Earlier Accepted Submission Time
          </strong>
          .
        </p>
      </div>

      <LeaderboardTable
        rows={pagedRows}
        totalFilteredCount={filteredAndSorted.length}
        search={search}
        onSearchChange={(val) => {
          setSearch(val);
          setPage(1);
        }}
        onToggleSort={toggleSort}
        page={safePage}
        totalPages={totalPages}
        onPageChange={setPage}
      />
    </div>
  );
}
