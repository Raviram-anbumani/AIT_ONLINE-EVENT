import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { notifyClockUpdated, useCountdown } from '../../hooks/useCountdown';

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
};
import { apiRequest } from '../../services/apiClient';
import { SUBMISSION_STATUS } from '../../utils/calendarStatus';
import { setDevSimulatedTimeOverride, setServerClockSync } from '../../utils/dates';
import { getDifficultyPoints, SCORING_CONFIG } from '../../utils/scoring';
import { useAdminAuth } from '../auth/AdminAuthContext';

const AdminDataContext = createContext(null);

function mapSettingsDto(dto) {
  if (!dto) return DEFAULT_COMPETITION_SETTINGS;
  return {
    competitionName: dto.competition_name,
    tagline: dto.tagline,
    startDate: dto.start_date,
    endDate: dto.end_date,
    conclusionDate: dto.conclusion_date,
    winnerAnnouncementPeriod: dto.winner_announcement_period,
    timezone: dto.timezone || 'Asia/Kolkata',
    submissionWindowStart: dto.submission_window_start?.slice(0, 5) || '00:00',
    submissionWindowEnd: dto.submission_window_end?.slice(0, 5) || '23:59',
    registrationEnabled: Boolean(dto.registration_enabled),
    eventStatus: dto.event_status || 'active',
    allowAdminPointAdjustments: Boolean(dto.allow_admin_point_adjustments),
    leaderboardFrozen: Boolean(dto.leaderboard_frozen),
  };
}

function mapScoringDto(dto) {
  if (!dto) return SCORING_CONFIG;
  return {
    version: dto.version,
    easyPoints: dto.easy_points,
    mediumPoints: dto.medium_points,
    hardPoints: dto.hard_points,
    loginPoints: dto.login_points,
    completionBonus: dto.completion_bonus,
    completionBonusEnabled: Boolean(dto.completion_bonus_enabled),
    streakMilestones: dto.streak_milestones || [],
    timeBonusIntervals: dto.time_bonus_intervals || [],
  };
}

function computeChallengeDateStr(startDateStr, dayNumber) {
  const base = startDateStr ? new Date(`${startDateStr}T00:00:00Z`) : new Date('2026-12-01T00:00:00Z');
  base.setUTCDate(base.getUTCDate() + (Number(dayNumber) - 1));
  return base.toISOString().slice(0, 10);
}

function mapChallengeDto(dto, currentCompDay, subsByDay) {
  const day = dto.day_number;
  let uiStatus = dto.schedule_status === 'draft' ? 'draft' : 'scheduled';
  if (dto.schedule_status !== 'draft') {
    if (day < currentCompDay) uiStatus = 'completed';
    else if (day === currentCompDay) uiStatus = 'published';
    else uiStatus = 'scheduled';
  }
  const daySubs = subsByDay.get(day) || [];
  return {
    id: dto.id,
    day,
    assigned: true,
    status: uiStatus,
    challengeDate: dto.challenge_date,
    title: dto.title,
    leetcodeNumber: dto.leetcode_number,
    slug: dto.slug,
    leetcodeUrl: dto.leetcode_url,
    difficulty: dto.difficulty,
    points: getDifficultyPoints(dto.difficulty),
    topic: dto.topic,
    estimatedTime: dto.estimated_time,
    summary: dto.description,
    description: dto.description,
    hint: dto.hint,
    scheduleStatus: dto.schedule_status === 'draft' ? 'Draft' : 'Scheduled',
    internalNotes: dto.internal_notes || '',
    submissionStats: {
      total: daySubs.length,
      pending: daySubs.filter((s) => s.status === SUBMISSION_STATUS.PENDING).length,
      accepted: daySubs.filter((s) => s.status === SUBMISSION_STATUS.ACCEPTED).length,
      rejected: daySubs.filter((s) => s.status === SUBMISSION_STATUS.REJECTED).length,
    },
  };
}

