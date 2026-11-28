import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { toast } from 'sonner';
import { MOCK_ACHIEVEMENTS } from '../data/mockAchievements';
import { notifyClockUpdated, useCountdown } from '../hooks/useCountdown';
import { apiRequest } from '../services/apiClient';
import { SUBMISSION_STATUS } from '../utils/calendarStatus';
import { setDevSimulatedTimeOverride, setServerClockSync } from '../utils/dates';
import { getDifficultyPoints } from '../utils/scoring';
import { useAuth } from './AuthContext';
import { useNotifications } from './NotificationContext';

const ChallengeContext = createContext(null);

const BACKEND_STATUS_TO_UI = {
  upcoming: SUBMISSION_STATUS.LOCKED,
  locked: SUBMISSION_STATUS.LOCKED,
  available: SUBMISSION_STATUS.NOT_SUBMITTED,
  not_submitted: SUBMISSION_STATUS.NOT_SUBMITTED,
  pending: SUBMISSION_STATUS.PENDING,
  accepted: SUBMISSION_STATUS.ACCEPTED,
  rejected: SUBMISSION_STATUS.REJECTED,
  missed: SUBMISSION_STATUS.MISSED,
  closed: SUBMISSION_STATUS.CLOSED,
};

function mapBackendStatus(raw) {
  if (!raw) return SUBMISSION_STATUS.NOT_SUBMITTED;
  return BACKEND_STATUS_TO_UI[String(raw).toLowerCase()] || SUBMISSION_STATUS.NOT_SUBMITTED;
}

function mapChallengeDto(ch, submission = null, statusOverride = null, isWindowOpen = false) {
  if (!ch) return null;
  const difficulty = ch.difficulty || 'Medium';
  const earnedDiff = submission?.awardedDifficultyPoints ?? 0;
  const earnedTime = submission?.awardedTimeBonus ?? 0;
  return {
    id: ch.id,
    day: ch.day_number,
    challengeDate: ch.challenge_date,
    title: ch.title,
    leetcodeNumber: ch.leetcode_number,
    slug: ch.slug,
    leetcodeUrl: ch.leetcode_url,
    difficulty,
    points: getDifficultyPoints(difficulty),
    topic: ch.topic,
    estimatedTime: ch.estimated_time,
    summary: ch.description,
    description: ch.description,
    hint: ch.hint,
    status: statusOverride || mapBackendStatus(ch.status || submission?.status || 'available'),
    submission: submission || null,
    earnedDifficultyPoints: earnedDiff,
    earnedTimeBonus: earnedTime,
    earnedPoints: earnedDiff + earnedTime,
    isWindowOpen: Boolean(isWindowOpen),
  };
}

function mapSubmissionDto(sub) {
  if (!sub) return null;
  return {
    id: sub.id,
    day: sub.competition_day,
    challengeId: sub.challenge_id,
    status: mapBackendStatus(sub.status),
    attemptNumber: sub.attempt_number,
    leetcodeUsername: sub.leetcode_username || '',
    submissionUrl: sub.submission_url,
    submittedAt: sub.submitted_at,
    submittedAtIst: sub.submitted_at_ist,
    reviewedAt: sub.reviewed_at,
    reviewedAtIst: sub.reviewed_at_ist,
    rejectionReason: sub.rejection_reason,
    reviewerNote: sub.reviewer_note,
    awardedDifficultyPoints: sub.awarded_difficulty_points || 0,
    awardedTimeBonus: sub.awarded_time_bonus || 0,
  };
}

function mapLeaderboardEntryDto(e) {
  return {
    id: e.student_id,
    rank: e.rank,
    name: e.name,
    regNo: e.reg_no,
    college: e.college || 'SVCE',
    department: e.department,
    year: e.year,
    leetcodeUsername: e.leetcode_username || '',
    avatarColor: e.avatar_color || '#7357E8',
    points: e.total_points,
    problemPoints: e.difficulty_points,
    loginPoints: e.daily_login_points,
    timeBonusPoints: e.time_bonus_points,
    streakBonus: e.streak_bonus_points,
    completionBonus: e.completion_bonus_points,
    manualAdjustmentPoints: e.adjustment_points,
    solvedCount: e.solved_count,
    currentStreak: e.current_streak,
    longestStreak: e.longest_streak,
    earliestAcceptedTimeMs: e.earliest_accepted_at
      ? new Date(e.earliest_accepted_at).getTime()
      : Number.MAX_SAFE_INTEGER,
    isCurrentUser: Boolean(e.is_current_user),
    rankMovement: 0,
  };
}

