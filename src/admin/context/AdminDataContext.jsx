import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { notifyClockUpdated, useCountdown } from '../../hooks/useCountdown';
import { apiRequest } from '../../services/apiClient';
import { SUBMISSION_STATUS } from '../../utils/calendarStatus';
import { setServerClockSync, setServerCompetitionDates } from '../../utils/dates';
import { getDifficultyPoints, normalizeScoringConfig, SCORING_CONFIG } from '../../utils/scoring';
import { useAdminAuth } from '../auth/AdminAuthContext';

const DEFAULT_COMPETITION_SETTINGS = {
  competitionName: 'Decade Dash',
  tagline: '30 Days. 30 Problems. Endless Progress.',
  startDate: '2026-12-01',
  endDate: '2026-12-30',
  conclusionDate: '2026-12-31',
  winnerAnnouncementPeriod: 'First week of January 2027 (Jan 4, 2027)',
  timezone: 'Asia/Kolkata',
  submissionWindowStart: '00:00',
  submissionWindowEnd: '23:59',
  registrationEnabled: true,
  eventStatus: 'active',
  allowAdminPointAdjustments: true,
  leaderboardFrozen: false,
  supportedLanguages: ['c', 'cpp', 'java', 'python3', 'javascript'],
};

const AdminDataContext = createContext(null);

function computeTotalDays(startDateStr, endDateStr) {
  if (!startDateStr || !endDateStr) return 30;
  const s = new Date(`${startDateStr}T00:00:00Z`);
  const e = new Date(`${endDateStr}T00:00:00Z`);
  if (Number.isNaN(s.getTime()) || Number.isNaN(e.getTime())) return 30;
  return Math.max(1, Math.round((e.getTime() - s.getTime()) / 86400000) + 1);
}

function mapSettingsDto(dto) {
  if (!dto) return DEFAULT_COMPETITION_SETTINGS;
  return {
    competitionName: dto.competition_name,
    tagline: dto.tagline,
    startDate: dto.start_date,
    endDate: dto.end_date,
    conclusionDate: dto.conclusion_date,
    totalDays: dto.total_days ?? computeTotalDays(dto.start_date, dto.end_date),
    winnerAnnouncementPeriod: dto.winner_announcement_period,
    timezone: dto.timezone || 'Asia/Kolkata',
    submissionWindowStart: dto.submission_window_start?.slice(0, 5) || '00:00',
    submissionWindowEnd: dto.submission_window_end?.slice(0, 5) || '23:59',
    registrationEnabled: Boolean(dto.registration_enabled),
    eventStatus: dto.event_status || 'active',
    allowAdminPointAdjustments: Boolean(dto.allow_admin_point_adjustments),
    leaderboardFrozen: Boolean(dto.leaderboard_frozen),
    supportedLanguages:
      Array.isArray(dto.supported_languages) && dto.supported_languages.length > 0
        ? dto.supported_languages
        : ['c', 'cpp', 'java', 'python3', 'javascript'],
  };
}

function mapScoringDto(dto) {
  if (!dto) return normalizeScoringConfig(SCORING_CONFIG);
  return normalizeScoringConfig({
    version: dto.version,
    easyPoints: dto.easy_points,
    mediumPoints: dto.medium_points,
    hardPoints: dto.hard_points,
    loginPoints: dto.login_points,
    completionBonus: dto.completion_bonus ?? 0,
    completionBonusEnabled: Boolean(dto.completion_bonus_enabled),
    streakMilestones: dto.streak_milestones || [],
    codingTimeBonusEnabled: dto.coding_time_bonus_enabled ?? true,
    codingTimeBonusTiers: dto.coding_time_bonus_tiers || [],
    timeBonusIntervals: [],
  });
}

function computeChallengeDateStr(startDateStr, dayNumber) {
  const base = startDateStr ? new Date(`${startDateStr}T00:00:00Z`) : new Date('2026-12-01T00:00:00Z');
  base.setUTCDate(base.getUTCDate() + (Number(dayNumber) - 1));
  return base.toISOString().slice(0, 10);
}

function mapChallengeDto(dto, currentCompDay, subsByDay, scoringCfg = SCORING_CONFIG) {
  const day = dto.day_number;
  let uiStatus = dto.schedule_status || 'scheduled';
  if (dto.schedule_status !== 'draft' && dto.schedule_status !== 'pool' && dto.schedule_status !== 'archived' && day != null) {
    if (day < currentCompDay) uiStatus = 'completed';
    else if (day === currentCompDay) uiStatus = 'published';
    else uiStatus = 'scheduled';
  }
  const daySubs = day != null ? subsByDay.get(day) || [] : [];
  return {
    id: dto.id,
    day,
    assigned: day != null,
    status: uiStatus,
    challengeDate: dto.challenge_date,
    title: dto.title,
    leetcodeNumber: dto.leetcode_number,
    slug: dto.slug,
    leetcodeUrl: dto.leetcode_url,
    difficulty: dto.difficulty,
    points: getDifficultyPoints(dto.difficulty, scoringCfg),
    topic: dto.topic,
    estimatedTime: dto.estimated_time,
    summary: dto.description,
    description: dto.description,
    hint: dto.hint,
    inputFormat: dto.input_format || '',
    outputFormat: dto.output_format || '',
    examples: Array.isArray(dto.examples) ? dto.examples : [],
    constraintsText: dto.constraints_text || '',
    supportedLanguages:
      Array.isArray(dto.supported_languages) && dto.supported_languages.length > 0
        ? dto.supported_languages
        : ['c', 'cpp', 'java', 'python3', 'javascript'],
    starterCode: dto.starter_code && typeof dto.starter_code === 'object' ? dto.starter_code : {},
    scheduleStatus:
      dto.schedule_status === 'draft'
        ? 'Draft'
        : dto.schedule_status === 'pool'
        ? 'Pool'
        : dto.schedule_status === 'archived'
        ? 'Archived'
        : 'Scheduled',
    scheduleStatusRaw: dto.schedule_status || 'scheduled',
    poolOrder: dto.pool_order ?? null,
    importBatchId: dto.import_batch_id ?? null,
    internalNotes: dto.internal_notes || '',
    submissionStats: {
      total: daySubs.length,
      pending: daySubs.filter((s) => s.status === SUBMISSION_STATUS.PENDING).length,
      accepted: daySubs.filter((s) => s.status === SUBMISSION_STATUS.ACCEPTED).length,
      rejected: daySubs.filter((s) => s.status === SUBMISSION_STATUS.REJECTED).length,
    },
  };
}

