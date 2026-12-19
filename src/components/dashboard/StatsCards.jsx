import { motion } from 'framer-motion';
import { CheckCircle2, Flame, Medal, Sparkles } from 'lucide-react';
import { useChallenges } from '../../context/ChallengeContext';
import { AnimatedCounter } from '../common/AnimatedCounter';

export function StatsCards() {
  const { stats, currentRank, totalDays } = useChallenges();
  const seasonTotal = Math.max(1, Number(totalDays) || 1);
  const solvedCount = Number(stats.solvedCount) || 0;
  const remainingChallenges = Math.max(0, seasonTotal - solvedCount);

  const adjPart =
    stats.manualAdjustmentPoints > 0
      ? ` + ${stats.manualAdjustmentPoints} adj`
      : stats.manualAdjustmentPoints < 0
      ? ` - ${Math.abs(stats.manualAdjustmentPoints)} adj`
      : '';
  const compPart = stats.completionBonus > 0 ? ` + ${stats.completionBonus} bonus` : '';

  const cards = [
    {
      label: 'Total Points',
      value: stats.totalPoints,
      suffix: '',
      hint: `${stats.problemPoints} pts + ${stats.timeBonusPoints} time + ${stats.loginPoints} login + ${stats.streakBonus} streak${adjPart}${compPart}`,
      icon: Sparkles,
      bg: 'bg-[#EEE9FF]/75',
      iconBg: 'bg-white text-[#7357E8]',
      border: 'border-[#DCD3FF]',
    },
    {
      label: 'Problems Solved',
      value: solvedCount,
      suffix: `/${seasonTotal}`,
      hint: `${remainingChallenges} ${remainingChallenges === 1 ? 'challenge' : 'challenges'} left in season`,
      icon: CheckCircle2,
      bg: 'bg-[#E5F8F0]/80',
      iconBg: 'bg-white text-[#1E8E68]',
      border: 'border-[#B9EBD7]',
    },
    {
      label: 'Current Solving Streak',
      value: stats.currentStreak,
      suffix: stats.currentStreak === 1 ? ' day' : ' days',
      hint: `Best streak: ${stats.longestStreak} days`,
      icon: Flame,
      bg: 'bg-[#FFF5D9]/85',
      iconBg: 'bg-white text-[#D97706]',
      border: 'border-[#FDE29B]',
      isFlame: true,
    },
    {
      label: 'Current Rank',
      value: currentRank,
      prefix: '#',
      hint: 'Calculated via automated tie-breakers',
      icon: Medal,
      bg: 'bg-[#E8F4FE]/85',
      iconBg: 'bg-white text-[#2F84D6]',
      border: 'border-[#C5E3FC]',
    },
  ];

  return (
    <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
      {cards.map((card, idx) => {
        const Icon = card.icon;
        return (
          <motion.div
            key={card.label}
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.25, delay: idx * 0.05 }}
            whileHover={{ y: -3 }}
            className={`rounded-2xl border ${card.border} ${card.bg} p-5 shadow-xs transition`}
          >
            <div className="flex items-start justify-between gap-3">
              <div>
                <p className="text-xs font-bold uppercase tracking-wide text-[#777B98]">
                  {card.label}
                </p>
                <p className="mt-2 text-3xl font-extrabold tracking-tight text-[#252640] tabular-nums">
                  <AnimatedCounter
                    value={card.value}
                    prefix={card.prefix || ''}
                    suffix={card.suffix || ''}
                  />
                </p>
              </div>
              <div
                className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl shadow-xs ${card.iconBg}`}
              >
                <Icon className={`h-5 w-5 ${card.isFlame ? 'animate-flame' : ''}`} />
              </div>
            </div>
            <p className="mt-3 text-[11px] font-semibold text-[#525573]">{card.hint}</p>
          </motion.div>
        );
      })}
    </section>
  );
}
