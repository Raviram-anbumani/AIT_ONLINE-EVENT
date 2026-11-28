import { AlertCircle, Megaphone, RefreshCw } from 'lucide-react';
import { DailyQuestCard } from '../components/challenges/DailyQuestCard';
import { ErrorBoundary } from '../components/common/ErrorBoundary';
import { DashboardHero } from '../components/dashboard/DashboardHero';
import {
  CompetitionProgressCard,
  DecemberPreviewStrip,
  LeaderboardPreviewCard,
  RecentActivityCard,
} from '../components/dashboard/DashboardWidgets';
import { LoginRewardIndicator } from '../components/dashboard/LoginRewardIndicator';
import { PointsBreakdown } from '../components/dashboard/PointsBreakdown';
import { StatsCards } from '../components/dashboard/StatsCards';
import { StreakIndicator } from '../components/dashboard/StreakIndicator';
import { TimeBonusIndicator } from '../components/dashboard/TimeBonusIndicator';
import { useChallenges } from '../context/ChallengeContext';

export default function Dashboard() {
  const { publishedAnnouncements, isLoadingData, dataError, refreshData } = useChallenges();
  const latestAnnouncement = publishedAnnouncements?.[0];

  return (
    <div className="space-y-6">
      {dataError && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#FFC7C4] bg-[#FFEBE9] px-5 py-3.5 text-xs text-[#9F332F]">
          <div className="flex items-center gap-2.5">
            <AlertCircle className="h-4 w-4 shrink-0 text-[#C8433E]" />
            <span className="font-semibold">
              Some competition data could not be loaded: {dataError}
            </span>
          </div>
          <button
            type="button"
            onClick={refreshData}
            className="inline-flex items-center gap-1.5 rounded-xl bg-white px-3 py-1.5 font-bold text-[#C8433E] shadow-2xs transition hover:bg-[#FFF5F5]"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${isLoadingData ? 'animate-spin' : ''}`} />
            <span>Retry</span>
          </button>
        </div>
      )}

      <ErrorBoundary title="Dashboard Header Unavailable">
        <DashboardHero />
      </ErrorBoundary>

      {latestAnnouncement && (
        <div className="flex items-start gap-3 rounded-2xl border border-[#D6CBFF] bg-white px-5 py-3.5 shadow-2xs">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-[#EEE9FF] text-[#5741C8]">
            <Megaphone className="h-4 w-4" />
          </div>
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded-full bg-[#EEE9FF] px-2 py-0.5 text-[10px] font-extrabold text-[#5741C8]">
                {latestAnnouncement.type}
              </span>
              <p className="text-xs font-extrabold text-[#252640]">{latestAnnouncement.title}</p>
            </div>
            <p className="mt-0.5 text-xs text-[#525573]">{latestAnnouncement.message}</p>
          </div>
        </div>
      )}

      <ErrorBoundary title="Daily Login Indicator Unavailable">
        <LoginRewardIndicator />
      </ErrorBoundary>

      <ErrorBoundary title="Statistics Cards Unavailable">
        <StatsCards />
      </ErrorBoundary>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="space-y-6 lg:col-span-7">
          <ErrorBoundary title="Daily Quest Unavailable">
            <DailyQuestCard />
          </ErrorBoundary>
          <ErrorBoundary title="Points Breakdown Unavailable">
            <PointsBreakdown />
          </ErrorBoundary>
          <ErrorBoundary title="December Preview Unavailable">
            <DecemberPreviewStrip />
          </ErrorBoundary>
        </div>

        <div className="space-y-6 lg:col-span-5">
          <div className="grid grid-cols-1 gap-3">
            <ErrorBoundary title="Streak Indicator Unavailable">
              <StreakIndicator />
            </ErrorBoundary>
            <ErrorBoundary title="Time Bonus Indicator Unavailable">
              <TimeBonusIndicator />
            </ErrorBoundary>
          </div>
          <ErrorBoundary title="Competition Progress Unavailable">
            <CompetitionProgressCard />
          </ErrorBoundary>
          <ErrorBoundary title="Recent Activity Unavailable">
            <RecentActivityCard />
          </ErrorBoundary>
          <ErrorBoundary title="Leaderboard Preview Unavailable">
            <LeaderboardPreviewCard />
          </ErrorBoundary>
        </div>
      </div>
    </div>
  );
}
