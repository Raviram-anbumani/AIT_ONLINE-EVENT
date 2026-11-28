import { motion } from 'framer-motion';
import { Code2, Sparkles, Trophy } from 'lucide-react';
import { BrandLogo } from './BrandLogo';

export function LoadingScreen() {
  return (
    <div className="fixed inset-0 z-50 flex flex-col items-center justify-center overflow-hidden bg-[#F6F7FC] px-6">
      {/* Soft pastel geometric background accents */}
      <div className="pointer-events-none absolute -top-24 -left-24 h-80 w-80 rounded-full bg-[#EEE9FF] opacity-80 blur-3xl" />
      <div className="pointer-events-none absolute -bottom-24 -right-24 h-80 w-80 rounded-full bg-[#E5F8F0] opacity-80 blur-3xl" />
      <div className="pointer-events-none absolute top-1/4 right-1/4 h-28 w-28 rotate-12 rounded-3xl bg-[#FFF5D9] opacity-70" />
      <div className="pointer-events-none absolute bottom-1/4 left-1/4 h-20 w-20 -rotate-12 rounded-2xl bg-[#EEE9FF] opacity-70" />

      <motion.div
        initial={{ opacity: 0, y: 12, scale: 0.96 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        transition={{ duration: 0.35 }}
        className="relative z-10 flex w-full max-w-sm flex-col items-center rounded-3xl border border-[#E9E9F2] bg-white p-8 text-center shadow-xl shadow-[#7357E8]/10"
      >
        <div className="mb-5 flex items-center gap-3">
          <motion.div
            animate={{ y: [0, -4, 0] }}
            transition={{ duration: 1.8, repeat: Infinity, ease: 'easeInOut' }}
            className="flex h-11 w-11 items-center justify-center rounded-2xl bg-[#EEE9FF] text-[#7357E8]"
          >
            <Code2 className="h-5 w-5" />
          </motion.div>
          <BrandLogo size="lg" />
          <motion.div
            animate={{ y: [0, 4, 0] }}
            transition={{ duration: 1.8, repeat: Infinity, ease: 'easeInOut' }}
            className="flex h-11 w-11 items-center justify-center rounded-2xl bg-[#FFF5D9] text-[#D99B00]"
          >
            <Trophy className="h-5 w-5" />
          </motion.div>
        </div>

        <p className="inline-flex items-center gap-1.5 rounded-full bg-[#EEE9FF] px-3 py-1 text-xs font-semibold text-[#5741C8]">
          <Sparkles className="h-3.5 w-3.5" />
          December 2026 Season
        </p>

        <p className="mt-4 text-sm font-semibold text-[#252640]">
          Getting your challenges ready...
        </p>
        <p className="mt-1 text-xs text-[#777B98]">
          30 Days. 30 Problems. Endless Progress.
        </p>

        <div className="mt-5 h-2 w-full overflow-hidden rounded-full bg-[#F0F1FA]">
          <motion.div
            initial={{ width: '12%' }}
            animate={{ width: '100%' }}
            transition={{ duration: 0.95, ease: 'easeInOut' }}
            className="h-full rounded-full progress-gradient"
          />
        </div>
      </motion.div>
    </div>
  );
}

export function PageSkeleton() {
  return (
    <div className="space-y-6 animate-pulse">
      <div className="h-44 rounded-3xl bg-[#EEE9FF]/70" />
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[1, 2, 3, 4].map((i) => (
          <div key={i} className="h-28 rounded-2xl border border-[#E9E9F2] bg-white" />
        ))}
      </div>
      <div className="h-64 rounded-3xl border border-[#E9E9F2] bg-white" />
    </div>
  );
}