async function fetchAllStudentSubmissions() {
  const firstRes = await apiRequest('/student/submissions?page=1&page_size=50', {
    scope: 'student',
  });
  const items = [...(firstRes?.data?.items || [])];
  const totalPages = firstRes?.data?.total_pages || 1;
  if (totalPages > 1) {
    const rest = await Promise.allSettled(
      Array.from({ length: totalPages - 1 }, (_, i) =>
        apiRequest(`/student/submissions?page=${i + 2}&page_size=50`, {
          scope: 'student',
        })
      )
    );
    for (const r of rest) {
      if (r.status === 'fulfilled' && Array.isArray(r.value?.data?.items)) {
        items.push(...r.value.data.items);
      }
    }
  }
  return items;
}

function ChallengeProviderInner({ user, children }) {
  const { refreshNotifications } = useNotifications();
  const {
    now,
    istParts,
    currentCompDay,
    windowState,
    dailyWindowRemaining,
    nextUnlockRemaining,
    competitionRemaining,
  } = useCountdown();

  const [isLoadingData, setIsLoadingData] = useState(Boolean(user));
  const [dataError, setDataError] = useState(null);
  const [dashboard, setDashboard] = useState(null);
  const [competitionInfo, setCompetitionInfo] = useState(null);
  const [calendarData, setCalendarData] = useState(null);
  const [visibleChallengesRaw, setVisibleChallengesRaw] = useState([]);
  const [todayChallengeData, setTodayChallengeData] = useState(null);
  const [submissionsList, setSubmissionsList] = useState([]);
  const [leaderboardItems, setLeaderboardItems] = useState([]);
  const [publishedAnnouncements, setPublishedAnnouncements] = useState([]);
  const [activities, setActivities] = useState([]);
  const [pointTransactions, setPointTransactions] = useState([]);
  const [xpEvent, setXpEvent] = useState(null);
  const [badgeModalQueue, setBadgeModalQueue] = useState([]);

  const fetchAllStudentData = useCallback(async () => {
    if (!user) {
      setIsLoadingData(false);
      setDataError(null);
      return;
    }

    setIsLoadingData(true);
    setDataError(null);

    const results = await Promise.allSettled([
      apiRequest('/student/dashboard', { scope: 'student' }),
      apiRequest('/student/competition', { scope: 'student' }),
      apiRequest('/student/calendar', { scope: 'student' }),
      apiRequest('/student/challenges?page=1&page_size=50&order=desc', { scope: 'student' }),
      apiRequest('/student/challenges/today', { scope: 'student' }),
      fetchAllStudentSubmissions(),
      apiRequest('/student/leaderboard?page=1&page_size=100', { scope: 'student' }),
      apiRequest('/student/announcements', { scope: 'student' }),
      apiRequest('/student/activities?limit=25', { scope: 'student' }),
      apiRequest('/student/point-transactions?page=1&page_size=100', { scope: 'student' }),
    ]);

    const [
      dashRes,
      compRes,
      calRes,
      chRes,
      todayRes,
      subRes,
      lbRes,
      annRes,
      actRes,
      txRes,
    ] = results;

    let dash = dashRes.status === 'fulfilled' ? dashRes.value?.data || null : null;
    const comp = compRes.status === 'fulfilled' ? compRes.value?.data || null : null;

    if (comp?.server_time_ist) {
      setServerClockSync(comp.server_time_ist);
      notifyClockUpdated();
    }

    if (!dash && !comp) {
      const reason =
        dashRes.status === 'rejected'
          ? dashRes.reason?.message
          : compRes.status === 'rejected'
          ? compRes.reason?.message
          : 'Unable to load dashboard data from server.';
      setDataError(reason || 'Unable to load dashboard data from server.');
    }

    if (comp?.status === 'active' && dash && !dash.today_daily_login_recorded) {
      try {
        const dlRes = await apiRequest('/student/daily-login', {
          scope: 'student',
          method: 'POST',
        });
        if (dlRes?.data?.newly_recorded) {
          const [refreshedDash, refreshedAct, refreshedTx] = await Promise.allSettled([
            apiRequest('/student/dashboard', { scope: 'student' }),
            apiRequest('/student/activities?limit=25', { scope: 'student' }),
            apiRequest('/student/point-transactions?page=1&page_size=100', {
              scope: 'student',
            }),
          ]);
          if (refreshedDash.status === 'fulfilled' && refreshedDash.value?.data) {
            dash = refreshedDash.value.data;
          }
          if (refreshedAct.status === 'fulfilled') {
            setActivities(
              (refreshedAct.value?.data || []).map((a) => ({
                id: a.id,
                type: a.type,
                title: a.title,
                detail: a.detail,
                points: a.points,
                timestamp: a.created_at,
              }))
            );
          }
          if (refreshedTx.status === 'fulfilled') {
            setPointTransactions(refreshedTx.value?.data?.items || []);
          }
        }
      } catch {
        // Daily login is optional; do not break dashboard if it fails
      }
    }

    if (dash) setDashboard(dash);
    if (comp) setCompetitionInfo(comp);
    if (calRes.status === 'fulfilled') setCalendarData(calRes.value?.data || null);
    if (chRes.status === 'fulfilled') setVisibleChallengesRaw(chRes.value?.data?.items || []);
    if (todayRes.status === 'fulfilled') setTodayChallengeData(todayRes.value?.data || null);
    if (subRes.status === 'fulfilled') {
      setSubmissionsList((subRes.value || []).map(mapSubmissionDto));
    }
    if (lbRes.status === 'fulfilled') {
      setLeaderboardItems((lbRes.value?.data?.items || []).map(mapLeaderboardEntryDto));
    }
    if (annRes.status === 'fulfilled') {
      setPublishedAnnouncements(
        (annRes.value?.data || []).map((a) => ({
          id: a.id,
          title: a.title,
          message: a.message,
          type: a.type,
          publishedAt: a.published_at,
        }))
      );
    }
    if (actRes.status === 'fulfilled') {
      setActivities(
        (actRes.value?.data || []).map((a) => ({
          id: a.id,
          type: a.type,
          title: a.title,
          detail: a.detail,
          points: a.points,
          timestamp: a.created_at,
        }))
      );
    }
    if (txRes.status === 'fulfilled') {
      setPointTransactions(txRes.value?.data?.items || []);
    }

    const unseenBadges = (dash?.earned_achievements || [])
      .filter((b) => !b.seen)
      .map((b) => ({
        id: b.badge_id,
        name: b.name,
        description: b.description,
        requirement: b.requirement,
        iconName: b.icon_name,
        accent: b.accent,
        pointsHint: b.points_hint,
        unlocked: true,
        unlockedAt: b.unlocked_at,
      }));
    if (unseenBadges.length > 0) {
      setBadgeModalQueue(unseenBadges);
    }

    refreshNotifications();
    setIsLoadingData(false);
  }, [user, refreshNotifications]);

  useEffect(() => {
    fetchAllStudentData();
  }, [fetchAllStudentData]);

  const submissionsByDay = useMemo(() => {
    const map = {};
    for (const sub of submissionsList) {
      const existing = map[sub.day];
      if (!existing) {
        map[sub.day] = sub;
      } else if (sub.status === SUBMISSION_STATUS.ACCEPTED) {
        map[sub.day] = sub;
      } else if (
        existing.status !== SUBMISSION_STATUS.ACCEPTED &&
        sub.status === SUBMISSION_STATUS.PENDING
      ) {
        map[sub.day] = sub;
      } else if (
        existing.status !== SUBMISSION_STATUS.ACCEPTED &&
        existing.status !== SUBMISSION_STATUS.PENDING &&
        sub.attemptNumber > existing.attemptNumber
      ) {
        map[sub.day] = sub;
      }
    }
    return map;
  }, [submissionsList]);

  const effectiveCurrentDay = dashboard?.current_day ?? currentCompDay;
  const effectiveWindowState = useMemo(() => {
    if (competitionInfo?.status === 'upcoming') return 'pre_season';
    if (competitionInfo?.status === 'completed') return 'closed';
    if (competitionInfo) {
      return competitionInfo.is_submission_window_open ? 'open' : 'closed';
    }
    return windowState;
  }, [competitionInfo, windowState]);

  const problems = useMemo(
    () =>
      visibleChallengesRaw.map((item) => {
        const ch = item.challenge || item;
        const sub = submissionsByDay[ch.day_number] || null;
        return mapChallengeDto(
          ch,
          sub,
          mapBackendStatus(item.day_state || ch.status),
          ch.day_number === effectiveCurrentDay && effectiveWindowState === 'open'
        );
      }),
    [visibleChallengesRaw, submissionsByDay, effectiveCurrentDay, effectiveWindowState]
  );

  const todayProblem = useMemo(() => {
    if (!todayChallengeData?.challenge) return null;
    const ch = todayChallengeData.challenge;
    const sub =
      todayChallengeData.current_submission
        ? mapSubmissionDto({
            ...todayChallengeData.current_submission,
            competition_day: ch.day_number,
            challenge_id: ch.id,
          })
        : submissionsByDay[ch.day_number] || null;
    return mapChallengeDto(
      ch,
      sub,
      mapBackendStatus(todayChallengeData.submission_status || todayChallengeData.day_status),
      Boolean(todayChallengeData.can_submit || effectiveWindowState === 'open')
    );
  }, [todayChallengeData, submissionsByDay, effectiveWindowState]);

  const calendarEntries = useMemo(() => {
    if (!calendarData?.days) return [];
    const problemsByDay = new Map(problems.map((p) => [p.day, p]));
    const mapped = calendarData.days.map((entry) => {
      const sub = submissionsByDay[entry.day_number] || null;
      const fullProblem = problemsByDay.get(entry.day_number) || null;
      const earnedDifficultyPoints = Number(
        sub?.awardedDifficultyPoints ?? fullProblem?.earnedDifficultyPoints ?? 0
      );
      const earnedTimeBonus = Number(
        sub?.awardedTimeBonus ?? fullProblem?.earnedTimeBonus ?? 0
      );
      const earnedPoints = earnedDifficultyPoints + earnedTimeBonus;
      const isToday = entry.day_number === effectiveCurrentDay;
      const isWindowOpen = isToday && effectiveWindowState === 'open';
      const problem = entry.challenge
        ? {
            id: entry.challenge.id,
            day: entry.day_number,
            title: entry.challenge.title,
            difficulty: entry.challenge.difficulty,
            points: getDifficultyPoints(entry.challenge.difficulty),
            leetcodeNumber: entry.challenge.leetcode_number,
            topic: entry.challenge.topic,
            slug: fullProblem?.slug || '',
            leetcodeUrl: fullProblem?.leetcodeUrl || 'https://leetcode.com/problems/',
            summary: fullProblem?.summary || fullProblem?.description || '',
            hint: fullProblem?.hint || '',
          }
        : fullProblem;
      return {
        day: entry.day_number,
        date: entry.date,
        status: mapBackendStatus(entry.state),
        isLocked: Boolean(entry.is_locked),
        isToday,
        isWindowOpen,
        isFinale: false,
        solvingCreditEarned: Boolean(entry.solving_credit_earned),
        earnedDifficultyPoints,
        earnedTimeBonus,
        earnedPoints,
        problem,
        submission: sub,
      };
    });

    const hasFinale = mapped.some((e) => e.day === 31 || e.isFinale);
    if (!hasFinale && mapped.length === 30) {
      const isFinaleUnlocked =
        competitionInfo?.status === 'completed' || effectiveCurrentDay >= 31;
      mapped.push({
        day: 31,
        date: '2026-12-31',
        status: SUBMISSION_STATUS.FINALE,
        isLocked: !isFinaleUnlocked,
        isToday: false,
        isWindowOpen: false,
        isFinale: true,
        title: 'Decade Dash Season Finale',
        summary:
          'Decade Dash concludes on December 31, 2026. Final leaderboard verification finishes before winners are announced in January 2027.',
        solvingCreditEarned: false,
        earnedDifficultyPoints: 0,
        earnedTimeBonus: 0,
        earnedPoints: 0,
        problem: null,
        submission: null,
      });
    }
    return mapped;
  }, [calendarData, problems, submissionsByDay, effectiveCurrentDay, effectiveWindowState, competitionInfo]);

  const dailyLedger = useMemo(() => {
    const byDay = new Map();
    const titleByDay = new Map(problems.map((p) => [p.day, p.title]));

    for (const tx of pointTransactions) {
      const day = tx.competition_day;
      if (!day) continue;
      if (!byDay.has(day)) {
        const sub = submissionsByDay[day];
        byDay.set(day, {
          day,
          problemTitle: titleByDay.get(day) || `Day ${day} Challenge`,
          status: sub?.status || 'available',
          problemPoints: 0,
          loginPoints: 0,
          timeBonus: 0,
          dayTotal: 0,
        });
      }
      const row = byDay.get(day);
      if (tx.transaction_type === 'challenge_difficulty') row.problemPoints += tx.points;
      else if (tx.transaction_type === 'daily_login') row.loginPoints += tx.points;
      else if (tx.transaction_type === 'time_bonus') row.timeBonus += tx.points;
      row.dayTotal += tx.points;
    }

    return Array.from(byDay.values()).sort((a, b) => a.day - b.day);
  }, [pointTransactions, problems, submissionsByDay]);

  const stats = useMemo(() => {
    const acceptedSubs = Object.values(submissionsByDay).filter(
      (s) => s.status === SUBMISSION_STATUS.ACCEPTED
    );
    let easySolved = 0;
    let mediumSolved = 0;
    let hardSolved = 0;
    for (const p of problems) {
      if (p.status === SUBMISSION_STATUS.ACCEPTED) {
        if (p.difficulty === 'Easy') easySolved += 1;
        else if (p.difficulty === 'Medium') mediumSolved += 1;
        else if (p.difficulty === 'Hard') hardSolved += 1;
      }
    }
    return {
      totalPoints: dashboard?.total_points ?? 0,
      problemPoints: dashboard?.difficulty_points ?? 0,
      loginPoints: dashboard?.daily_login_points ?? 0,
      timeBonusPoints: dashboard?.time_bonus_points ?? 0,
      streakBonus: dashboard?.streak_bonus_points ?? 0,
      completionBonus: dashboard?.completion_bonus_points ?? 0,
      manualAdjustmentPoints: dashboard?.adjustment_points ?? 0,
      solvedCount: dashboard?.accepted_challenges_count ?? acceptedSubs.length,
      easySolved,
      mediumSolved,
      hardSolved,
      currentStreak: dashboard?.current_streak ?? 0,
      longestStreak: dashboard?.longest_streak ?? 0,
      dailyLedger,
    };
  }, [dashboard, problems, submissionsByDay, dailyLedger]);

  const achievements = useMemo(() => {
    const earnedMap = new Map(
      (dashboard?.earned_achievements || []).map((a) => [a.badge_id, a])
    );
    return MOCK_ACHIEVEMENTS.map((def) => {
      const earned = earnedMap.get(def.id);
      let currentVal = 0;
      if (def.metric === 'solvedCount') currentVal = stats.solvedCount;
      else if (def.metric === 'hardSolved') currentVal = stats.hardSolved;
      else if (def.metric === 'longestStreak') currentVal = stats.longestStreak;

      const progressPct = Math.min(100, Math.round((currentVal / def.target) * 100));
      return {
        ...def,
        unlocked: Boolean(earned) || currentVal >= def.target,
        unlockedAt: earned?.unlocked_at || null,
        progressCurrent: Math.min(currentVal, def.target),
        progressPct: earned ? 100 : progressPct,
      };
    });
  }, [dashboard, stats]);

  const submitSolution = useCallback(
    async ({ day, leetcodeUsername, submissionUrl }) => {
      if (!user) return { ok: false, error: 'Please log in first.' };
      const targetProblem =
        todayProblem?.day === day ? todayProblem : problems.find((p) => p.day === day);
      if (!targetProblem?.id) {
        return { ok: false, error: 'Challenge is not available for submission.' };
      }

      try {
        const res = await apiRequest('/student/submissions', {
          scope: 'student',
          method: 'POST',
          body: {
            challenge_id: targetProblem.id,
            submission_url: submissionUrl.trim(),
            leetcode_username: leetcodeUsername?.trim() || undefined,
          },
        });
        toast.success('Submitted for verification! Points will calculate once accepted.');
        await fetchAllStudentData();
        return { ok: true, submission: mapSubmissionDto(res?.data) };
      } catch (err) {
        const msg = err?.message || 'Submission failed. Please check your LeetCode URL.';
        toast.error(msg);
        return { ok: false, error: msg };
      }
    },
    [user, todayProblem, problems, fetchAllStudentData]
  );

  const setDevTimePreset = useCallback(
    (presetIdOrNull) => {
      setDevSimulatedTimeOverride(presetIdOrNull);
      notifyClockUpdated();
      fetchAllStudentData();
    },
    [fetchAllStudentData]
  );

  const dismissBadgeModal = useCallback(async () => {
    setBadgeModalQueue((prev) => prev.slice(1));
    try {
      await apiRequest('/student/achievements/mark-seen', {
        scope: 'student',
        method: 'POST',
      });
    } catch {
      // Ignore transient error
    }
  }, []);

  const clearXpEvent = useCallback(() => {
    setXpEvent(null);
  }, []);

  const reloadFromStorage = useCallback(() => {
    notifyClockUpdated();
    fetchAllStudentData();
  }, [fetchAllStudentData]);

  const value = useMemo(
    () => ({
      now,
      istParts,
      isLoadingData,
      dataError,
      isTimeSimulated: Boolean(competitionInfo?.is_time_simulated),
      currentDay: effectiveCurrentDay,
      currentCompDay: effectiveCurrentDay,
      windowState: effectiveWindowState,
      dailyWindowRemaining,
      nextUnlockRemaining,
      competitionRemaining,
      submissionsByDay,
      todayLoginCollected: Boolean(dashboard?.today_daily_login_recorded),
      activities,
      problems,
      todayProblem,
      calendarEntries,
      stats,
      publishedAnnouncements,
      achievements,
      leaderboard: leaderboardItems,
      currentRank: dashboard?.current_rank ?? null,
      totalParticipants: dashboard?.total_participants ?? leaderboardItems.length,
      xpEvent,
      activeUnlockedBadge: badgeModalQueue[0] || null,
      submitSolution,
      setDevTimePreset,
      dismissBadgeModal,
      clearXpEvent,
      reloadFromStorage,
      refreshData: fetchAllStudentData,
    }),
    [
      now,
      istParts,
      isLoadingData,
      dataError,
      effectiveCurrentDay,
      effectiveWindowState,
      dailyWindowRemaining,
      nextUnlockRemaining,
      competitionRemaining,
      submissionsByDay,
      dashboard,
      activities,
      problems,
      todayProblem,
      calendarEntries,
      stats,
      publishedAnnouncements,
      achievements,
      leaderboardItems,
      xpEvent,
      badgeModalQueue,
      submitSolution,
      setDevTimePreset,
      dismissBadgeModal,
      clearXpEvent,
      reloadFromStorage,
      fetchAllStudentData,
    ]
  );

  return <ChallengeContext.Provider value={value}>{children}</ChallengeContext.Provider>;
}

export function ChallengeProvider({ children }) {
  const { user } = useAuth();
  return (
    <ChallengeProviderInner key={user?.id || 'guest'} user={user}>
      {children}
    </ChallengeProviderInner>
  );
}

export function useChallenges() {
  const ctx = useContext(ChallengeContext);
  if (!ctx) throw new Error('useChallenges must be used inside ChallengeProvider');
  return ctx;
}