function buildFullSchedule(
  challengeItems,
  submissionItems,
  currentCompDay,
  startDateStr,
  totalDays = 30,
  scoringCfg = SCORING_CONFIG
) {
  const byDay = new Map(
    challengeItems
      .filter(
        (c) =>
          c.day_number != null &&
          c.schedule_status !== 'pool' &&
          c.schedule_status !== 'archived'
      )
      .map((c) => [c.day_number, c])
  );
  const subsByDay = new Map();
  for (const s of submissionItems) {
    const arr = subsByDay.get(s.day) || [];
    arr.push(s);
    subsByDay.set(s.day, arr);
  }
  const slots = [];
  const count = Math.max(1, Number(totalDays) || 30);
  for (let day = 1; day <= count; day += 1) {
    const existing = byDay.get(day);
    if (existing) {
      slots.push(mapChallengeDto(existing, currentCompDay, subsByDay, scoringCfg));
    } else {
      slots.push({
        id: null,
        day,
        assigned: false,
        status: 'unassigned',
        challengeDate: computeChallengeDateStr(startDateStr, day),
        title: '',
        leetcodeNumber: null,
        slug: '',
        leetcodeUrl: '',
        difficulty: 'Medium',
        points: getDifficultyPoints('Medium', scoringCfg),
        topic: '',
        estimatedTime: '25 min',
        summary: '',
        description: '',
        hint: '',
        inputFormat: '',
        outputFormat: '',
        examples: [],
        constraintsText: '',
        supportedLanguages: ['c', 'cpp', 'java', 'python3', 'javascript'],
        starterCode: {},
        scheduleStatus: 'Unassigned',
        internalNotes: '',
        submissionStats: { total: 0, pending: 0, accepted: 0, rejected: 0 },
      });
    }
  }
  return slots;
}

function mapSubmissionDto(dto) {
  const statusMap = {
    pending: SUBMISSION_STATUS.PENDING,
    accepted: SUBMISSION_STATUS.ACCEPTED,
    rejected: SUBMISSION_STATUS.REJECTED,
    superseded: SUBMISSION_STATUS.SUPERSEDED,
  };
  return {
    id: dto.id,
    day: dto.competition_day,
    challengeId: dto.challenge_id,
    problemTitle: dto.challenge_title,
    difficulty: dto.challenge_difficulty,
    studentId: dto.student_id,
    studentName: dto.student_name,
    regNo: dto.student_reg_no,
    department: dto.student_department,
    leetcodeUsername: dto.leetcode_username || '',
    submissionMode: dto.submission_mode || 'leetcode_url',
    verificationStatus: dto.verification_status || 'PENDING_REVIEW',
    programmingLanguage: dto.programming_language || null,
    sourceCode: dto.source_code || null,
    codingSessionId: dto.coding_session_id || null,
    activeSolvingSeconds: dto.active_solving_seconds ?? 0,
    exitModalSeconds: dto.exit_modal_seconds ?? 0,
    totalTimeSeconds:
      dto.total_time_seconds ??
      (dto.active_solving_seconds ?? 0) + (dto.exit_modal_seconds ?? 0),
    elapsedSecondsAtSubmit: dto.elapsed_seconds_at_submit ?? 0,
    exitCountAtSubmit: dto.exit_count_at_submit ?? 0,
    studentExitsUsed: dto.student_exits_used ?? 0,
    studentExitsRemaining: dto.student_exits_remaining ?? 3,
    sessionStartedAt: dto.session_started_at || null,
    sessionEndedAt: dto.session_ended_at || null,
    proctoringEvents: Array.isArray(dto.proctoring_events) ? dto.proctoring_events : [],
    challengeLeetcodeUrl: dto.challenge_leetcode_url || '',
    submissionUrl: dto.submission_url,
    status: statusMap[dto.status] || SUBMISSION_STATUS.PENDING,
    isLatest: Boolean(dto.is_latest ?? true),
    supersededById: dto.superseded_by_id || null,
    versionCount: dto.version_count ?? 1,
    attemptNumber: dto.attempt_number,
    submittedAt: dto.submitted_at,
    submittedAtIst: dto.submitted_at_ist,
    reviewedAt: dto.reviewed_at,
    reviewedBy: dto.reviewed_by_admin_name || null,
    rejectionReason: dto.rejection_reason || null,
    reviewerNote: dto.reviewer_note || null,
    withinWindow: Boolean(dto.within_window),
    awardedDifficultyPoints: dto.awarded_difficulty_points ?? 0,
    awardedTimeBonus: dto.awarded_time_bonus ?? 0,
    pointsEarned:
      (dto.awarded_difficulty_points ?? 0) + (dto.awarded_time_bonus ?? 0),
    expectedDifficultyPoints:
      dto.expected_difficulty_points ?? dto.awarded_difficulty_points ?? 0,
    expectedTimeBonus: dto.expected_time_bonus ?? dto.awarded_time_bonus ?? 0,
    expectedSolveTotal:
      dto.expected_solve_total ??
      (dto.expected_difficulty_points ?? dto.awarded_difficulty_points ?? 0) +
        (dto.expected_time_bonus ?? dto.awarded_time_bonus ?? 0),
  };
}

