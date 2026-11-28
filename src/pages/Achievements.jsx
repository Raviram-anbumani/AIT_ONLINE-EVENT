import { motion } from 'framer-motion';
import {
  Award,
  CheckCircle2,
  Crown,
  Flame,
  Lock,
  Rocket,
  ShieldCheck,
  Sparkles,
  Trophy,
  Zap,
} from 'lucide-react';
import { useChallenges } from '../context/ChallengeContext';

const BADGE_ICONS = {
  Zap,
  Rocket,
  Flame,
  Award,
  Crown,
  Trophy,
  ShieldCheck,
  Sparkles,
};

const ACCENT_STYLES = {
  mint: {
    card: 'border-[#B9EBD7] bg-gradient-to-br from-white via-[#F4FCF9] to-[#E5F8F0] shadow-md shadow-[#45CDA0]/15',
    iconBox: 'bg-[#45CDA0] text-white',
    pill: 'bg-[#E5F8F0] text-[#1E8E68]',
  },
  sky: {
    card: 'border-[#C5E3FC] bg-gradient-to-br from-white via-[#F5FAFF] to-[#E8F4FE] shadow-md shadow-[#54A9F5]/15',
    iconBox: 'bg-[#54A9F5] text-white',
    pill: 'bg-[#E8F4FE] text-[#2F84D6]',
  },
  yellow: {
    card: 'border-[#FDE29B] bg-gradient-to-br from-white via-[#FFFDF7] to-[#FFF5D9] shadow-md shadow-[#FFD166]/20',
    iconBox: 'bg-[#FFD166] text-[#573B00]',
    pill: 'bg-[#FFF5D9] text-[#A26E00]',
  },
  purple: {
    card: 'border-[#D6CBFF] bg-gradient-to-br from-white via-[#FAF8FF] to-[#EEE9FF] shadow-md shadow-[#7357E8]/15',
    iconBox: 'bg-gradient-to-br from-[#7357E8] to-[#5741C8] text-white',
    pill: 'bg-[#EEE9FF] text-[#5741C8]',
  },
  coral: {
    card: 'border-[#FFC7C4] bg-gradient-to-br from-white via-[#FFF9F9] to-[#FFEBE9] shadow-md shadow-[#FF8B86]/15',
    iconBox: 'bg-[#FF8B86] text-white',
    pill: 'bg-[#FFEBE9] text-[#C8433E]',
  },
};

export default function Achievements() {
  const { achievements } = useChallenges();
  const unlockedCount = achievements.filter((b) => b.unlocked).length;

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <section className="hero-gradient rounded-3xl border border-[#D6CBFF] p-6 sm:p-8">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-white/85 px-3 py-1 text-xs font-bold text-[#5741C8]">
              <Trophy className="h-3.5 w-3.5 text-[#FFD166]" />
              Badge Showcase
            </span>
            <h2 className="mt-3 text-2xl font-extrabold text-[#252640]">
              Your Achievements &amp; Milestones
            </h2>
            <p className="mt-1 text-sm text-[#525573]">
              Earn badges automatically when your verified submissions and streaks hit milestones.
            </p>
          </div>

          <div className="rounded-2xl border border-white/80 bg-white/85 px-5 py-3 text-center shadow-sm">
            <p className="text-2xl font-extrabold text-[#7357E8]">
              {unlockedCount} / {achievements.length}
            </p>
            <p className="text-xs font-semibold text-[#777B98]">Badges Unlocked</p>
          </div>
        </div>
      </section>

      {/* Badge Grid */}
      <section className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
        {achievements.map((badge, idx) => {
          const Icon = BADGE_ICONS[badge.iconName] || Award;
          const style = ACCENT_STYLES[badge.accent] || ACCENT_STYLES.purple;

          return (
            <motion.div
              key={badge.id}
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.22, delay: idx * 0.04 }}
              whileHover={{ y: -3 }}
              className={`flex flex-col justify-between rounded-3xl border p-6 transition ${
                badge.unlocked
                  ? style.card
                  : 'border-[#E9E9F2] bg-white/75 opacity-80'
              }`}
            >
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div
                    className={`flex h-14 w-14 items-center justify-center rounded-2xl shadow-sm ${
                      badge.unlocked ? style.iconBox : 'bg-[#F0F1FA] text-[#777B98]'
                    }`}
                  >
                    <Icon className="h-7 w-7" />
                  </div>

                  {badge.unlocked ? (
                    <span className="inline-flex items-center gap-1 rounded-full bg-[#E5F8F0] px-2.5 py-1 text-[11px] font-extrabold text-[#1E8E68]">
                      <CheckCircle2 className="h-3.5 w-3.5" /> Unlocked
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 rounded-full bg-[#F0F1FA] px-2.5 py-1 text-[11px] font-bold text-[#777B98]">
                      <Lock className="h-3 w-3" /> Locked
                    </span>
                  )}
                </div>

                <h3 className="mt-4 text-lg font-extrabold text-[#252640]">{badge.name}</h3>
                <p className="mt-1.5 text-xs leading-relaxed text-[#525573]">
                  {badge.description}
                </p>
              </div>

              <div className="mt-5 space-y-2.5 border-t border-[#E9E9F2]/80 pt-4">
                <div className="flex items-center justify-between text-[11px] font-bold">
                  <span className="text-[#777B98]">{badge.requirement}</span>
                  <span className={badge.unlocked ? 'text-[#1E8E68]' : 'text-[#5741C8]'}>
                    {badge.currentValue}/{badge.target}
                  </span>
                </div>
                <div className="h-2 w-full overflow-hidden rounded-full bg-[#F0F1FA]">
                  <div
                    style={{ width: `${badge.progressPct}%` }}
                    className={`h-full rounded-full transition-all duration-500 ${
                      badge.unlocked ? 'bg-[#45CDA0]' : 'bg-[#7357E8]/60'
                    }`}
                  />
                </div>
                <span
                  className={`inline-block rounded-lg px-2.5 py-1 text-[10px] font-extrabold ${
                    badge.unlocked ? style.pill : 'bg-[#F0F1FA] text-[#777B98]'
                  }`}
                >
                  {badge.pointsHint}
                </span>
              </div>
            </motion.div>
          );
        })}
      </section>
    </div>
  );
}
