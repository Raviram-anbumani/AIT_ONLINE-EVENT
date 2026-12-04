import {
  Activity,
  AlertTriangle,
  CalendarDays,
  CheckCircle2,
  ClipboardCheck,
  Clock,
  FileCheck2,
  Megaphone,
  PlusCircle,
  RefreshCw,
  Sparkles,
  Users,
} from 'lucide-react';
import { useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import { SUBMISSION_STATUS } from '../../utils/calendarStatus';
import {
  formatCalendarCardDate,
  formatCompetitionCountdownText,
  formatCountdownClock,
  formatISTTimeString,
} from '../../utils/dates';
import { ParticipationChart, SubmissionActivityChart } from '../components/AdminCharts';
import { useAdminData } from '../context/AdminDataContext';

export default function AdminDashboard() {
  const {
    now,
    currentCompDay,
    totalDays,
    windowState,
    isTimeSimulated,
    dailyWindowRemaining,
    competitionCountdown,
    competitionRemaining,
    settings,
    submissions,
    students,
    auditLogs,
    dashboardSummary,
    isLoadingData,
    hasLoadedOnce,
    failedSlices,
    dataError,
    refresh,
    setBackendDevClock,
  } = useAdminData();
  const navigate = useNavigate();

  const isInitialLoading = isLoadingData && !hasLoadedOnce;
  const isSummaryUnavailable = !dashboardSummary && !isInitialLoading;

  const kpis = useMemo(() => {
    if (isInitialLoading || !dashboardSummary) {
      const placeholderValue = isInitialLoading ? '...' : '—';
      const placeholderDesc = isInitialLoading
        ? 'Synchronizing database metrics...'
        : 'Synchronization failed — retry required';
      const placeholderTrend = isInitialLoading ? 'Loading' : 'Unavailable';

      return [
        {
          label: 'Total Registered Students',
          value: placeholderValue,
          desc: placeholderDesc,
          trend: placeholderTrend,
          icon: Users,
          bg: 'bg-[#EEE9FF]/75 border-[#DCD3FF]',
          iconColor: 'text-[#7357E8]',
        },
        {
          label: 'Active Participants',
          value: placeholderValue,
          desc: placeholderDesc,
          trend: placeholderTrend,
          icon: Activity,
          bg: 'bg-[#E8F4FE]/80 border-[#C5E3FC]',
          iconColor: 'text-[#2F84D6]',
        },
        {
          label: 'Problems Published',
          value: placeholderValue,
          desc: placeholderDesc,
          trend: placeholderTrend,
          icon: CalendarDays,
          bg: 'bg-[#FFF5D9]/80 border-[#FDE29B]',
          iconColor: 'text-[#A26E00]',
        },
        {
          label: 'Problems Solved',
          value: placeholderValue,
          desc: placeholderDesc,
          trend: placeholderTrend,
          icon: CheckCircle2,
          bg: 'bg-[#E5F8F0]/80 border-[#B9EBD7]',
          iconColor: 'text-[#1E8E68]',
        },
        {
          label: 'Pending Submissions',
          value: placeholderValue,
          desc: placeholderDesc,
          trend: placeholderTrend,
          icon: Clock,
          bg: 'bg-[#FFF5D9]/85 border-[#FDE29B]',
          iconColor: 'text-[#D97706]',
        },
        {
          label: 'Accepted Submissions',
          value: placeholderValue,
          desc: placeholderDesc,
          trend: placeholderTrend,
          icon: FileCheck2,
          bg: 'bg-[#E5F8F0]/85 border-[#B9EBD7]',
          iconColor: 'text-[#1E8E68]',
        },
      ];
    }

    const totalStudents = dashboardSummary.total_registered_students;
    const activeStudentsCount = dashboardSummary.active_students;
    const activeParticipantsCount = dashboardSummary.active_participants_count;
    const publishedProblems = dashboardSummary.published_challenges;
    const assignedChallenges = dashboardSummary.assigned_challenges;
    const summaryTotalDays = dashboardSummary.total_days || totalDays;
    const missingSlots = dashboardSummary.missing_challenge_slots;
    const poolCount = dashboardSummary.pool_challenges_count;
    const totalProblemsSolved = dashboardSummary.total_problems_solved;
    const pendingSubmissions = dashboardSummary.pending_submissions;
    const totalAccepted = dashboardSummary.accepted_submissions;

    return [
      {
        label: 'Total Registered Students',
        value: totalStudents,
        desc: 'Verified SVCE participants',
        trend: `${activeStudentsCount} active`,
        icon: Users,
        bg: 'bg-[#EEE9FF]/75 border-[#DCD3FF]',
        iconColor: 'text-[#7357E8]',
      },
      {
        label: 'Active Participants',
        value: activeParticipantsCount,
        desc: 'Students with accepted solves',
        trend: `${Math.round((activeParticipantsCount / Math.max(1, totalStudents)) * 100)}% active`,
        icon: Activity,
        bg: 'bg-[#E8F4FE]/80 border-[#C5E3FC]',
        iconColor: 'text-[#2F84D6]',
      },
      {
        label: 'Problems Published',
        value: `${publishedProblems}/${summaryTotalDays}`,
        desc: `Assigned: ${assignedChallenges}/${summaryTotalDays} • Missing slots: ${missingSlots} • Pool queue: ${poolCount}`,
        trend: missingSlots > 0 ? `${missingSlots} unassigned` : 'All slots filled',
        icon: CalendarDays,
        bg: 'bg-[#FFF5D9]/80 border-[#FDE29B]',
        iconColor: 'text-[#A26E00]',
      },
      {
        label: 'Problems Solved',
        value: (Number(totalProblemsSolved) || 0).toLocaleString(),
        desc: 'Cumulative student completions',
        trend: 'Auto-scored',
        icon: CheckCircle2,
        bg: 'bg-[#E5F8F0]/80 border-[#B9EBD7]',
        iconColor: 'text-[#1E8E68]',
      },
      {
        label: 'Pending Submissions',
        value: pendingSubmissions,
        desc: 'Awaiting organizer review',
        trend: pendingSubmissions > 0 ? 'Needs review' : 'Queue clear',
        icon: Clock,
        bg: 'bg-[#FFF5D9]/85 border-[#FDE29B]',
        iconColor: 'text-[#D97706]',
      },
      {
        label: 'Accepted Submissions',
        value: totalAccepted,
        desc: 'Verified submission queue items',
        trend: 'Timestamp checked',
        icon: FileCheck2,
        bg: 'bg-[#E5F8F0]/85 border-[#B9EBD7]',
        iconColor: 'text-[#1E8E68]',
      },
    ];
  }, [dashboardSummary, isInitialLoading, totalDays]);

  const participationMetrics = useMemo(() => {
    const todaySubs = submissions.filter((s) => s.day === currentCompDay);
    const solvedToday = todaySubs.filter((s) => s.status === SUBMISSION_STATUS.ACCEPTED).length;
    const pendingToday = todaySubs.filter((s) => s.status === SUBMISSION_STATUS.PENDING).length;
    const submittedToday = todaySubs.length;
    const dailyActive = students.filter((s) => s.currentStreak > 0).length;
    const totalStudents = dashboardSummary?.total_registered_students ?? students.length;
    const missedToday =
      windowState === 'closed' ? Math.max(0, totalStudents - solvedToday - pendingToday) : 0;

    return { dailyActive, submittedToday, solvedToday, pendingToday, missedToday };
  }, [submissions, students, currentCompDay, windowState, dashboardSummary]);

  const dailySeries = useMemo(() => {
    if (!dashboardSummary?.daily_submission_series?.length) {
      return [];
    }
    return dashboardSummary.daily_submission_series.map((item) => ({
      day: item.day,
      accepted: item.accepted,
      pending: item.pending,
      rejected: item.rejected,
    }));
  }, [dashboardSummary]);

  const todayProblemText = useMemo(() => {
    if (isInitialLoading) return 'Loading...';
    if (!dashboardSummary) return 'Unavailable (Sync Error)';
    if (dashboardSummary.today_challenge_assigned) {
      return `${dashboardSummary.today_challenge_title} (${dashboardSummary.today_challenge_status})`;
    }
    return 'Unassigned';
  }, [dashboardSummary, isInitialLoading]);

  return (
    <div className="space-y-6">
      {isTimeSimulated && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#FDE29B] bg-[#FFF5D9] px-5 py-3 text-xs text-[#A26E00]">
          <div className="flex items-center gap-2">
            <Clock className="h-4 w-4 shrink-0" />
            <span className="font-bold">
              Dev Clock Simulation Active: {formatISTTimeString(now.toISOString())} (Day{' '}
              {currentCompDay} of {totalDays})
            </span>
          </div>
          <button
            type="button"
            onClick={() => setBackendDevClock(null)}
            className="rounded-xl bg-white px-3 py-1.5 font-extrabold text-[#A26E00] shadow-2xs transition hover:bg-[#FFFDF5]"
          >
            Reset to Real Server Clock
          </button>
        </div>
      )}

      {isSummaryUnavailable && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#FFC7C4] bg-[#FFEBE9]/85 px-5 py-3.5 text-xs text-[#C8433E]">
          <div className="flex items-center gap-2.5">
            <AlertTriangle className="h-4 w-4 shrink-0" />
            <div>
              <p className="font-extrabold">Dashboard metrics are temporarily unavailable</p>
              <p className="text-[#7A2A27]">
                {dataError ||
                  (failedSlices?.includes?.('dashboard')
                    ? 'The backend dashboard summary endpoint returned an error.'
                    : 'Waiting for authoritative summary data from the backend.')}
              </p>
            </div>
          </div>
          <button
            type="button"
            disabled={isLoadingData}
            onClick={() => refresh()}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#FFC7C4] bg-white px-3.5 py-1.5 font-bold text-[#C8433E] hover:bg-[#FFEBE9] disabled:opacity-60"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${isLoadingData ? 'animate-spin' : ''}`} />
            Retry Sync
          </button>
        </div>
      )}

      {/* KPI Grid */}
      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {kpis.map((kpi) => {
          const Icon = kpi.icon;
          return (
            <div
              key={kpi.label}
              className={`rounded-2xl border p-5 shadow-2xs transition hover:-translate-y-0.5 ${kpi.bg}`}
            >
              <div className="flex items-start justify-between gap-3">
                <div>
                  <p className="text-xs font-bold uppercase tracking-wide text-[#777B98]">
                    {kpi.label}
                  </p>
                  <p className="mt-2 text-3xl font-extrabold text-[#252640] tabular-nums">
                    {kpi.value}
                  </p>
                </div>
                <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-white shadow-xs">
                  <Icon className={`h-5 w-5 ${kpi.iconColor}`} />
                </div>
              </div>
              <div className="mt-3 flex items-center justify-between text-xs">
                <span className="font-medium text-[#525573]">{kpi.desc}</span>
                <span className="rounded-full bg-white/90 px-2.5 py-0.5 text-[11px] font-bold text-[#5741C8]">
                  {kpi.trend}
                </span>
              </div>
            </div>
          );
        })}
      </section>

      {/* Competition Status & Quick Actions */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <section className="card-surface rounded-3xl p-6 lg:col-span-7">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E9E9F2] pb-4">
            <div>
              <h2 className="text-base font-extrabold text-[#252640]">Competition Status</h2>
              <p className="text-xs text-[#777B98]">
                {settings.competitionName} • {settings.startDate} to {settings.endDate}
              </p>
            </div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-[#EEE9FF] px-3 py-1 text-xs font-extrabold capitalize text-[#5741C8]">
              <Sparkles className="h-3.5 w-3.5" />
              Status: {settings.eventStatus}
            </span>
          </div>

          <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 text-xs">
            <div className="rounded-2xl bg-[#F6F7FC] p-3.5">
              <p className="font-bold text-[#777B98]">Current Competition Day</p>
              <p className="mt-1 text-base font-extrabold text-[#252640]">
                {currentCompDay === 0
                  ? `Pre-Season (Starts ${formatCalendarCardDate(settings.startDate)})`
                  : `Day ${currentCompDay} of ${totalDays}`}
              </p>
            </div>
            <div className="rounded-2xl bg-[#F6F7FC] p-3.5">
              <p className="font-bold text-[#777B98]">Today&apos;s Problem Status</p>
              <p
                className={`mt-1 truncate text-base font-extrabold ${
                  !dashboardSummary
                    ? 'text-[#C8433E]'
                    : dashboardSummary.today_challenge_assigned
                    ? 'text-[#1E8E68]'
                    : 'text-[#A26E00]'
                }`}
              >
                {todayProblemText}
              </p>
            </div>
            <div className="rounded-2xl bg-[#F6F7FC] p-3.5">
              <p className="font-bold text-[#777B98]">Daily Submission Window (IST)</p>
              <p className="mt-1 font-extrabold text-[#252640]">
                12:00 AM – 11:59:59 PM IST ({windowState})
              </p>
            </div>
            <div className="rounded-2xl bg-[#F6F7FC] p-3.5">
              <p className="font-bold text-[#777B98]">
                {windowState === 'open'
                  ? 'Window Closes In'
                  : competitionCountdown?.isEnded
                  ? 'Competition Status'
                  : competitionCountdown?.phase === 'upcoming'
                  ? 'Competition Starts In'
                  : `Competition Ends (${formatCalendarCardDate(settings.endDate)})`}
              </p>
              <p className="mt-1 font-extrabold text-[#5741C8] tabular-nums">
                {windowState === 'open'
                  ? formatCountdownClock(dailyWindowRemaining)
                  : formatCompetitionCountdownText(competitionCountdown || competitionRemaining)}
              </p>
            </div>
          </div>
        </section>

        <section className="card-surface rounded-3xl p-6 lg:col-span-5">
          <h2 className="text-base font-extrabold text-[#252640]">Quick Actions</h2>
          <p className="mt-0.5 text-xs text-[#777B98]">
            Jump directly to core organizer workflows
          </p>

          <div className="mt-4 grid grid-cols-1 gap-2.5 sm:grid-cols-2">
            <button
              type="button"
              onClick={() => navigate('/admin/problems')}
              className="flex items-center gap-2.5 rounded-2xl border border-[#D6CBFF] bg-[#EEE9FF]/70 p-3.5 text-left text-xs font-extrabold text-[#5741C8] transition hover:bg-[#EEE9FF]"
            >
              <PlusCircle className="h-4.5 w-4.5 shrink-0" />
              <span>Add / Manage Problems</span>
            </button>
            <button
              type="button"
              onClick={() => navigate('/admin/submissions')}
              className="flex items-center gap-2.5 rounded-2xl border border-[#FDE29B] bg-[#FFF5D9]/80 p-3.5 text-left text-xs font-extrabold text-[#A26E00] transition hover:bg-[#FFF5D9]"
            >
              <ClipboardCheck className="h-4.5 w-4.5 shrink-0" />
              <span>Review Pending Queue</span>
            </button>
            <button
              type="button"
              onClick={() => navigate('/admin/students')}
              className="flex items-center gap-2.5 rounded-2xl border border-[#B9EBD7] bg-[#E5F8F0]/80 p-3.5 text-left text-xs font-extrabold text-[#1E8E68] transition hover:bg-[#E5F8F0]"
            >
              <Users className="h-4.5 w-4.5 shrink-0" />
              <span>View All Students</span>
            </button>
            <button
              type="button"
              onClick={() => navigate('/admin/announcements')}
              className="flex items-center gap-2.5 rounded-2xl border border-[#C5E3FC] bg-[#E8F4FE]/80 p-3.5 text-left text-xs font-extrabold text-[#2F84D6] transition hover:bg-[#E8F4FE]"
            >
              <Megaphone className="h-4.5 w-4.5 shrink-0" />
              <span>Post Announcement</span>
            </button>
          </div>
        </section>
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <section className="card-surface rounded-3xl p-6 lg:col-span-5">
          <h2 className="text-base font-extrabold text-[#252640]">Participation Overview</h2>
          <p className="mt-0.5 mb-5 text-xs text-[#777B98]">
            Today&apos;s cohort participation and verification snapshot
          </p>
          <ParticipationChart metrics={participationMetrics} />
        </section>

        <section className="card-surface rounded-3xl p-6 lg:col-span-7">
          <h2 className="text-base font-extrabold text-[#252640]">Submission Activity</h2>
          <p className="mt-0.5 mb-4 text-xs text-[#777B98]">
            Daily accepted, pending, and rejected counts across the recent 7 competition days
          </p>
          {dailySeries.length > 0 ? (
            <SubmissionActivityChart dailySeries={dailySeries} />
          ) : (
            <div className="flex h-48 items-center justify-center rounded-2xl border border-dashed border-[#E9E9F2] bg-[#F6F7FC] text-xs font-semibold text-[#777B98]">
              {isInitialLoading
                ? 'Loading daily submission activity...'
                : isSummaryUnavailable
                ? 'Submission chart unavailable until dashboard sync succeeds.'
                : 'No competition submission series available yet.'}
            </div>
          )}
        </section>
      </div>

      {/* Recent Excel Bulk Imports */}
      {Array.isArray(dashboardSummary?.recent_imports) && dashboardSummary.recent_imports.length > 0 && (
        <section className="card-surface rounded-3xl p-6">
          <div className="flex items-center justify-between gap-2 border-b border-[#E9E9F2] pb-4">
            <div>
              <h2 className="text-base font-extrabold text-[#252640]">
                Recent Excel Bulk Imports
              </h2>
              <p className="text-xs text-[#777B98]">
                First-N valid assignment batches &amp; remaining problem slots
              </p>
            </div>
            <button
              type="button"
              onClick={() => navigate('/admin/problems')}
              className="text-xs font-bold text-[#7357E8] hover:underline"
            >
              Manage Schedule &amp; Pool →
            </button>
          </div>
          <div className="mt-4 divide-y divide-[#E9E9F2] text-xs">
            {dashboardSummary.recent_imports.slice(0, 4).map((imp) => (
              <div key={imp.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5">
                <div>
                  <p className="font-bold text-[#252640]">{imp.filename}</p>
                  <p className="text-[11px] text-[#777B98]">Imported by {imp.admin_name}</p>
                </div>
                <div className="flex flex-wrap items-center gap-2 font-bold">
                  <span className="rounded-lg bg-[#E5F8F0] px-2.5 py-1 text-[#1E8E68]">
                    {imp.assigned_count} assigned
                  </span>
                  <span className="rounded-lg bg-[#EAF4FE] px-2.5 py-1 text-[#1D5FA8]">
                    {imp.pooled_count} pooled
                  </span>
                  <span className="rounded-lg bg-[#FFF5D9] px-2.5 py-1 text-[#A26E00]">
                    {imp.missing_slots_remaining} missing
                  </span>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Recent Admin Activity */}
      <section className="card-surface rounded-3xl p-6">
        <div className="flex items-center justify-between gap-2 border-b border-[#E9E9F2] pb-4">
          <div>
            <h2 className="text-base font-extrabold text-[#252640]">
              Recent Administrative Activity
            </h2>
            <p className="text-xs text-[#777B98]">Latest recorded club organizer actions</p>
          </div>
          <button
            type="button"
            onClick={() => navigate('/admin/audit-logs')}
            className="text-xs font-bold text-[#7357E8] hover:underline"
          >
            View All Audit Logs →
          </button>
        </div>

        <div className="mt-4 divide-y divide-[#E9E9F2]">
          {auditLogs.slice(0, 6).map((log) => (
            <div
              key={log.id}
              className="flex flex-wrap items-center justify-between gap-3 py-3 text-xs"
            >
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded-lg bg-[#EEE9FF] px-2 py-0.5 text-[10px] font-extrabold text-[#5741C8]">
                    {log.action}
                  </span>
                  <span className="font-bold text-[#252640]">{log.affectedRecord}</span>
                </div>
                <p className="mt-1 text-[#525573]">{log.description}</p>
              </div>
              <div className="text-right text-[11px] text-[#777B98]">
                <p className="font-bold text-[#252640]">{log.adminName}</p>
                <p>{formatISTTimeString(log.timestamp)} IST</p>
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
