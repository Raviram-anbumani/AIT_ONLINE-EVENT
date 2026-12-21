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
import {
  CODING_ASSESSMENT_RULES,
  CODING_TIME_BONUS_RULES,
  LATEST_SUBMISSION_RULE_BODY,
  LATEST_SUBMISSION_RULE_TITLE,
  MAX_ARENA_EXITS,
} from '../utils/arenaConstants';
import { SEASON_CONFIG } from '../utils/dates';
import { DEFAULT_CODING_TIME_BONUS_TIERS } from '../utils/scoring';

export default function Rules() {
  const { scoringConfig, competitionInfo, totalDays } = useChallenges();
  const [openId, setOpenId] = useState('scoring');

  const eventName = competitionInfo?.competition_name || 'Decade Dash';
  const startDateLabel = competitionInfo?.start_date || SEASON_CONFIG.eventStartDate;
  const endDateLabel = competitionInfo?.end_date || SEASON_CONFIG.challengeEndDate;
  const conclusionLabel = competitionInfo?.conclusion_date || SEASON_CONFIG.eventEndDate;
  const maxArenaExits = competitionInfo?.max_arena_exits ?? MAX_ARENA_EXITS;
  const winnerWindow =
    competitionInfo?.winner_announcement_period || SEASON_CONFIG.winnerAnnouncementWindow;

  const sections = [
    {
      id: 'overview',
      title: '1. Event Overview & Confidentiality',
      icon: BookOpen,
      body: `${eventName} runs from ${startDateLabel} to ${endDateLabel} (${totalDays} competition days). The coding club publishes one challenge per competition day directly on Decade Dash. Future challenge problems stay strictly confidential until 12:00 AM IST on their scheduled day.`,
    },
    {
      id: 'daily-rules',
      title: '2. Daily Submission Window (12:00 AM – 11:59:59 PM IST)',
      icon: Clock,
      body: `Only today’s challenge can be submitted on ${eventName}, covering the full 24-hour competition day from 12:00 AM to 11:59:59 PM Indian Standard Time (Asia/Kolkata). Once the competition day ends at 12:00 AM IST the following day, the previous day closes and past problem statements remain visible in Problems for review without awarding points or streaks.`,
    },
    {
      id: 'submission',
      title: `3. Proctored Coding Arena, Clipboard Protection & ${maxArenaExits}-Exit Rule`,
      icon: Send,
      body: `Write and submit your solution exclusively inside the Decade Dash Proctored Coding Arena. Fullscreen mode is required throughout coding, and copy, cut, paste, and drag-and-drop are disabled inside the arena editor. Switching tabs or leaving fullscreen pauses the active timer and logs proctoring events. Each challenge allows up to ${maxArenaExits} unsuccessful Coding Arena exits; submitting code or receiving a rejection does not consume an exit.`,
    },
    {
      id: 'verification',
      title: '4. Administrator Evaluation & Automated Scoring',
      icon: ShieldCheck,
      body: 'Club administrators review your submitted source code from the verification queue and mark it Accepted or Rejected. Once Accepted, difficulty points + coding active-time bonus (computed strictly from your active coding timer inside the arena) + streak milestones credit automatically.',
    },
    {
      id: 'scoring',
      title: '5. Scoring System & Daily Login Points',
      icon: Sparkles,
      body: `Difficulty points: Easy = ${scoringConfig.easyPoints}, Medium = ${scoringConfig.mediumPoints}, Hard = ${scoringConfig.hardPoints}. Daily login points: +${scoringConfig.loginPoints} points awarded once per competition day upon first sign-in (retained even if you miss that day's problem!).`,
    },
    {
      id: 'time-bonus',
      title: '6. Coding Active-Time Bonus Rules',
      icon: CalendarDays,
      body: 'Bonus points depend strictly on accumulated active coding time recorded inside the Proctored Coding Arena while in fullscreen and focused tab state — NOT on time of day or administrator review wait time. See the Coding-Time Bonus tiers above.',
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
      body: 'When participants have equal total points, deterministic tie-breakers apply in strict order: (1) Higher total points, (2) Higher number of accepted problems, (3) Higher cumulative coding active-time bonus, (4) Higher longest solving streak, and (5) Earlier accepted submission timestamp.',
    },
    {
      id: 'winners',
      title: '9. Winner Announcement & Prizes',
      icon: Trophy,
      body: `After final verification cutoffs conclude on ${conclusionLabel}, official winners will be announced during ${winnerWindow}. Top 3 podium finishers earn trophies, club prizes, and certificates of excellence.`,
    },
  ];

  const activeTimeTiers =
    scoringConfig.codingTimeBonusTiers && scoringConfig.codingTimeBonusTiers.length > 0
      ? scoringConfig.codingTimeBonusTiers
      : DEFAULT_CODING_TIME_BONUS_TIERS;

  return (
    <div className="space-y-6">
      <section className="hero-gradient rounded-3xl border border-[#D6CBFF] p-6 sm:p-8">
        <div className="max-w-2xl">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-white/85 px-3 py-1 text-xs font-bold text-[#5741C8]">
            <Award className="h-3.5 w-3.5 text-[#7357E8]" />
            Official Competition Handbook
          </span>
          <h2 className="mt-3 text-2xl font-extrabold text-[#252640]">
            Proctored Coding Arena Rules &amp; Automated Scoring
          </h2>
          <p className="mt-1.5 text-sm text-[#525573]">
            Solve and submit inside the Coding Arena between 12:00 AM and 11:59:59 PM IST (max {maxArenaExits} exits per challenge).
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

        {/* Total Arena Time Bonus (Linear Decay) */}
        <div className="mt-5 rounded-2xl border border-white/80 bg-white/85 p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-xs font-extrabold text-[#252640]">
              Total Arena Time Bonus (Linear Decay)
            </p>
            <span
              className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${
                scoringConfig.codingTimeBonusEnabled
                  ? 'bg-[#E5F8F0] text-[#1E8E68]'
                  : 'bg-[#F0F1FA] text-[#777B98]'
              }`}
            >
              {scoringConfig.codingTimeBonusEnabled ? 'Enabled' : 'Disabled'}
            </span>
          </div>

          <div className="mt-3 grid grid-cols-2 gap-2.5 sm:grid-cols-4">
            <div className="rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2.5 text-center">
              <p className="text-[11px] font-bold text-[#777B98]">Starting Bonus</p>
              <p className="mt-0.5 text-sm font-extrabold text-[#5741C8]">30 pts</p>
              <p className="text-[10px] text-[#777B98]">0:00 – 0:59</p>
            </div>
            <div className="rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2.5 text-center">
              <p className="text-[11px] font-bold text-[#777B98]">Decay Rate</p>
              <p className="mt-0.5 text-sm font-extrabold text-[#A26E00]">-1 pt / min</p>
              <p className="text-[10px] text-[#777B98]">per completed min</p>
            </div>
            <div className="rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] px-3 py-2.5 text-center">
              <p className="text-[11px] font-bold text-[#777B98]">Cutoff</p>
              <p className="mt-0.5 text-sm font-extrabold text-[#C8433E]">0 pts</p>
              <p className="text-[10px] text-[#777B98]">at 30:00+</p>
            </div>
            <div className="rounded-xl border border-[#D6CBFF] bg-[#EEE9FF]/70 px-3 py-2.5 text-center">
              <p className="text-[11px] font-bold text-[#5741C8]">Formula</p>
              <p className="mt-0.5 font-mono text-[11px] font-extrabold text-[#252640]">
                max(0, 30 - ⌊t / 60⌋)
              </p>
              <p className="text-[10px] text-[#525573]">t = Total Arena sec</p>
            </div>
          </div>

          <ul className="mt-3 grid grid-cols-1 gap-1.5 text-[11px] text-[#525573] md:grid-cols-2">
            <li className="flex items-start gap-1.5">
              <span className="font-extrabold text-[#7357E8]">•</span>
              <span>
                <strong>Active Coding Time:</strong> Counts only while inside the Coding Arena, fullscreen, focused, and not on the Exit Attempt / Violation modal.
              </span>
            </li>
            <li className="flex items-start gap-1.5">
              <span className="font-extrabold text-[#7357E8]">•</span>
              <span>
                <strong>Exit / Violation Time:</strong> Counts only while inside the Coding Arena on the Exit Attempt / Lock / Pause screen (fullscreen exit, tab switch, blur, pause).
              </span>
            </li>
            <li className="flex items-start gap-1.5">
              <span className="font-extrabold text-[#7357E8]">•</span>
              <span>
                <strong>Total Arena Time (Scoring Basis):</strong> Active Coding Time + Exit/Violation Time. Time bonus is calculated strictly from Total Arena Time.
              </span>
            </li>
            <li className="flex items-start gap-1.5">
              <span className="font-extrabold text-[#7357E8]">•</span>
              <span>
                <strong>Pause &amp; Resume:</strong> All 3 timers pause automatically when you submit code (awaiting review) or exit the arena, and resume seamlessly from where they stopped if you re-enter for another version—without resetting.
              </span>
            </li>
            <li className="flex items-start gap-1.5 md:col-span-2">
              <span className="font-extrabold text-[#7357E8]">•</span>
              <span>
                <strong>Exit Limit:</strong> Max {maxArenaExits} exits per challenge (submitting code via Confirm &amp; Submit does NOT consume an exit attempt).
              </span>
            </li>
          </ul>
        </div>
      </section>

      <section className="card-surface rounded-3xl border border-[#D6CBFF] bg-[#EEE9FF]/45 p-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="flex items-center gap-2 text-base font-extrabold text-[#252640]">
            <ShieldCheck className="h-4.5 w-4.5 text-[#5741C8]" />
            {LATEST_SUBMISSION_RULE_TITLE}
          </h3>
          <span className="rounded-full bg-white px-3 py-1 text-[11px] font-extrabold text-[#5741C8]">
            Latest-Only Active Review
          </span>
        </div>
        <p className="mt-2.5 text-xs leading-relaxed text-[#525573]">
          {LATEST_SUBMISSION_RULE_BODY}
        </p>
        <ul className="mt-3 grid grid-cols-1 gap-2 text-xs text-[#252640] sm:grid-cols-2">
          <li className="rounded-xl border border-[#D6CBFF] bg-white px-3.5 py-2.5 font-semibold">
            • Submitting code or replacing a pending submission never consumes an exit attempt.
          </li>
          <li className="rounded-xl border border-[#D6CBFF] bg-white px-3.5 py-2.5 font-semibold">
            • Receiving a rejection does not consume an additional exit attempt.
          </li>
          <li className="rounded-xl border border-[#D6CBFF] bg-white px-3.5 py-2.5 font-semibold">
            • Only a confirmed exit from an unsuccessful coding session consumes 1 of {maxArenaExits} exits.
          </li>
          <li className="rounded-xl border border-[#D6CBFF] bg-white px-3.5 py-2.5 font-semibold">
            • Accepted solutions permanently complete and lock the challenge within the daily window.
          </li>
        </ul>
      </section>

      <section className="card-surface rounded-3xl p-6">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#E9E9F2] pb-3.5">
          <div>
            <h3 className="text-base font-extrabold text-[#252640]">
              Coding Assessment Rules (v{competitionInfo?.rules_version || '2026.1'})
            </h3>
            <p className="text-xs text-[#777B98]">
              Must be accepted prior to entering each Coding Arena session.
            </p>
          </div>
          <span className="rounded-full bg-[#EEE9FF] px-3 py-1 text-xs font-extrabold text-[#5741C8]">
            Max Exits / Challenge: {maxArenaExits}
          </span>
        </div>
        <ol className="mt-4 grid grid-cols-1 gap-2.5 md:grid-cols-2 text-xs text-[#525573]">
          {CODING_ASSESSMENT_RULES.map((rule, idx) => (
            <li
              key={idx}
              className="flex items-start gap-2.5 rounded-xl border border-[#E9E9F2] bg-[#F6F7FC] p-3"
            >
              <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-[#EEE9FF] text-[10px] font-extrabold text-[#5741C8]">
                {idx + 1}
              </span>
              <span className="font-medium leading-relaxed">{rule}</span>
            </li>
          ))}
        </ol>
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
