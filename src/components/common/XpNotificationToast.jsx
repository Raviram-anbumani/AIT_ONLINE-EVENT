import { AnimatePresence, motion } from 'framer-motion';
import { Sparkles } from 'lucide-react';
import { useEffect } from 'react';
import { useChallenges } from '../../context/ChallengeContext';

export function XpNotificationToast() {
  const { xpEvent, clearXpEvent } = useChallenges();

  useEffect(() => {
    if (!xpEvent) return undefined;
    const timer = window.setTimeout(() => {
      clearXpEvent();
    }, 3400);
    return () => window.clearTimeout(timer);
  }, [xpEvent, clearXpEvent]);

  return (
    <div className="pointer-events-none fixed top-20 right-6 z-50">
      <AnimatePresence>
        {xpEvent && (
          <motion.div
            key={xpEvent.key}
            initial={{ opacity: 0, y: 18, scale: 0.9 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -24, scale: 0.94 }}
            transition={{ type: 'spring', stiffness: 320, damping: 22 }}
            className="flex items-center gap-3 rounded-2xl border border-[#B9EBD7] bg-white px-4 py-3 shadow-xl shadow-[#45CDA0]/20"
          >
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#E5F8F0] text-[#1E8E68]">
              <Sparkles className="h-5 w-5" />
            </div>
            <div>
              <p className="text-sm font-extrabold text-[#1E8E68]">
                +{xpEvent.amount} XP Earned!
              </p>
              <p className="text-xs font-medium text-[#777B98]">{xpEvent.label}</p>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
