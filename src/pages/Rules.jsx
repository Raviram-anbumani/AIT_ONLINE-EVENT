import { AnimatePresence, motion } from 'framer-motion';
import {
  Award,
  BookOpen,
  CalendarDays,
  ChevronDown,
  Clock,
  Flame,
  Scale,
  Send,
  ShieldCheck,
  Sparkles,
  Trophy,
} from 'lucide-react';
import { useState } from 'react';
import { useChallenges } from '../context/ChallengeContext';
import { SEASON_CONFIG } from '../utils/dates';

export default function Rules() {
  const { scoringConfig, competitionInfo, totalDays } = useChallenges();
  const [openId, setOpenId] = useState('scoring');

  const eventName = competitionInfo?.competition_name || 'Decade Dash';
  const startDateLabel = competitionInfo?.start_date || SEASON_CONFIG.eventStartDate;
  const endDateLabel = competitionInfo?.end_date || SEASON_CONFIG.challengeEndDate;
  const conclusionLabel = competitionInfo?.conclusion_date || SEASON_CONFIG.eventEndDate;
  const winnerWindow =
    competitionInfo?.winner_announcement_period || SEASON_CONFIG.winnerAnnouncementWindow;

  const sections = [
    {
      id: 'overview',
      title: '1. Event Overview & Confidentiality',
      icon: BookOpen,
      body: `${eventName} runs from ${startDateLabel} to ${endDateLabel} (${totalDays} competition days). The coding club publishes one curated LeetCode challenge per competition day. Future challenge problems stay strictly confidential until 12:00 AM IST on their scheduled day.`,
    },
    {
      id: 'daily-rules',
      title: '2. Daily Submission Window (12:00 AM – 11:59:59 PM IST)',
      icon: Clock,
      body: `Only today’s challenge can be submitted on ${eventName}, covering the full 24-hour competition day from 12:00 AM to 11:59:59 PM Indian Standard Time (Asia/Kolkata). Once the competition day ends at 12:00 AM IST the following day, the previous day closes and missed problems remain accessible via "Practice on LeetCode" for independent learning without awarding points or streaks.`,
    },
    {
      id: 'submission',
      title: '3. Submission Procedure',
      icon: Send,
      body: 'Solve today’s problem on LeetCode and submit your accepted submission URL before 11:59:59 PM IST. Your original submission timestamp is permanently recorded so even if club reviewers verify it after the competition day ends, your eligibility and solving-time bonus use your original submission time.',
    },
    {
      id: 'verification',
      title: '4. Automated Verification & Scoring Pipeline',
      icon: ShieldCheck,
      body: 'Pending submissions receive 0 problem points until verified. Once an admin marks a valid submission as Accepted, the automated scoring engine credits difficulty points + solving-time bonus + any newly unlocked streak milestone and updates rankings immediately. Rejected or out-of-window submissions earn 0 solving points.',
    },
    {
      id: 'scoring',
      title: '5. Scoring System & Daily Login Points',
      icon: Sparkles,
      body: `Difficulty points: Easy = ${scoringConfig.easyPoints}, Medium = ${scoringConfig.mediumPoints}, Hard = ${scoringConfig.hardPoints}. Daily login points: +${scoringConfig.loginPoints} points awarded once per competition day upon first sign-in (retained even if you miss that day's problem!).`,
    },
    {
      id: 'time-bonus',
      title: '6. 24-Hour Solving-Time Bonus Schedule',
      icon: CalendarDays,
      body: 'Earlier successful submissions earn higher solving-time bonuses based on their original submission timestamp in Asia/Kolkata (IST). Check the 24-hour schedule above for exact active bonuses.',
    },
    {
      id: 'streaks',
      title: '7. Solving Streak Bonuses',
      icon: Flame,
      body: `Only accepted submissions submitted within the daily window extend your streak. Missed, pending, or rejected days do not extend streaks, and a missed day resets your current streak to 0 while preserving your longest streak. Milestone bonuses (${(scoringConfig.streakMilestones || [])
        .map((m) => `${m.days}d = +${m.bonus}`)
        .join(', ')}) are awarded at most once each.`,
    },
    {
      id: 'tiebreak',
      title: '8. Tie-breaking Rules',
      icon: Scale,
      body: 'When participants have equal total points, deterministic tie-breakers apply in strict order: (1) Higher total points, (2) Higher number of accepted problems, (3) Higher cumulative solving-time bonus, (4) Higher longest solving streak, and (5) Earlier accepted submission timestamp.',
    },
    {
      id: 'winners',
      title: '9. Winner Announcement & Prizes',
      icon: Trophy,
      body: `After final verification cutoffs conclude on ${conclusionLabel}, official winners will be announced during ${winnerWindow}. Top 3 podium finishers earn trophies, club prizes, and certificates of excellence.`,
    },
  ];

  const allHourlySlots = scoringConfig.timeBonusSchedule || scoringConfig.timeBonusIntervals || [];

  return (
    <div className="space-y-6">
      <section className="hero-gradient rounded-3xl border border-[#D6CBFF] p-6 sm:p-8">
        <div className="max-w-2xl">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-white/85 px-3 py-1 text-xs font-bold text-[#5741C8]">
            <Award className="h-3.5 w-3.5 text-[#7357E8]" />
            Official Competition Handbook
          </span>
          <h2 className="mt-3 text-2xl font-extrabold text-[#252640]">
            Rules, Time Window &amp; Automated Scoring
          </h2>
          <p className="mt-1.5 text-sm text-[#525573]">
            Submit between 12:00 AM and 11:59:59 PM IST. Points are calculated automatically once accepted.
          </p>
        </div>

        <div className="mt-6 grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div className="rounded-2xl border border-[#B9EBD7] bg-white/90 p-4">
            <p className="text-xs font-bold uppercase text-[#1E8E68]">Easy Problem</p>
            <p className="mt-1 text-2xl font-extrabold text-[#252640]">
              +{scoringConfig.easyPoints} pts
            </p>
          </div>
          <div className="rounded-2xl border border-[#FDE29B] bg-white/90 p-4">
            <p className="text-xs font-bold uppercase text-[#A26E00]">Medium Problem</p>
            <p className="mt-1 text-2xl font-extrabold text-[#252640]">
              +{scoringConfig.mediumPoints} pts
            </p>
          </div>
          <div className="rounded-2xl border border-[#FFC7C4] bg-white/90 p-4">
            <p className="text-xs font-bold uppercase text-[#C8433E]">Hard Problem</p>
            <p className="mt-1 text-2xl font-extrabold text-[#252640]">
              +{scoringConfig.hardPoints} pts
            </p>
          </div>
          <div className="rounded-2xl border border-[#C5E3FC] bg-white/90 p-4">
            <p className="text-xs font-bold uppercase text-[#2F84D6]">Daily Login</p>
            <p className="mt-1 text-2xl font-extrabold text-[#252640]">
              +{scoringConfig.loginPoints} / day
            </p>
          </div>
        </div>

        {/* Full 24-Hour Time Bonus Schedule */}
        <div className="mt-5 rounded-2xl border border-white/80 bg-white/85 p-4">
          <p className="text-xs font-extrabold text-[#252640]">
            24-Hour Solving-Time Bonus Schedule (12:00 AM – 11:59:59 PM IST)
          </p>
          <div className="mt-3 grid grid-cols-3 gap-2 sm:grid-cols-6 lg:grid-cols-12">
            {allHourlySlots.map((slot) => (
              <div
                key={slot.hour}
                className="rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-2 py-2 text-center"
              >
                <p className="text-[10px] font-bold text-[#777B98]">{slot.label}</p>
                <p className="mt-0.5 text-xs font-extrabold text-[#5741C8]">+{slot.bonus}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="space-y-3">
        {sections.map((section) => {
          const Icon = section.icon;
          const isOpen = openId === section.id;
          return (
            <div key={section.id} className="card-surface overflow-hidden rounded-2xl transition">
              <button
                type="button"
                onClick={() => setOpenId(isOpen ? null : section.id)}
                aria-expanded={isOpen}
                className="flex w-full items-center justify-between gap-4 px-5 py-4 text-left transition hover:bg-[#F6F7FC]/70"
              >
                <div className="flex items-center gap-3">
                  <div
                    className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl ${
                      isOpen ? 'bg-[#7357E8] text-white' : 'bg-[#EEE9FF] text-[#5741C8]'
                    }`}
                  >
                    <Icon className="h-4.5 w-4.5" />
                  </div>
                  <span className="text-sm font-extrabold text-[#252640] sm:text-base">
                    {section.title}
                  </span>
                </div>
                <ChevronDown
                  className={`h-5 w-5 shrink-0 text-[#777B98] transition-transform duration-200 ${
                    isOpen ? 'rotate-180 text-[#7357E8]' : ''
                  }`}
                />
              </button>

              <AnimatePresence initial={false}>
                {isOpen && (
                  <motion.div
                    initial={{ height: 0, opacity: 0 }}
                    animate={{ height: 'auto', opacity: 1 }}
                    exit={{ height: 0, opacity: 0 }}
                    transition={{ duration: 0.2 }}
                    className="overflow-hidden"
                  >
                    <div className="border-t border-[#E9E9F2] bg-[#F6F7FC]/60 px-5 py-4 text-sm leading-relaxed text-[#525573]">
                      {section.body}
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          );
        })}
      </section>
    </div>
  );
}
