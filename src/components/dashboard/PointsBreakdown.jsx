import { AnimatePresence, motion } from 'framer-motion';
import { ArrowRight, ChevronDown, Sparkles } from 'lucide-react';
import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useChallenges } from '../../context/ChallengeContext';

export function PointsBreakdown() {
  const { stats } = useChallenges();
  const [expanded, setExpanded] = useState(false);

  const ledger = [...(stats.dailyLedger || [])].reverse();

  return (
    <section className="card-surface overflow-hidden rounded-3xl p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="flex items-center gap-2 text-base font-extrabold text-[#252640]">
            <Sparkles className="h-4.5 w-4.5 text-[#7357E8]" />
            Points Breakdown
          </h3>
          <p className="mt-0.5 text-xs text-[#777B98]">
            Automated calculation across difficulty, daily login, coding active-time bonus &amp; streaks
          </p>
        </div>

        <Link
          to="/rules"
          className="inline-flex items-center gap-1 text-xs font-bold text-[#7357E8] hover:underline"
        >
          Scoring Rules <ArrowRight className="h-3.5 w-3.5" />
        </Link>
      </div>

      {/* Summary Tiles */}
      <div className="mt-4 grid grid-cols-2 gap-2.5 sm:grid-cols-5">
        <div className="rounded-2xl bg-[#EEE9FF]/70 p-3">
          <p className="text-[10px] font-bold uppercase text-[#5741C8]">Problem Pts</p>
          <p className="mt-1 text-lg font-extrabold text-[#252640] tabular-nums">
            +{stats.problemPoints}
          </p>
        </div>
        <div className="rounded-2xl bg-[#E5F8F0]/80 p-3">
          <p className="text-[10px] font-bold uppercase text-[#1E8E68]">Login Pts</p>
          <p className="mt-1 text-lg font-extrabold text-[#252640] tabular-nums">
            +{stats.loginPoints}
          </p>
        </div>
        <div className="rounded-2xl bg-[#E8F4FE]/80 p-3">
          <p className="text-[10px] font-bold uppercase text-[#2F84D6]">Time Bonus</p>
          <p className="mt-1 text-lg font-extrabold text-[#252640] tabular-nums">
            +{stats.timeBonusPoints}
          </p>
        </div>
        <div className="rounded-2xl bg-[#FFF5D9]/85 p-3">
          <p className="text-[10px] font-bold uppercase text-[#A26E00]">Streak Bonus</p>
          <p className="mt-1 text-lg font-extrabold text-[#252640] tabular-nums">
            +{stats.streakBonus}
          </p>
        </div>
        <div className="col-span-2 rounded-2xl bg-[#7357E8] p-3 text-white sm:col-span-1">
          <p className="text-[10px] font-bold uppercase text-white/85">Total Points</p>
          <p className="mt-1 text-lg font-extrabold tabular-nums">{stats.totalPoints}</p>
        </div>
      </div>

      {stats.manualAdjustmentPoints !== 0 && (
        <div className="mt-2.5 flex items-center justify-between rounded-xl border border-[#D6CBFF] bg-[#EEE9FF]/40 px-4 py-2 text-xs">
          <span className="font-bold text-[#5741C8]">Organizer Point Adjustment</span>
          <span className="font-extrabold text-[#5741C8]">
            {stats.manualAdjustmentPoints > 0
              ? `+${stats.manualAdjustmentPoints}`
              : stats.manualAdjustmentPoints}{' '}
            pts
          </span>
        </div>
      )}

      {/* Expandable Daily Ledger */}
      <button
        type="button"
        onClick={() => setExpanded((p) => !p)}
        aria-expanded={expanded}
        className="mt-4 flex w-full items-center justify-between rounded-2xl border border-[#E9E9F2] bg-[#F6F7FC] px-4 py-2.5 text-xs font-bold text-[#252640] transition hover:bg-[#EEE9FF]/50"
      >
        <span>{expanded ? 'Hide Daily Points Ledger' : 'Inspect Day-by-Day Points Ledger'}</span>
        <ChevronDown
          className={`h-4 w-4 text-[#7357E8] transition-transform ${expanded ? 'rotate-180' : ''}`}
        />
      </button>

      <AnimatePresence initial={false}>
        {expanded && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.2 }}
            className="overflow-hidden"
          >
            <div className="mt-3 max-h-64 space-y-2 overflow-y-auto pr-1">
              {ledger.length === 0 ? (
                <div className="rounded-2xl border border-[#E9E9F2] bg-white px-4 py-4 text-center text-xs font-medium text-[#777B98]">
                  No point transactions recorded yet. Points appear here once the season begins and activity is verified.
                </div>
              ) : (
                ledger.map((row) => (
                  <div
                    key={row.day}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-[#E9E9F2] bg-white px-4 py-2.5 text-xs"
                  >
                    <div>
                      <p className="font-bold text-[#252640]">
                        Day {row.day}: {row.problemTitle}
                        {row.status === 'missed' && (
                          <span className="ml-2 rounded-full bg-[#FFEBE9] px-2 py-0.5 text-[10px] font-extrabold text-[#C8433E]">
                            Missed
                          </span>
                        )}
                        {row.status === 'pending' && (
                          <span className="ml-2 rounded-full bg-[#FFF5D9] px-2 py-0.5 text-[10px] font-extrabold text-[#A26E00]">
                            Pending
                          </span>
                        )}
                      </p>
                      <p className="mt-0.5 text-[11px] text-[#777B98]">
                        Problem: +{row.problemPoints} • Login: +{row.loginPoints} • Time bonus: +
                        {row.timeBonus}
                      </p>
                    </div>
                    <span className="font-extrabold text-[#5741C8] tabular-nums">
                      +{row.dayTotal} pts
                    </span>
                  </div>
                ))
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </section>
  );
}