function buildFullSchedule(challengeItems, submissionItems, currentCompDay, startDateStr) {
  const byDay = new Map(challengeItems.map((c) => [c.day_number, c]));
  const subsByDay = new Map();
  for (const s of submissionItems) {
    const arr = subsByDay.get(s.day) || [];
    arr.push(s);
    subsByDay.set(s.day, arr);
  }
  const slots = [];
  for (let day = 1; day <= 30; day += 1) {
    const existing = byDay.get(day);
    if (existing) {
      slots.push(mapChallengeDto(existing, currentCompDay, subsByDay));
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
        points: 20,
        topic: '',
        estimatedTime: '25 min',
        summary: '',
        description: '',
        hint: '',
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
    submissionUrl: dto.submission_url,
    status: statusMap[dto.status] || SUBMISSION_STATUS.PENDING,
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

function mapLeaderboardStudentDto(dto) {
  return {
    id: dto.student_id,
    rank: dto.rank,
    name: dto.name,
    regNo: dto.reg_no,
    college: dto.college || 'SVCE',
    department: dto.department,
    year: dto.year,
    leetcodeUsername: dto.leetcode_username || '',
    avatarColor: dto.avatar_color || '#7357E8',
    accountStatus: dto.account_status || 'active',
    points: dto.total_points,
    difficultyPoints: dto.difficulty_points,
    loginPoints: dto.daily_login_points,
    timeBonusPoints: dto.time_bonus_points,
    streakBonus: dto.streak_bonus_points,
    completionBonus: dto.completion_bonus_points,
    manualAdjustmentPoints: dto.adjustment_points,
    solvedCount: dto.solved_count,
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
  const { now, currentCompDay, windowState, dailyWindowRemaining, competitionRemaining } =
    useCountdown();

  const [settings, setSettings] = useState(DEFAULT_COMPETITION_SETTINGS);
  const [scoringConfig, setScoringConfig] = useState(SCORING_CONFIG);
  const [schedule, setSchedule] = useState([]);
  const [submissions, setSubmissions] = useState([]);
  const [students, setStudents] = useState([]);
  const [adjustments, setAdjustments] = useState([]);
  const [announcements, setAnnouncements] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [dashboardSummary, setDashboardSummary] = useState(null);

  const fetchAllAdminData = useCallback(async () => {
    if (!adminUser) return;
    try {
      const [
        settingsRes,
        scoringRes,
        challengesRes,
        subsRes,
        lbRes,
        adjRes,
        annRes,
        logsRes,
        dashRes,
      ] = await Promise.all([
        apiRequest('/admin/settings', { scope: 'admin' }),
        apiRequest('/admin/scoring-config', { scope: 'admin' }),
        apiRequest('/admin/challenges?page=1&page_size=50', { scope: 'admin' }),
        apiRequest('/admin/submissions?page=1&page_size=100', { scope: 'admin' }),
        apiRequest('/admin/leaderboard?page=1&page_size=100', { scope: 'admin' }),
        apiRequest('/admin/point-adjustments?page=1&page_size=100', { scope: 'admin' }),
        apiRequest('/admin/announcements?page=1&page_size=50', { scope: 'admin' }),
        apiRequest('/admin/audit-logs?page=1&page_size=100', { scope: 'admin' }),
        apiRequest('/admin/dashboard', { scope: 'admin' }),
      ]);

      const mappedSettings = settingsRes?.data
        ? mapSettingsDto(settingsRes.data)
        : DEFAULT_COMPETITION_SETTINGS;
      if (settingsRes?.data) setSettings(mappedSettings);
      if (scoringRes?.data) setScoringConfig(mapScoringDto(scoringRes.data));
      const mappedSubs = subsRes?.data?.items
        ? subsRes.data.items.map(mapSubmissionDto)
        : [];
      if (subsRes?.data?.items) setSubmissions(mappedSubs);
      const effDay = dashRes?.data?.current_day ?? currentCompDay;
      if (challengesRes?.data?.items) {
        setSchedule(
          buildFullSchedule(
            challengesRes.data.items,
            mappedSubs,
            effDay,
            mappedSettings.startDate
          )
        );
      }
      if (lbRes?.data?.items) setStudents(lbRes.data.items.map(mapLeaderboardStudentDto));
      if (adjRes?.data?.items) setAdjustments(adjRes.data.items.map(mapAdjustmentDto));
      if (annRes?.data?.items) setAnnouncements(annRes.data.items.map(mapAnnouncementDto));
      if (logsRes?.data?.items) setAuditLogs(logsRes.data.items.map(mapAuditLogDto));
      if (dashRes?.data) {
        setDashboardSummary(dashRes.data);
        if (dashRes.data.server_time_ist) {
          setServerClockSync(dashRes.data.server_time_ist);
          notifyClockUpdated();
        }
      }
    } catch {
      // Transient fetch error handled gracefully
    }
  }, [adminUser]);

  useEffect(() => {
    fetchAllAdminData();
  }, [fetchAllAdminData]);

  const actions = useMemo(
    () => ({
      refresh: fetchAllAdminData,
      setSimulatedPreset: (presetIdOrNull) => {
        setDevSimulatedTimeOverride(presetIdOrNull);
        notifyClockUpdated();
        fetchAllAdminData();
      },
      setBackendDevClock: async (simulatedIstOrNull) => {
        try {
          await apiRequest('/admin/dev-clock', {
            scope: 'admin',
            method: 'POST',
            body: simulatedIstOrNull
              ? { simulated_ist: simulatedIstOrNull }
              : { reset: true },
          });
          await fetchAllAdminData();
          return { ok: true };
        } catch (err) {
          return { ok: false, error: err?.message || 'Could not update dev clock.' };
        }
      },
      createProblem: async (payload) => {
        try {
          const dayNum = Number(payload.day);
          await apiRequest('/admin/challenges', {
            scope: 'admin',
            method: 'POST',
            body: {
              day_number: dayNum,
              challenge_date:
                payload.challengeDate || computeChallengeDateStr(settings.startDate, dayNum),
              title: payload.title,
              leetcode_number: Number(payload.leetcodeNumber) || dayNum,
              leetcode_url: payload.leetcodeUrl,
              difficulty: payload.difficulty,
              topic: payload.topic,
              estimated_time: payload.estimatedTime || '25 min',
              description: payload.summary || payload.description,
              hint: payload.hint || 'Analyze constraints and edge cases carefully.',
              schedule_status:
                String(payload.scheduleStatus).toLowerCase() === 'draft' ? 'draft' : 'scheduled',
              internal_notes: payload.internalNotes || '',
            },
          });
          await fetchAllAdminData();
          return { ok: true };
        } catch (err) {
          return { ok: false, error: err?.message || 'Could not create challenge.' };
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
      updateScoring: async (nextConfig) => {
        try {
          const cleanMilestones = (nextConfig.streakMilestones || []).map((m) => ({
            days: Number(m.days),
            bonus: Number(m.bonus),
            label: m.label || `${m.days}-day streak milestone`,
          }));
          const cleanIntervals = (nextConfig.timeBonusIntervals || []).map((slot) => ({
            id: slot.id || undefined,
            startTime: slot.startTime,
            endTime: slot.endTime,
            label: slot.label || undefined,
            bonus: Number(slot.bonus),
          }));
          const created = await apiRequest('/admin/scoring-config', {
            scope: 'admin',
            method: 'POST',
            body: {
              easy_points: Number(nextConfig.easyPoints),
              medium_points: Number(nextConfig.mediumPoints),
              hard_points: Number(nextConfig.hardPoints),
              login_points: Number(nextConfig.loginPoints),
              completion_bonus: Number(nextConfig.completionBonus ?? 50),
              completion_bonus_enabled: Boolean(nextConfig.completionBonusEnabled),
              streak_milestones: cleanMilestones,
              time_bonus_intervals: cleanIntervals,
            },
          });
          const version = created?.data?.version;
          if (version) {
            await apiRequest(`/admin/scoring-config/${version}/activate`, {
              scope: 'admin',
              method: 'POST',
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
      updateSettings: async (patch, summaryNote) => {
        try {
          const res = await apiRequest('/admin/settings', {
            scope: 'admin',
            method: 'PATCH',
            body: {
              competition_name: patch.competitionName,
              tagline: patch.tagline,
              start_date: patch.startDate,
              end_date: patch.endDate,
              conclusion_date: patch.conclusionDate,
              winner_announcement_period: patch.winnerAnnouncementPeriod,
              registration_enabled: patch.registrationEnabled,
              event_status: patch.eventStatus,
              allow_admin_point_adjustments: patch.allowAdminPointAdjustments,
              leaderboard_frozen: patch.leaderboardFrozen,
              reason: summaryNote || undefined,
            },
          });
          const mapped = mapSettingsDto(res?.data);
          setSettings(mapped);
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
    }),
    [schedule, settings.startDate, fetchAllAdminData]
  );

  const effectiveCompDay = dashboardSummary?.current_day ?? currentCompDay;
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
      windowState: effectiveWindowState,
      isTimeSimulated: Boolean(dashboardSummary?.is_time_simulated),
      dailyWindowRemaining,
      competitionRemaining,
      settings,
      scoringConfig,
      schedule,
      submissions,
      students,
      adjustments,
      announcements,
      auditLogs,
      dashboardSummary,
      ...actions,
    }),
    [
      now,
      effectiveCompDay,
      effectiveWindowState,
      dailyWindowRemaining,
      competitionRemaining,
      settings,
      scoringConfig,
      schedule,
      submissions,
      students,
      adjustments,
      announcements,
      auditLogs,
      dashboardSummary,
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