function mapLeaderboardStudentDto(dto, studentInfo = null, subStats = null) {
  const acceptedCount = subStats?.accepted ?? studentInfo?.accepted_challenges_count ?? dto.solved_count ?? 0;
  const pendingCount = subStats?.pending ?? 0;
  const missedCount = subStats?.missed ?? 0;
  return {
    id: dto.student_id,
    rank: dto.rank,
    name: dto.name,
    email: studentInfo?.email || '',
    regNo: dto.reg_no,
    college: studentInfo?.college || dto.college || 'SVCE',
    department: dto.department,
    year: dto.year,
    leetcodeUsername: dto.leetcode_username || '',
    avatarColor: dto.avatar_color || '#7357E8',
    accountStatus: studentInfo?.account_status || dto.account_status || 'active',
    registeredAt: studentInfo?.created_at || null,
    lastLoginAt: studentInfo?.last_login_at || null,
    points: dto.total_points,
    difficultyPoints: dto.difficulty_points,
    loginPoints: dto.daily_login_points,
    timeBonusPoints: dto.time_bonus_points,
    streakBonus: dto.streak_bonus_points,
    completionBonus: dto.completion_bonus_points,
    manualAdjustmentPoints: dto.adjustment_points,
    solvedCount: dto.solved_count,
    acceptedCount,
    pendingCount,
    missedCount,
    currentStreak: dto.current_streak,
    longestStreak: dto.longest_streak,
    earliestAcceptedAt: dto.earliest_accepted_at,
  };
}

function mapAdjustmentDto(dto) {
  return {
    id: dto.id,
    studentId: dto.student_id,
    studentName: dto.student_name,
    regNo: dto.student_reg_no,
    adminId: dto.admin_id,
    adminName: dto.admin_name,
    amount: dto.amount,
    previousPoints: dto.previous_points,
    newPoints: dto.new_points,
    reason: dto.reason,
    note: dto.note,
    timestamp: dto.created_at,
  };
}

function mapAnnouncementDto(dto) {
  return {
    id: dto.id,
    title: dto.title,
    message: dto.message,
    type: dto.type,
    status: dto.status,
    scheduledFor: dto.scheduled_for,
    publishedAt: dto.published_at,
    archivedAt: dto.archived_at,
    createdAt: dto.created_at,
  };
}

function mapAuditLogDto(dto) {
  return {
    id: dto.id,
    adminId: dto.admin_id,
    adminName: dto.admin_name,
    adminRole: dto.admin_role,
    action: dto.action,
    module: dto.module,
    affectedRecord: dto.affected_record,
    description: dto.description,
    reason: dto.reason,
    timestamp: dto.created_at,
  };
}

