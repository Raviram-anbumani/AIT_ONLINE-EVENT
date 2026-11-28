import { AnimatePresence, motion } from 'framer-motion';
import { Award, Crown, Flame, Rocket, ShieldCheck, Sparkles, Trophy, X, Zap } from 'lucide-react';
import { useChallenges } from '../../context/ChallengeContext';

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

export function BadgeUnlockModal() {
  const { activeUnlockedBadge, dismissBadgeModal } = useChallenges();
  const Icon = activeUnlockedBadge ? BADGE_ICONS[activeUnlockedBadge.iconName] || Award : Award;

  return (
    <AnimatePresence>
      {activeUnlockedBadge && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          className="fixed inset-0 z-50 flex items-center justify-center bg-[#252640]/40 p-4 backdrop-blur-xs"
          onClick={dismissBadgeModal}
        >
          <motion.div
            initial={{ opacity: 0, scale: 0.86, y: 18 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.9, y: 12 }}
            transition={{ type: 'spring', stiffness: 280, damping: 22 }}
            onClick={(e) => e.stopPropagation()}
            className="relative w-full max-w-md overflow-hidden rounded-3xl border border-[#E9E9F2] bg-white p-7 text-center shadow-2xl"
          >
            <div className="pointer-events-none absolute -top-12 -right-12 h-36 w-36 rounded-full bg-[#EEE9FF] opacity-80" />
            <div className="pointer-events-none absolute -bottom-12 -left-12 h-36 w-36 rounded-full bg-[#FFF5D9] opacity-80" />

            <button
              type="button"
              onClick={dismissBadgeModal}
              aria-label="Close modal"
              className="absolute top-4 right-4 rounded-xl p-1.5 text-[#777B98] transition hover:bg-[#F0F1FA] hover:text-[#252640]"
            >
              <X className="h-5 w-5" />
            </button>

            <motion.div
              initial={{ rotate: -10, scale: 0.7 }}
              animate={{ rotate: 0, scale: 1 }}
              transition={{ type: 'spring', delay: 0.1 }}
              className="relative mx-auto mb-4 flex h-20 w-20 items-center justify-center rounded-3xl bg-gradient-to-br from-[#7357E8] to-[#5741C8] text-white shadow-lg shadow-[#7357E8]/30"
            >
              <Icon className="h-10 w-10" />
            </motion.div>

            <span className="inline-flex items-center gap-1 rounded-full bg-[#FFF5D9] px-3 py-1 text-xs font-bold text-[#A26E00]">
              <Sparkles className="h-3.5 w-3.5" />
              New Achievement Unlocked!
            </span>

            <h3 className="mt-3 text-2xl font-extrabold text-[#252640]">
              {activeUnlockedBadge.name}
            </h3>
            <p className="mt-2 text-sm text-[#777B98]">{activeUnlockedBadge.description}</p>

            <div className="mt-5 rounded-2xl bg-[#F6F7FC] px-4 py-2.5 text-xs font-semibold text-[#5741C8]">
              {activeUnlockedBadge.requirement} • {activeUnlockedBadge.pointsHint}
            </div>

            <button
              type="button"
              onClick={dismissBadgeModal}
              className="mt-6 w-full rounded-xl btn-primary-gradient px-5 py-3 text-sm font-bold text-white shadow-md shadow-[#7357E8]/25 transition hover:opacity-95"
            >
              Awesome, Keep Coding!
            </button>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