export function AdminDataProvider({ children }) {
  const { adminUser } = useAdminAuth();
  const {
    now,
    currentCompDay,
    windowState,
    dailyWindowRemaining,
    competitionCountdown,
    competitionRemaining,
  } = useCountdown();

  const [settings, setSettings] = useState(DEFAULT_COMPETITION_SETTINGS);
  const [scoringConfig, setScoringConfig] = useState(SCORING_CONFIG);
  const [schedule, setSchedule] = useState([]);
  const [poolChallenges, setPoolChallenges] = useState([]);
  const [importHistory, setImportHistory] = useState([]);
  const [submissions, setSubmissions] = useState([]);
  const [students, setStudents] = useState([]);
  const [adjustments, setAdjustments] = useState([]);
  const [announcements, setAnnouncements] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [dashboardSummary, setDashboardSummary] = useState(null);
  const [isLoadingData, setIsLoadingData] = useState(true);
  const [hasLoadedOnce, setHasLoadedOnce] = useState(false);
  const [failedSlices, setFailedSlices] = useState([]);
  const [dataError, setDataError] = useState(null);
  const requestSeqRef = useRef(0);

  const fetchAllAdminData = useCallback(async () => {
    if (!adminUser) {
      setIsLoadingData(false);
      setFailedSlices([]);
      setDataError(null);
      return { ok: false };
    }

    const reqId = ++requestSeqRef.current;
    setIsLoadingData(true);
    setDataError(null);

    const sliceSpecs = [
      { key: 'settings', label: 'Competition Settings', req: apiRequest('/admin/settings', { scope: 'admin' }) },
      { key: 'scoring', label: 'Scoring Config', req: apiRequest('/admin/scoring-config', { scope: 'admin' }) },
      { key: 'challenges', label: 'Problem Schedule', req: apiRequest('/admin/challenges?page=1&page_size=366', { scope: 'admin' }) },
      { key: 'pool', label: 'Problem Pool', req: apiRequest('/admin/challenges/pool', { scope: 'admin' }) },
      { key: 'importHistory', label: 'Import History', req: apiRequest('/admin/challenges/import-history', { scope: 'admin' }) },
      { key: 'submissions', label: 'Submissions', req: apiRequest('/admin/submissions?page=1&page_size=100', { scope: 'admin' }) },
      { key: 'leaderboard', label: 'Leaderboard', req: apiRequest('/admin/leaderboard?page=1&page_size=100', { scope: 'admin' }) },
      { key: 'students', label: 'Students', req: apiRequest('/admin/students?page=1&page_size=100', { scope: 'admin' }) },
      { key: 'adjustments', label: 'Point Adjustments', req: apiRequest('/admin/point-adjustments?page=1&page_size=100', { scope: 'admin' }) },
      { key: 'announcements', label: 'Announcements', req: apiRequest('/admin/announcements?page=1&page_size=50', { scope: 'admin' }) },
      { key: 'auditLogs', label: 'Audit Logs', req: apiRequest('/admin/audit-logs?page=1&page_size=100', { scope: 'admin' }) },
      { key: 'dashboard', label: 'Dashboard Overview', req: apiRequest('/admin/dashboard', { scope: 'admin' }) },
    ];

    const settled = await Promise.allSettled(sliceSpecs.map((s) => s.req));
    if (reqId !== requestSeqRef.current) {
      return { ok: false, stale: true };
    }

    const byKey = new Map();
    const errors = [];
    const failedKeys = [];
    settled.forEach((result, idx) => {
      const spec = sliceSpecs[idx];
      if (result.status === 'fulfilled') {
        byKey.set(spec.key, result.value);
      } else {
        failedKeys.push(spec.key);
        const msg = result.reason?.message || 'Request failed.';
        errors.push(`${spec.label}: ${msg}`);
      }
    });

    const settingsRes = byKey.get('settings');
    const scoringRes = byKey.get('scoring');
    const challengesRes = byKey.get('challenges');
    const poolRes = byKey.get('pool');
    const importHistRes = byKey.get('importHistory');
    const subsRes = byKey.get('submissions');
    const lbRes = byKey.get('leaderboard');
    const studentsRes = byKey.get('students');
    const adjRes = byKey.get('adjustments');
    const annRes = byKey.get('announcements');
    const logsRes = byKey.get('auditLogs');
    const dashRes = byKey.get('dashboard');

    const mappedSettings = settingsRes?.data
      ? mapSettingsDto(settingsRes.data)
      : settings;
    if (settingsRes?.data) {
      setSettings(mappedSettings);
      setServerCompetitionDates({
        startDate: mappedSettings.startDate,
        endDate: mappedSettings.endDate,
        conclusionDate: mappedSettings.conclusionDate,
      });
      notifyClockUpdated();
    }

    const mappedScoring = scoringRes?.data ? mapScoringDto(scoringRes.data) : scoringConfig;
    if (scoringRes?.data) {
      setScoringConfig(mappedScoring);
    }

    const mappedSubs = subsRes?.data?.items
      ? subsRes.data.items.map(mapSubmissionDto)
      : submissions;
    if (subsRes?.data?.items) {
      setSubmissions(mappedSubs);
    }

    if (dashRes?.data) {
      setDashboardSummary(dashRes.data);
      if (dashRes.data.server_time_ist) {
        setServerClockSync(dashRes.data.server_time_ist);
        notifyClockUpdated();
      }
    } else if (failedKeys.includes('dashboard')) {
      setDashboardSummary(null);
    }

    const effDay = dashRes?.data?.current_day ?? currentCompDay;
    const effTotalDays =
      dashRes?.data?.total_days ??
      mappedSettings.totalDays ??
      computeTotalDays(mappedSettings.startDate, mappedSettings.endDate);

    const subsByDayMap = new Map();
    for (const s of mappedSubs) {
      const arr = subsByDayMap.get(s.day) || [];
      arr.push(s);
      subsByDayMap.set(s.day, arr);
    }

    if (challengesRes?.data?.items) {
      setSchedule(
        buildFullSchedule(
          challengesRes.data.items,
          mappedSubs,
          effDay,
          mappedSettings.startDate,
          effTotalDays,
          mappedScoring
        )
      );
    }

    if (Array.isArray(poolRes?.data)) {
      setPoolChallenges(
        poolRes.data.map((dto) => mapChallengeDto(dto, effDay, subsByDayMap, mappedScoring))
      );
    }
    if (Array.isArray(importHistRes?.data)) {
      setImportHistory(importHistRes.data);
    }

    if (lbRes?.data?.items) {
      const stuInfoById = new Map(
        (studentsRes?.data?.items || []).map((s) => [s.id, s])
      );
      const subStatsByStu = new Map();
      const elapsedDays = Math.min(Math.max(effDay || 0, 0), effTotalDays);
      for (const sub of mappedSubs) {
        const cur = subStatsByStu.get(sub.studentId) || { accepted: 0, pending: 0, rejected: 0 };
        if (sub.status === SUBMISSION_STATUS.ACCEPTED) cur.accepted += 1;
        else if (sub.status === SUBMISSION_STATUS.PENDING) cur.pending += 1;
        else if (sub.status === SUBMISSION_STATUS.REJECTED) cur.rejected += 1;
        subStatsByStu.set(sub.studentId, cur);
      }
      setStudents(
        lbRes.data.items.map((dto) => {
          const counts = subStatsByStu.get(dto.student_id) || { accepted: 0, pending: 0, rejected: 0 };
          const missed = Math.max(0, elapsedDays - counts.accepted - counts.pending);
          return mapLeaderboardStudentDto(dto, stuInfoById.get(dto.student_id) || null, {
            ...counts,
            missed,
          });
        })
      );
    }

    if (adjRes?.data?.items) setAdjustments(adjRes.data.items.map(mapAdjustmentDto));
    if (annRes?.data?.items) setAnnouncements(annRes.data.items.map(mapAnnouncementDto));
    if (logsRes?.data?.items) setAuditLogs(logsRes.data.items.map(mapAuditLogDto));

    setFailedSlices(failedKeys);
    if (errors.length > 0) {
      setDataError(errors.join(' | '));
    } else {
      setDataError(null);
    }

    setHasLoadedOnce(true);
    setIsLoadingData(false);
    return { ok: errors.length === 0, failedSlices: failedKeys };
  }, [adminUser]);

  useEffect(() => {
    fetchAllAdminData();
  }, [fetchAllAdminData]);

  useEffect(() => {
    if (!adminUser) return undefined;
    let lastSyncAt = 0;
    const syncOnFocus = () => {
      if (document.visibilityState && document.visibilityState !== 'visible') return;
      const ts = Date.now();
      if (ts - lastSyncAt < 3000) return;
      lastSyncAt = ts;
      fetchAllAdminData();
    };
    window.addEventListener('focus', syncOnFocus);
    document.addEventListener('visibilitychange', syncOnFocus);
    return () => {
      window.removeEventListener('focus', syncOnFocus);
      document.removeEventListener('visibilitychange', syncOnFocus);
    };
  }, [adminUser, fetchAllAdminData]);

  const actions = useMemo(
    () => ({
      refresh: fetchAllAdminData,
      createProblem: async (payload) => {
        try {
          const saveToPool = Boolean(payload.saveToPool);
          const hasDay = !saveToPool && payload.day !== undefined && payload.day !== null && payload.day !== '';
          const dayNum = hasDay ? Number(payload.day) : null;
          const res = await apiRequest('/admin/challenges', {
            scope: 'admin',
            method: 'POST',
            body: {
              day_number: dayNum,
              challenge_date: hasDay
                ? payload.challengeDate || computeChallengeDateStr(settings.startDate, dayNum)
                : null,
              save_to_pool: saveToPool,
              title: payload.title,
              leetcode_number:
                payload.leetcodeNumber !== undefined && payload.leetcodeNumber !== ''
                  ? Number(payload.leetcodeNumber)
                  : undefined,
              leetcode_url: payload.leetcodeUrl || undefined,
              difficulty: payload.difficulty,
              topic: payload.topic,
              estimated_time: payload.estimatedTime || '25 min',
              description: payload.summary || payload.description,
              hint: payload.hint || 'Analyze constraints and edge cases carefully.',
              input_format: payload.inputFormat || '',
              output_format: payload.outputFormat || '',
              examples: Array.isArray(payload.examples) ? payload.examples : [],
              constraints_text: payload.constraintsText || '',
              supported_languages:
                Array.isArray(payload.supportedLanguages) && payload.supportedLanguages.length > 0
                  ? payload.supportedLanguages
                  : undefined,
              starter_code:
                payload.starterCode && typeof payload.starterCode === 'object'
                  ? payload.starterCode
                  : undefined,
              schedule_status: saveToPool
                ? 'pool'
                : String(payload.scheduleStatus).toLowerCase() === 'draft'
                ? 'draft'
                : 'scheduled',
              internal_notes: payload.internalNotes || '',
            },
          });
          await fetchAllAdminData();
          return { ok: true, challenge: res?.data || null };
        } catch (err) {
          return { ok: false, error: err?.message || 'Could not create challenge.' };
        }
      },
      replaceUpcomingDayChallenge: async (day, payload) => {
        const dayNum = Number(day);
        try {
          const res = await apiRequest(`/admin/challenges/days/${dayNum}/replace`, {
            scope: 'admin',
            method: 'POST',
            body: {
              pool_challenge_id: payload.sourceChallengeId || payload.poolChallengeId || undefined,
              reason: payload.reason || undefined,
              title: payload.sourceChallengeId || payload.poolChallengeId ? undefined : payload.title,
              leetcode_url:
                payload.sourceChallengeId || payload.poolChallengeId
                  ? undefined
                  : payload.leetcodeUrl || undefined,
              difficulty:
                payload.sourceChallengeId || payload.poolChallengeId ? undefined : payload.difficulty,
              topic: payload.sourceChallengeId || payload.poolChallengeId ? undefined : payload.topic,
              estimated_time:
                payload.sourceChallengeId || payload.poolChallengeId
                  ? undefined
                  : payload.estimatedTime || '25 min',
              description:
                payload.sourceChallengeId || payload.poolChallengeId
                  ? undefined
                  : payload.summary || payload.description,
              hint: payload.sourceChallengeId || payload.poolChallengeId ? undefined : payload.hint,
              input_format:
                payload.sourceChallengeId || payload.poolChallengeId
                  ? undefined
                  : payload.inputFormat,
              output_format:
                payload.sourceChallengeId || payload.poolChallengeId
                  ? undefined
                  : payload.outputFormat,
              examples:
                payload.sourceChallengeId || payload.poolChallengeId ? undefined : payload.examples,
              constraints_text:
                payload.sourceChallengeId || payload.poolChallengeId
                  ? undefined
                  : payload.constraintsText,
              supported_languages:
                payload.sourceChallengeId || payload.poolChallengeId
                  ? undefined
                  : payload.supportedLanguages,
              starter_code:
                payload.sourceChallengeId || payload.poolChallengeId
                  ? undefined
                  : payload.starterCode,
              internal_notes: payload.internalNotes || undefined,
              confirm_replace: true,
            },
          });
          await fetchAllAdminData();
          return { ok: true, challenge: res?.data || null };
        } catch (err) {
          return { ok: false, error: err?.message || 'Could not replace upcoming challenge.' };
        }
      },
      editProblem: async (day, payload) => {
        const target = schedule.find((c) => c.day === Number(day));
        if (!target?.id) return { ok: false, error: 'Challenge not found.' };
        try {
          await apiRequest(`/admin/challenges/${target.id}`, {
            scope: 'admin',
            method: 'PATCH',
            body: {
              title: payload.title,
              leetcode_number:
                payload.leetcodeNumber !== undefined ? Number(payload.leetcodeNumber) : undefined,
              leetcode_url: payload.leetcodeUrl || undefined,
              difficulty: payload.difficulty,
              topic: payload.topic,
              estimated_time: payload.estimatedTime,
              description: payload.summary ?? payload.description,
              hint: payload.hint,
              input_format: payload.inputFormat,
              output_format: payload.outputFormat,
              examples: payload.examples,
              constraints_text: payload.constraintsText,
              supported_languages: payload.supportedLanguages,
              starter_code: payload.starterCode,
              schedule_status: payload.scheduleStatus
                ? String(payload.scheduleStatus).toLowerCase() === 'draft'
                  ? 'draft'
                  : 'scheduled'
                : undefined,
              internal_notes: payload.internalNotes,
            },
          });
          await fetchAllAdminData();
          return { ok: true };
        } catch (err) {
          return { ok: false, error: err?.message || 'Could not update challenge.' };
        }
      },
      deleteProblem: async (day) => {
        const target = schedule.find((c) => c.day === Number(day));
        if (!target?.id) return { ok: false, error: 'Challenge not found.' };
        try {
          await apiRequest(`/admin/challenges/${target.id}`, {
            scope: 'admin',
            method: 'DELETE',
          });
          await fetchAllAdminData();
          return { ok: true };
        } catch (err) {
          return { ok: false, error: err?.message || 'Could not delete challenge.' };
        }
      },
      downloadExcelTemplate: async () => {
        try {
          const blob = await apiRequest('/admin/challenges/excel-template', {
            scope: 'admin',
            responseType: 'blob',
          });
          const url = window.URL.createObjectURL(blob);
          const a = document.createElement('a');
          a.href = url;
          a.download = 'decade_dash_problems_template.xlsx';
          document.body.appendChild(a);
          a.click();
          a.remove();
          window.URL.revokeObjectURL(url);
          return { ok: true };
        } catch (err) {
          return { ok: false, error: err?.message || 'Could not download Excel template.' };
        }
      },
      previewExcelBulkUpload: async (file) => {
        try {
          const formData = new FormData();
          formData.append('file', file);
          const res = await apiRequest('/admin/challenges/bulk-upload/preview', {
            scope: 'admin',
            method: 'POST',
            body: formData,
          });
          return { ok: true, preview: res?.data };
        } catch (err) {
          return { ok: false, error: err?.message || 'Could not preview Excel upload.' };
        }
      },
      commitExcelBulkUpload: async (
        file,
        { conflictMode = 'cancel', skipInvalidRows = false } = {}
      ) => {
        try {
          const formData = new FormData();
          formData.append('file', file);
          formData.append('conflict_mode', conflictMode);
          formData.append('skip_invalid_rows', String(Boolean(skipInvalidRows)));
          const res = await apiRequest('/admin/challenges/bulk-upload/commit', {
            scope: 'admin',
            method: 'POST',
            body: formData,
          });
          await fetchAllAdminData();
          return { ok: true, result: res?.data };
        } catch (err) {
          return { ok: false, error: err?.message || 'Could not import Excel challenges.' };
        }
      },
      fetchAdminSubmissionDetail: async (submissionId) => {
        try {
          const res = await apiRequest(`/admin/submissions/${submissionId}`, {
            scope: 'admin',
          });
          return { ok: true, submission: mapSubmissionDto(res?.data) };
        } catch (err) {
          return { ok: false, error: err?.message || 'Could not load submission detail.' };
        }
      },
      fetchAdminSubmissionHistory: async (submissionId) => {
        try {
          const res = await apiRequest(`/admin/submissions/${submissionId}/history`, {
            scope: 'admin',
          });
          const items = Array.isArray(res?.data) ? res.data.map(mapSubmissionDto) : [];
          return { ok: true, history: items };
        } catch (err) {
          return { ok: false, error: err?.message || 'Could not load submission version history.' };
        }
      },
      truncateProblems: async (operationKey, confirmationPhrase) => {
        const endpoint =
          operationKey === 'future_problems'
            ? '/admin/challenges/truncate/future'
            : '/admin/challenges/truncate/all';
        try {
          const res = await apiRequest(endpoint, {
            scope: 'admin',
            method: 'POST',
            body: {
              confirmation_phrase: confirmationPhrase,
              confirm_execute: true,
            },
          });
          await fetchAllAdminData();
          return { ok: true, result: res?.data };
        } catch (err) {
          return { ok: false, error: err?.message || 'Could not truncate problems.' };
        }
      },
      reviewSubmission: async (submission, payload) => {
        try {
          const isAccept =
            String(payload.decision).toLowerCase() === 'accepted' ||
            payload.decision === SUBMISSION_STATUS.ACCEPTED;
          if (isAccept) {
            const isOverride = Boolean(payload.overrideOutOfWindow ?? payload.override);
            const acceptBody = isOverride
              ? {
                  confirm_out_of_window_override: true,
                  override_reason: payload.overrideReason || payload.reviewerNote || undefined,
                  reviewer_note: payload.reviewerNote || undefined,
                }
              : {
                  reviewer_note: payload.reviewerNote || undefined,
                };
            await apiRequest(`/admin/submissions/${submission.id}/accept`, {
              scope: 'admin',
              method: 'POST',
              body: acceptBody,
            });
          } else {
            await apiRequest(`/admin/submissions/${submission.id}/reject`, {
              scope: 'admin',
              method: 'POST',
              body: {
                rejection_reason: payload.rejectionReason || payload.reason,
                reviewer_note: payload.reviewerNote || undefined,
              },
            });
          }
          await fetchAllAdminData();
          return { ok: true };
        } catch (err) {
          return { ok: false, error: err?.message || 'Could not review submission.' };
        }
      },
      undoAcceptSubmission: async (submissionId) => {
        try {
          const res = await apiRequest(`/admin/submissions/${submissionId}/undo-accept`, {
            scope: 'admin',
            method: 'POST',
          });
          await fetchAllAdminData();
          return { ok: true, data: res?.data ? mapSubmissionDto(res.data) : null };
        } catch (err) {
          return { ok: false, error: err?.message || 'Could not undo acceptance.' };
        }
      },
      toggleStudentStatus: async (student, nextStatus, reason) => {
        try {
          const action = nextStatus === 'suspended' ? 'suspend' : 'reactivate';
          await apiRequest(`/admin/students/${student.id}/${action}`, {
            scope: 'admin',
            method: 'POST',
            body: { reason },
          });
          await fetchAllAdminData();
          return { ok: true };
        } catch (err) {
          return { ok: false, error: err?.message || 'Could not update student status.' };
        }
      },
      previewScoringRecalculation: async () => {
        try {
          const res = await apiRequest('/admin/scoring-config/recalculate/preview', {
            scope: 'admin',
            method: 'POST',
          });
          return { ok: true, preview: res?.data };
        } catch (err) {
          return { ok: false, error: err?.message || 'Could not preview scoring recalculation.' };
        }
      },
      updateScoring: async (nextConfig, applyMode = 'future', reason = '') => {
        try {
          const cleanMilestones = (nextConfig.streakMilestones || []).map((m) => ({
            days: Number(m.days),
            bonus: Number(m.bonus),
            label: m.label || `${m.days}-day streak milestone`,
          }));
          const cleanTiers = (nextConfig.codingTimeBonusTiers || []).map((tier, idx) => ({
            id: tier.id || `tier-${idx + 1}`,
            min_seconds: Number(tier.min_seconds ?? 0),
            max_seconds:
              tier.max_seconds === '' || tier.max_seconds === null || tier.max_seconds === undefined
                ? null
                : Number(tier.max_seconds),
            bonus: Number(tier.bonus ?? 0),
            label: tier.label || undefined,
          }));
          const created = await apiRequest('/admin/scoring-config', {
            scope: 'admin',
            method: 'POST',
            body: {
              easy_points: Number(nextConfig.easyPoints),
              medium_points: Number(nextConfig.mediumPoints),
              hard_points: Number(nextConfig.hardPoints),
              login_points: Number(nextConfig.loginPoints),
              completion_bonus: Number(nextConfig.completionBonus ?? 0),
              completion_bonus_enabled: Boolean(nextConfig.completionBonusEnabled),
              streak_milestones: cleanMilestones,
              coding_time_bonus_enabled: Boolean(nextConfig.codingTimeBonusEnabled),
              coding_time_bonus_tiers: cleanTiers,
              time_bonus_intervals: [],
            },
          });
          const version = created?.data?.version;
          if (version) {
            await apiRequest(`/admin/scoring-config/${version}/activate`, {
              scope: 'admin',
              method: 'POST',
            });
          }
          if (applyMode === 'recalculate') {
            await apiRequest('/admin/scoring-config/recalculate', {
              scope: 'admin',
              method: 'POST',
              body: {
                confirm: true,
                reason: reason || `Recalculated existing submissions under scoring v${version}.`,
              },
            });
          }
          await fetchAllAdminData();
          return { ok: true, config: nextConfig };
        } catch (err) {
          return { ok: false, error: err?.message || 'Could not update scoring configuration.' };
        }
      },
      adjustPoints: async (payload) => {
        try {
          const res = await apiRequest('/admin/point-adjustments', {
            scope: 'admin',
            method: 'POST',
            body: {
              student_id: payload.studentId || payload.student?.id,
              amount: Number(payload.amount),
              reason: payload.reason,
              note: payload.note || undefined,
              idempotency_key: `adj-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
            },
          });
          await fetchAllAdminData();
          return {
            ok: true,
            adjustment: {
              previousPoints: res?.data?.previous_points ?? 0,
              newPoints: res?.data?.new_points ?? 0,
            },
          };
        } catch (err) {
          return { ok: false, error: err?.message || 'Could not apply point adjustment.' };
        }
      },
      saveAnnouncement: async (payload) => {
        try {
          let annId = payload.id;
          if (annId && !String(annId).startsWith('new-')) {
            await apiRequest(`/admin/announcements/${annId}`, {
              scope: 'admin',
              method: 'PATCH',
              body: {
                title: payload.title,
                message: payload.message,
                type: payload.type,
              },
            });
          } else {
            const created = await apiRequest('/admin/announcements', {
              scope: 'admin',
              method: 'POST',
              body: {
                title: payload.title,
                message: payload.message,
                type: payload.type || 'Competition Update',
              },
            });
            annId = created?.data?.id;
          }
          if (payload.status === 'published' && annId) {
            await apiRequest(`/admin/announcements/${annId}/publish`, {
              scope: 'admin',
              method: 'POST',
            });
          } else if (payload.status === 'archived' && annId) {
            await apiRequest(`/admin/announcements/${annId}/archive`, {
              scope: 'admin',
              method: 'POST',
            });
          }
          await fetchAllAdminData();
          return { ok: true };
        } catch (err) {
          return { ok: false, error: err?.message || 'Could not save announcement.' };
        }
      },
      deleteAnnouncement: async (id) => {
        try {
          await apiRequest(`/admin/announcements/${id}`, {
            scope: 'admin',
            method: 'DELETE',
          });
          await fetchAllAdminData();
          return { ok: true };
        } catch (err) {
          return { ok: false, error: err?.message || 'Could not delete announcement.' };
        }
      },
      previewDateChange: async (startDate, endDate) => {
        try {
          const res = await apiRequest('/admin/settings/preview-date-change', {
            scope: 'admin',
            method: 'POST',
            body: { start_date: startDate, end_date: endDate },
          });
          return { ok: true, preview: res?.data };
        } catch (err) {
          return { ok: false, error: err?.message || 'Could not preview date change.' };
        }
      },
      updateSettings: async (patch, summaryNote) => {
        try {
          const res = await apiRequest('/admin/settings', {
            scope: 'admin',
            method: 'PATCH',
            body: {
              start_date: patch.startDate,
              end_date: patch.endDate,
              conclusion_date: patch.confirmDateChange ? undefined : patch.conclusionDate,
              winner_announcement_period: patch.winnerAnnouncementPeriod,
              registration_enabled: patch.registrationEnabled,
              event_status: patch.eventStatus,
              allow_admin_point_adjustments: patch.allowAdminPointAdjustments,
              leaderboard_frozen: patch.leaderboardFrozen,
              supported_languages: patch.supportedLanguages,
              confirm_date_change: Boolean(patch.confirmDateChange),
              reason: summaryNote || patch.reason || undefined,
            },
          });
          const mapped = mapSettingsDto(res?.data);
          setSettings(mapped);
          setServerCompetitionDates({
            startDate: mapped.startDate,
            endDate: mapped.endDate,
            conclusionDate: mapped.conclusionDate,
          });
          notifyClockUpdated();
          await fetchAllAdminData();
          return { ok: true, settings: mapped };
        } catch (err) {
          return { ok: false, error: err?.message || 'Could not update competition settings.' };
        }
      },
      freezeLeaderboard: async (pendingCount) => {
        try {
          await apiRequest('/admin/leaderboard/freeze', {
            scope: 'admin',
            method: 'POST',
            body: {
              confirm_with_pending: pendingCount > 0,
              reason: 'Final leaderboard frozen by Super Admin.',
            },
          });
          await fetchAllAdminData();
          return { ok: true };
        } catch (err) {
          return { ok: false, error: err?.message || 'Could not freeze leaderboard.' };
        }
      },
      executeDatabaseCleanup: async (operationKey, confirmationPhrase) => {
        const endpointMap = {
          submissions_and_communications: '/admin/settings/cleanup/submissions-and-communications',
          all_student_data: '/admin/settings/cleanup/all-student-data',
          reset_all_event_data: '/admin/settings/cleanup/reset-all-event-data',
        };
        const endpoint = endpointMap[operationKey];
        if (!endpoint) {
          return { ok: false, error: 'Unsupported cleanup operation.' };
        }
        try {
          const res = await apiRequest(endpoint, {
            scope: 'admin',
            method: 'POST',
            body: {
              confirmation_phrase: confirmationPhrase,
            },
          });
          await fetchAllAdminData();
          return { ok: true, result: res?.data };
        } catch (err) {
          return { ok: false, error: err?.message || 'Database cleanup failed.' };
        }
      },
    }),
    [schedule, settings.startDate, fetchAllAdminData]
  );

  const effectiveCompDay = dashboardSummary?.current_day ?? currentCompDay;
  const backendTotalDays =
    dashboardSummary?.total_days ?? (hasLoadedOnce ? settings.totalDays : null);
  const effectiveTotalDays =
    backendTotalDays ??
    settings.totalDays ??
    computeTotalDays(settings.startDate, settings.endDate);

  useEffect(() => {
    const n = Number(backendTotalDays);
    if (!Number.isFinite(n) || n < 1) return;
    const brand = settings.competitionName || 'Decade Dash';
    document.title = `${brand} — ${n} ${n === 1 ? 'Day' : 'Days'}. ${n} ${n === 1 ? 'Problem' : 'Problems'}.`;
  }, [backendTotalDays, settings.competitionName]);
  const effectiveWindowState = useMemo(() => {
    if (dashboardSummary?.competition_status === 'upcoming') return 'pre_season';
    if (dashboardSummary?.competition_status === 'completed') return 'finale';
    if (dashboardSummary?.competition_status === 'active') return 'open';
    return windowState;
  }, [dashboardSummary, windowState]);

  const value = useMemo(
    () => ({
      now,
      currentCompDay: effectiveCompDay,
      totalDays: effectiveTotalDays,
      windowState: effectiveWindowState,
      isTimeSimulated: Boolean(dashboardSummary?.is_time_simulated),
      dailyWindowRemaining,
      competitionCountdown,
      competitionRemaining,
      settings,
      scoringConfig,
      schedule,
      poolChallenges,
      importHistory,
      submissions,
      students,
      adjustments,
      announcements,
      auditLogs,
      dashboardSummary,
      isLoadingData,
      hasLoadedOnce,
      failedSlices,
      dataError,
      ...actions,
    }),
    [
      now,
      effectiveCompDay,
      effectiveTotalDays,
      effectiveWindowState,
      dailyWindowRemaining,
      competitionCountdown,
      competitionRemaining,
      settings,
      scoringConfig,
      schedule,
      poolChallenges,
      importHistory,
      submissions,
      students,
      adjustments,
      announcements,
      auditLogs,
      dashboardSummary,
      isLoadingData,
      hasLoadedOnce,
      failedSlices,
      dataError,
      actions,
    ]
  );

  return <AdminDataContext.Provider value={value}>{children}</AdminDataContext.Provider>;
}

export function useAdminData() {
  const ctx = useContext(AdminDataContext);
  if (!ctx) throw new Error('useAdminData must be used inside AdminDataProvider');
  return ctx;
}
