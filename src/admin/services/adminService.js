/**
 * Centralized Admin mock backend services for Dec&Dash.
 * Manages schedule CRUD, submission verification, student directory, scoring config,
 * point adjustments, announcements, competition settings, and append-only audit logs.
 */

import {
  DEFAULT_COMPETITION_SETTINGS,
  INITIAL_ADMIN_PEER_SUBMISSIONS,
  INITIAL_ANNOUNCEMENTS,
  INITIAL_AUDIT_LOGS,
  INITIAL_POINT_ADJUSTMENTS,
} from '../../data/mockAdminData';
import { DEMO_STUDENT, MOCK_LEADERBOARD_PEERS } from '../../data/mockStudents';
import { INITIAL_LOGIN_DAYS_BY_DAY, INITIAL_SUBMISSIONS_BY_DAY } from '../../data/mockSubmissions';
import {
  _internalCreateScheduleProblem,
  _internalDeleteScheduleDay,
  _internalReadFullSchedule,
  _internalResetSchedule,
  _internalUpdateScheduleDay,
} from '../../serverMock/adminChallengeSchedule';
import { SUBMISSION_STATUS } from '../../utils/calendarStatus';
import {
  getAuthoritativeNow,
  getCompetitionDayFromIST,
  getDecDateString,
  isTimestampWithinSubmissionWindow,
} from '../../utils/dates';
import { rankLeaderboard } from '../../utils/leaderboard';
import { getAdminRoleLabel, hasPermission, PERMISSIONS } from '../../utils/permissions';
import {
  calculatePeerTotalPoints,
  calculateScoreBreakdown,
  calculateTimeBonus,
  getActiveScoringConfig,
  getDifficultyPoints,
  saveScoringConfig,
  validateTimeBonusIntervals,
} from '../../utils/scoring';
import { readStorage, STORAGE_KEYS, writeStorage } from '../../utils/storage';
import { calculateStreaks } from '../../utils/streaks';

/* -------------------------------------------------------------------------- */
/*                                 Audit Logs                                 */
/* -------------------------------------------------------------------------- */

export function loadAuditLogs() {
  const logs = readStorage(STORAGE_KEYS.AUDIT_LOGS, null);
  if (Array.isArray(logs)) return logs;
  writeStorage(STORAGE_KEYS.AUDIT_LOGS, INITIAL_AUDIT_LOGS);
  return INITIAL_AUDIT_LOGS;
}

export function appendAuditLog({ adminUser, action, module, affectedRecord, description }) {
  const logs = loadAuditLogs();
  const nextEntry = {
    id: `log-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
    timestamp: getAuthoritativeNow().toISOString(),
    adminName: adminUser?.name || 'System',
    adminRole: adminUser ? getAdminRoleLabel(adminUser.role) : 'System',
    action,
    module,
    affectedRecord,
    description,
  };
  const updated = [nextEntry, ...logs];
  writeStorage(STORAGE_KEYS.AUDIT_LOGS, updated);
  return nextEntry;
}

/* -------------------------------------------------------------------------- */
/*                            Competition Settings                            */
/* -------------------------------------------------------------------------- */

export function loadCompetitionSettings() {
  const saved = readStorage(STORAGE_KEYS.COMPETITION_SETTINGS, null);
  if (saved) {
    const isLegacyUntouched = saved.submissionWindowEnd === '12:00' && !saved.customWindowEdited;
    return {
      ...DEFAULT_COMPETITION_SETTINGS,
      ...saved,
      submissionWindowStart: isLegacyUntouched
        ? DEFAULT_COMPETITION_SETTINGS.submissionWindowStart
        : saved.submissionWindowStart || DEFAULT_COMPETITION_SETTINGS.submissionWindowStart,
      submissionWindowEnd: isLegacyUntouched
        ? DEFAULT_COMPETITION_SETTINGS.submissionWindowEnd
        : saved.submissionWindowEnd || DEFAULT_COMPETITION_SETTINGS.submissionWindowEnd,
    };
  }
  writeStorage(STORAGE_KEYS.COMPETITION_SETTINGS, DEFAULT_COMPETITION_SETTINGS);
  return DEFAULT_COMPETITION_SETTINGS;
}

export function updateCompetitionSettings(adminUser, patch, summaryNote) {
  const current = loadCompetitionSettings();
  if (!hasPermission(adminUser, PERMISSIONS.EDIT_COMPETITION_SETTINGS, current)) {
    return { ok: false, error: 'Only Super Admins can modify competition settings.' };
  }
  const customWindowEdited =
    patch.submissionWindowStart !== undefined || patch.submissionWindowEnd !== undefined
      ? true
      : current.customWindowEdited;
  const next = { ...current, ...patch, customWindowEdited };
  writeStorage(STORAGE_KEYS.COMPETITION_SETTINGS, next);
  appendAuditLog({
    adminUser,
    action: patch.eventStatus === 'completed' ? 'EVENT_CLOSED' : 'SETTINGS_UPDATED',
    module: 'Competition Settings',
    affectedRecord: next.competitionName,
    description: summaryNote || 'Updated competition settings.',
  });
  return { ok: true, settings: next };
}

/* -------------------------------------------------------------------------- */
/*                              Scoring Rules                                 */
/* -------------------------------------------------------------------------- */

export function updateAdminScoringConfig(adminUser, nextConfig, applyMode = 'future') {
  const settings = loadCompetitionSettings();
  if (!hasPermission(adminUser, PERMISSIONS.EDIT_SCORING_CONFIG, settings)) {
    return { ok: false, error: 'Only Super Admins can modify scoring rules.' };
  }

  const intervalCheck = validateTimeBonusIntervals(nextConfig.timeBonusIntervals);
  if (!intervalCheck.ok) {
    return intervalCheck;
  }

  if (
    Number(nextConfig.easyPoints) < 0 ||
    Number(nextConfig.mediumPoints) < 0 ||
    Number(nextConfig.hardPoints) < 0 ||
    Number(nextConfig.loginPoints) < 0
  ) {
    return { ok: false, error: 'Point values must be non-negative.' };
  }

  const saved = saveScoringConfig(nextConfig);
  appendAuditLog({
    adminUser,
    action: 'SCORING_CONFIG_UPDATED',
    module: 'Scoring Rules',
    affectedRecord: `Easy ${saved.easyPoints} / Med ${saved.mediumPoints} / Hard ${saved.hardPoints} / Login ${saved.loginPoints}`,
    description: `Updated scoring configuration (${
      applyMode === 'recalculate' ? 'recalculated standings' : 'applied to future awards'
    }).`,
  });
  return { ok: true, config: saved };
}

/* -------------------------------------------------------------------------- */
/*                           Problem Management                               */
/* -------------------------------------------------------------------------- */

export function isValidLeetCodeProblemUrl(url) {
  if (!url || typeof url !== 'string') return false;
  try {
    const parsed = new URL(url.trim());
    const validHost =
      parsed.hostname === 'leetcode.com' || parsed.hostname === 'www.leetcode.com';
    return (
      parsed.protocol === 'https:' &&
      validHost &&
      /^\/problems\/[a-z0-9-]+\/?/i.test(parsed.pathname)
    );
  } catch {
    return false;
  }
}

export function getAdminSchedule(now = getAuthoritativeNow(), submissionsQueue = []) {
  const currentCompDay = getCompetitionDayFromIST(now);
  const full = _internalReadFullSchedule();
  const byDay = new Map(full.map((item) => [item.day, item]));
  const scoringConfig = getActiveScoringConfig();

  const days = [];
  for (let day = 1; day <= 30; day += 1) {
    const item = byDay.get(day);
    const daySubs = submissionsQueue.filter((s) => s.day === day);
    const acceptedCount = daySubs.filter((s) => s.status === SUBMISSION_STATUS.ACCEPTED).length;

    if (!item) {
      days.push({
        day,
        date: getDecDateString(day),
        assigned: false,
        status: 'unassigned',
        submissionCount: daySubs.length,
        acceptedCount,
      });
      continue;
    }

    let status;
    if (item.scheduleStatus === 'draft') {
      status = 'draft';
    } else if (day > currentCompDay) {
      status = 'scheduled';
    } else if (day === currentCompDay) {
      status = 'published';
    } else {
      // Past competition day
      status = daySubs.length > 0 && acceptedCount === 0 ? 'missed' : 'completed';
    }

    days.push({
      ...item,
      points: getDifficultyPoints(item.difficulty, scoringConfig),
      assigned: true,
      status,
      isLockedNormalEdit: day <= currentCompDay && item.scheduleStatus !== 'draft',
      submissionCount: daySubs.length,
      acceptedCount,
    });
  }
  return days;
}

export function createAdminProblem(adminUser, payload) {
  const settings = loadCompetitionSettings();
  if (!hasPermission(adminUser, PERMISSIONS.MANAGE_PROBLEMS, settings)) {
    return { ok: false, error: 'Insufficient permissions.' };
  }

  const day = Number(payload.day);
  if (Number.isNaN(day) || day < 1 || day > 30) {
    return { ok: false, error: 'Competition day must be between Day 1 and Day 30.' };
  }
  if (!payload.title?.trim()) {
    return { ok: false, error: 'Problem title is required.' };
  }
  if (!['Easy', 'Medium', 'Hard'].includes(payload.difficulty)) {
    return { ok: false, error: 'Please select Easy, Medium, or Hard difficulty.' };
  }
  if (!isValidLeetCodeProblemUrl(payload.leetcodeUrl)) {
    return {
      ok: false,
      error: 'Enter a valid LeetCode problem URL (e.g. https://leetcode.com/problems/two-sum/).',
    };
  }

  const res = _internalCreateScheduleProblem({
    ...payload,
    day,
    leetcodeNumber: Number(payload.leetcodeNumber) || 100 + day,
    topic: payload.topic?.trim() || 'Algorithms',
    estimatedTime: payload.estimatedTime?.trim() || '25 min',
    summary: payload.summary?.trim() || `Solve ${payload.title.trim()} on LeetCode.`,
    hint: payload.hint?.trim() || 'Analyze time and space constraints carefully.',
    scheduleStatus: payload.scheduleStatus === 'draft' ? 'draft' : null,
    updatedAt: getAuthoritativeNow().toISOString(),
    updatedBy: adminUser.name,
  });

  if (!res.ok) return res;

  appendAuditLog({
    adminUser,
    action: 'PROBLEM_CREATED',
    module: 'Problem Management',
    affectedRecord: `Day ${day} • ${res.item.title}`,
    description: `Scheduled ${res.item.difficulty} problem for ${res.item.date}.`,
  });

  return res;
}

export function editAdminProblem(adminUser, dayNumber, payload, { overrideReason = '' } = {}) {
  const settings = loadCompetitionSettings();
  const now = getAuthoritativeNow();
  const currentCompDay = getCompetitionDayFromIST(now);
  const existing = _internalReadFullSchedule().find((i) => i.day === Number(dayNumber));

  const isPublishedOrPast = Number(dayNumber) <= currentCompDay && existing?.scheduleStatus !== 'draft';

  if (isPublishedOrPast) {
    if (!hasPermission(adminUser, PERMISSIONS.OVERRIDE_PUBLISHED_PROBLEM, settings)) {
      return {
        ok: false,
        error: 'Published and past challenges are locked. Only a Super Admin can perform an exceptional override.',
      };
    }
    if (!overrideReason.trim()) {
      return {
        ok: false,
        error: 'An explicit override reason is mandatory for modifying an active or past challenge.',
      };
    }
  } else if (!hasPermission(adminUser, PERMISSIONS.MANAGE_PROBLEMS, settings)) {
    return { ok: false, error: 'Insufficient permissions.' };
  }

  if (!payload.title?.trim()) {
    return { ok: false, error: 'Problem title cannot be empty.' };
  }
  if (!['Easy', 'Medium', 'Hard'].includes(payload.difficulty)) {
    return { ok: false, error: 'Select a valid difficulty.' };
  }
  if (!isValidLeetCodeProblemUrl(payload.leetcodeUrl)) {
    return { ok: false, error: 'Enter a valid LeetCode problem URL.' };
  }

  const updated = _internalUpdateScheduleDay(Number(dayNumber), {
    ...payload,
    scheduleStatus: payload.scheduleStatus === 'draft' ? 'draft' : null,
    updatedAt: now.toISOString(),
    updatedBy: adminUser.name,
  });

  appendAuditLog({
    adminUser,
    action: isPublishedOrPast ? 'PROBLEM_OVERRIDE' : 'PROBLEM_UPDATED',
    module: 'Problem Management',
    affectedRecord: `Day ${dayNumber} • ${updated.title}`,
    description: isPublishedOrPast
      ? `Exceptional override applied (${updated.difficulty}): ${overrideReason.trim()}`
      : `Updated upcoming Day ${dayNumber} assignment (${updated.difficulty}).`,
  });

  return { ok: true, item: updated };
}

export function deleteAdminUpcomingProblem(adminUser, dayNumber) {
  const now = getAuthoritativeNow();
  const currentCompDay = getCompetitionDayFromIST(now);
  if (Number(dayNumber) <= currentCompDay) {
    return { ok: false, error: 'Active and past problems cannot be removed.' };
  }
  const existing = _internalReadFullSchedule().find((i) => i.day === Number(dayNumber));
  _internalDeleteScheduleDay(Number(dayNumber));
  appendAuditLog({
    adminUser,
    action: 'PROBLEM_REMOVED',
    module: 'Problem Management',
    affectedRecord: `Day ${dayNumber} • ${existing?.title || 'Unassigned'}`,
    description: `Cleared upcoming assignment for Day ${dayNumber}.`,
  });
  return { ok: true };
}

export function resetAdminMockSchedule(adminUser) {
  const schedule = _internalResetSchedule();
  appendAuditLog({
    adminUser,
    action: 'SCHEDULE_POPULATED',
    module: 'Problem Management',
    affectedRecord: 'Days 1–30 Schedule',
    description: 'Populated full 30-day competition schedule with default problems.',
  });
  return schedule;
}

/* -------------------------------------------------------------------------- */
/*                       Student Directory & Adjustments                      */
/* -------------------------------------------------------------------------- */

export function loadPointAdjustments() {
  const list = readStorage(STORAGE_KEYS.POINT_ADJUSTMENTS, null);
  if (Array.isArray(list)) return list;
  writeStorage(STORAGE_KEYS.POINT_ADJUSTMENTS, INITIAL_POINT_ADJUSTMENTS);
  return INITIAL_POINT_ADJUSTMENTS;
}

export function loadStudentStatusMap() {
  return readStorage(STORAGE_KEYS.STUDENT_STATUS_MAP, {});
}

export function loadAdminPeerSubmissions() {
  const list = readStorage(STORAGE_KEYS.ADMIN_PEER_SUBMISSIONS, null);
  if (Array.isArray(list)) return list;
  writeStorage(STORAGE_KEYS.ADMIN_PEER_SUBMISSIONS, INITIAL_ADMIN_PEER_SUBMISSIONS);
  return INITIAL_ADMIN_PEER_SUBMISSIONS;
}

function getAllRegisteredStudentProfiles() {
  const registered = readStorage(STORAGE_KEYS.REGISTERED_USERS, null);
  if (Array.isArray(registered) && registered.length > 0) {
    return registered.map(({ password: _p, ...safe }) => safe);
  }
  return [DEMO_STUDENT];
}

export function getAdminStudentDirectory(now = getAuthoritativeNow()) {
  const currentCompDay = getCompetitionDayFromIST(now);
  const effectiveDay = Math.min(Math.max(currentCompDay, 0), 30);
  const scoringConfig = getActiveScoringConfig();
  const fullSchedule = _internalReadFullSchedule();
  const problemsByDay = fullSchedule.reduce((acc, item) => {
    acc[item.day] = item;
    return acc;
  }, {});

  const allUserSubs = readStorage(STORAGE_KEYS.SUBMISSIONS, {});
  const allUserLogins = readStorage(STORAGE_KEYS.LOGIN_DAYS, {});
  const peerSubs = loadAdminPeerSubmissions();
  const adjustments = loadPointAdjustments();
  const statusMap = loadStudentStatusMap();

  const adjustmentsByStudent = adjustments.reduce((acc, adj) => {
    acc[adj.studentId] = (acc[adj.studentId] || 0) + Number(adj.amount || 0);
    return acc;
  }, {});

  const registeredProfiles = getAllRegisteredStudentProfiles();
  const registeredIds = new Set(registeredProfiles.map((u) => u.id));

  const realStudentEntries = registeredProfiles.map((stu) => {
    const subsByDay =
      allUserSubs[stu.id] || (stu.id === DEMO_STUDENT.id ? INITIAL_SUBMISSIONS_BY_DAY : {});
    const loginsByDay =
      allUserLogins[stu.id] || (stu.id === DEMO_STUDENT.id ? INITIAL_LOGIN_DAYS_BY_DAY : {});
    const manualAdjustmentPoints = adjustmentsByStudent[stu.id] || 0;

    const breakdown = calculateScoreBreakdown({
      submissionsByDay: subsByDay,
      loginDaysByDay: loginsByDay,
      problemsByDay,
      maxDay: effectiveDay,
      manualAdjustmentPoints,
      config: scoringConfig,
    });

    const streaks = calculateStreaks(subsByDay, currentCompDay, 'open');
    const pendingCount = Object.values(subsByDay).filter(
      (s) => s.status === SUBMISSION_STATUS.PENDING
    ).length;
    const rejectedCount = Object.values(subsByDay).filter(
      (s) => s.status === SUBMISSION_STATUS.REJECTED
    ).length;
    const missedCount = Math.max(0, effectiveDay - breakdown.solvedCount - pendingCount);

    return {
      ...stu,
      college: stu.college || 'SVCE',
      registeredAt: stu.registeredAt || '2026-11-25T10:15:00+05:30',
      accountStatus: statusMap[stu.id] || 'active',
      points: breakdown.totalPoints,
      difficultyPoints: breakdown.problemPoints,
      loginPoints: breakdown.loginPoints,
      timeBonusPoints: breakdown.timeBonusPoints,
      streakBonus: breakdown.streakBonus,
      manualAdjustmentPoints,
      solvedCount: breakdown.solvedCount,
      missedCount,
      pendingCount,
      rejectedCount,
      acceptedCount: breakdown.solvedCount,
      currentStreak: streaks.currentStreak,
      longestStreak: Math.max(streaks.longestStreak, breakdown.longestStreak),
      earliestAcceptedTimeMs: breakdown.earliestAcceptedTimeMs,
      dailyLedger: breakdown.dailyLedger,
      rankMovement: 0,
    };
  });

  // Incorporate peer submission approvals/rejections into peer metrics
  const peerSubsByStudent = peerSubs.reduce((acc, s) => {
    if (!acc[s.studentId]) acc[s.studentId] = [];
    acc[s.studentId].push(s);
    return acc;
  }, {});

  const peerEntries = MOCK_LEADERBOARD_PEERS.filter((p) => !registeredIds.has(p.id)).map((peer) => {
    const pSubs = peerSubsByStudent[peer.id] || [];
    const extraAcceptedToday = pSubs.filter(
      (s) => s.day === 12 && s.status === SUBMISSION_STATUS.ACCEPTED && s.id !== 'psub-4'
    );
    const pendingCount = pSubs.filter((s) => s.status === SUBMISSION_STATUS.PENDING).length;
    const rejectedCount = pSubs.filter((s) => s.status === SUBMISSION_STATUS.REJECTED).length;

    let extraDiffPts = 0;
    let extraTimePts = 0;
    extraAcceptedToday.forEach((s) => {
      extraDiffPts += getDifficultyPoints(s.difficulty, scoringConfig);
      extraTimePts += calculateTimeBonus(s.submittedAt, s.day, scoringConfig);
    });

    const manualAdjustmentPoints = adjustmentsByStudent[peer.id] || 0;
    const baseDiffPts =
      peer.easySolved * scoringConfig.easyPoints +
      peer.mediumSolved * scoringConfig.mediumPoints +
      peer.hardSolved * scoringConfig.hardPoints +
      extraDiffPts;
    const loginPoints = peer.loginDaysCount * scoringConfig.loginPoints;
    const totalTimeBonus = peer.timeBonusPoints + extraTimePts;
    const basePoints = calculatePeerTotalPoints(
      {
        easySolved: peer.easySolved,
        mediumSolved: peer.mediumSolved,
        hardSolved: peer.hardSolved,
        loginDaysCount: peer.loginDaysCount,
        timeBonusPoints: totalTimeBonus,
        longestStreak: peer.longestStreak + (extraAcceptedToday.length > 0 ? 1 : 0),
        manualAdjustmentPoints,
      },
      scoringConfig
    );

    const solvedCount = peer.solvedCount + extraAcceptedToday.length;
    const streakBonus =
      basePoints - baseDiffPts - loginPoints - totalTimeBonus - manualAdjustmentPoints;

    return {
      ...peer,
      email: `${peer.regNo.toLowerCase()}@svce.ac.in`,
      registeredAt: '2026-11-26T11:30:00+05:30',
      accountStatus: statusMap[peer.id] || 'active',
      points: basePoints + extraDiffPts,
      difficultyPoints: baseDiffPts,
      loginPoints,
      timeBonusPoints: totalTimeBonus,
      streakBonus: Math.max(0, streakBonus),
      manualAdjustmentPoints,
      solvedCount,
      missedCount: Math.max(0, effectiveDay - solvedCount - pendingCount),
      pendingCount,
      rejectedCount,
      acceptedCount: solvedCount,
      currentStreak: peer.currentStreak + (extraAcceptedToday.length > 0 ? 1 : 0),
      longestStreak: peer.longestStreak + (extraAcceptedToday.length > 0 ? 1 : 0),
      dailyLedger: [],
    };
  });

  return rankLeaderboard([...realStudentEntries, ...peerEntries]);
}

export function toggleStudentAccountStatus(adminUser, student, nextStatus, reason) {
  const settings = loadCompetitionSettings();
  if (!hasPermission(adminUser, PERMISSIONS.MANAGE_STUDENT_STATUS, settings)) {
    return { ok: false, error: 'Insufficient permission to change student account status.' };
  }
  if (!reason?.trim()) {
    return { ok: false, error: 'A reason is required to change student account status.' };
  }
  const map = loadStudentStatusMap();
  map[student.id] = nextStatus;
  writeStorage(STORAGE_KEYS.STUDENT_STATUS_MAP, map);

  appendAuditLog({
    adminUser,
    action: nextStatus === 'suspended' ? 'STUDENT_SUSPENDED' : 'STUDENT_REACTIVATED',
    module: 'Students',
    affectedRecord: `${student.name} (${student.regNo})`,
    description: `${nextStatus === 'suspended' ? 'Suspended' : 'Reactivated'} account: ${reason.trim()}`,
  });
  return { ok: true };
}

export function applyAdminPointAdjustment(adminUser, { student, amount, reason, note }) {
  const settings = loadCompetitionSettings();
  if (!hasPermission(adminUser, PERMISSIONS.PERFORM_POINT_ADJUSTMENTS, settings)) {
    return { ok: false, error: 'Point adjustments are restricted by role permissions.' };
  }

  const numericAmount = Number(amount);
  if (Number.isNaN(numericAmount) || numericAmount === 0) {
    return { ok: false, error: 'Adjustment amount must be a non-zero number.' };
  }
  if (!reason?.trim()) {
    return { ok: false, error: 'A mandatory reason is required for every point adjustment.' };
  }

  const previousPoints = student.points;
  const newPoints = previousPoints + numericAmount;
  const entry = {
    id: `adj-${Date.now()}`,
    studentId: student.id,
    studentName: student.name,
    regNo: student.regNo,
    amount: numericAmount,
    previousPoints,
    newPoints,
    reason: reason.trim(),
    note: note?.trim() || '',
    adminName: adminUser.name,
    adminRole: getAdminRoleLabel(adminUser.role),
    timestamp: getAuthoritativeNow().toISOString(),
  };

  const list = loadPointAdjustments();
  writeStorage(STORAGE_KEYS.POINT_ADJUSTMENTS, [entry, ...list]);

  appendAuditLog({
    adminUser,
    action: 'POINT_ADJUSTMENT',
    module: 'Point Adjustments',
    affectedRecord: `${student.name} (${student.regNo})`,
    description: `Adjusted ${numericAmount > 0 ? `+${numericAmount}` : numericAmount} pts (${previousPoints} → ${newPoints}): ${reason.trim()}`,
  });

  return { ok: true, adjustment: entry };
}

/* -------------------------------------------------------------------------- */
/*                           Submission Verification                          */
/* -------------------------------------------------------------------------- */

export function getAdminSubmissionsQueue() {
  const fullSchedule = _internalReadFullSchedule();
  const problemsByDay = fullSchedule.reduce((acc, item) => {
    acc[item.day] = item;
    return acc;
  }, {});
  const scoringConfig = getActiveScoringConfig();

  const registeredProfiles = getAllRegisteredStudentProfiles();
  const allUserSubs = readStorage(STORAGE_KEYS.SUBMISSIONS, {});

  const realQueue = [];
  registeredProfiles.forEach((stu) => {
    const subsByDay =
      allUserSubs[stu.id] || (stu.id === DEMO_STUDENT.id ? INITIAL_SUBMISSIONS_BY_DAY : {});
    Object.values(subsByDay).forEach((sub) => {
      const problem = problemsByDay[sub.day];
      const diffPts = problem ? getDifficultyPoints(problem.difficulty, scoringConfig) : 0;
      const timeBonus = calculateTimeBonus(sub.submittedAt, sub.day, scoringConfig);
      const isAccepted = sub.status === SUBMISSION_STATUS.ACCEPTED;
      realQueue.push({
        id: `rsub-${stu.id}-${sub.day}`,
        source: 'student_store',
        studentId: stu.id,
        studentName: stu.name,
        regNo: stu.regNo,
        leetcodeUsername: sub.leetcodeUsername || stu.leetcodeUsername,
        day: sub.day,
        difficulty: problem?.difficulty || 'Medium',
        problemTitle: problem?.title || `Day ${sub.day} Problem`,
        submissionUrl: sub.submissionUrl,
        submittedAt: sub.submittedAt,
        withinWindow: isTimestampWithinSubmissionWindow(sub.submittedAt, sub.day),
        status: sub.status,
        reviewedAt: sub.reviewedAt,
        reviewedBy: sub.reviewedBy || (isAccepted ? 'Club Reviewers' : null),
        reviewerNote: sub.reviewerNote,
        expectedDifficultyPoints: diffPts,
        expectedTimeBonus: timeBonus,
        pointsEarned: isAccepted ? diffPts + timeBonus : 0,
      });
    });
  });

  const peerQueue = loadAdminPeerSubmissions().map((sub) => {
    const problem = problemsByDay[sub.day];
    const diffPts = problem ? getDifficultyPoints(problem.difficulty, scoringConfig) : 0;
    const timeBonus = calculateTimeBonus(sub.submittedAt, sub.day, scoringConfig);
    const isAccepted = sub.status === SUBMISSION_STATUS.ACCEPTED;
    return {
      ...sub,
      source: 'peer_store',
      difficulty: problem?.difficulty || sub.difficulty,
      problemTitle: problem?.title || sub.problemTitle,
      withinWindow: isTimestampWithinSubmissionWindow(sub.submittedAt, sub.day),
      expectedDifficultyPoints: diffPts,
      expectedTimeBonus: timeBonus,
      pointsEarned: isAccepted ? diffPts + timeBonus : 0,
    };
  });

  return [...realQueue, ...peerQueue].sort(
    (a, b) => new Date(b.submittedAt).getTime() - new Date(a.submittedAt).getTime()
  );
}

export function reviewAdminSubmission(
  adminUser,
  submission,
  { decision, rejectionReason = '', overrideOutOfWindow = false, overrideReason = '' }
) {
  const settings = loadCompetitionSettings();
  if (!hasPermission(adminUser, PERMISSIONS.REVIEW_SUBMISSIONS, settings)) {
    return { ok: false, error: 'Insufficient permissions to verify submissions.' };
  }

  if (submission.status !== SUBMISSION_STATUS.PENDING) {
    return {
      ok: false,
      error: 'Duplicate verification blocked: this submission has already been reviewed.',
    };
  }

  const withinDayWindow = isTimestampWithinSubmissionWindow(
    submission.submittedAt,
    submission.day
  );

  if (decision === SUBMISSION_STATUS.ACCEPTED && !withinDayWindow) {
    if (!overrideOutOfWindow) {
      return {
        ok: false,
        error:
          'Submission timestamp is outside the 12:00 AM – 11:59:59 PM IST competition day window and cannot be accepted normally.',
      };
    }
    if (!hasPermission(adminUser, PERMISSIONS.OVERRIDE_PUBLISHED_PROBLEM, settings)) {
      return {
        ok: false,
        error: 'Only a Super Admin can perform an exceptional out-of-window override.',
      };
    }
    if (!overrideReason.trim()) {
      return {
        ok: false,
        error: 'An explicit override reason is mandatory for accepting an out-of-window submission.',
      };
    }
  }

  if (decision === SUBMISSION_STATUS.REJECTED && !rejectionReason.trim()) {
    return { ok: false, error: 'A rejection reason is required when rejecting a submission.' };
  }

  const nowIso = getAuthoritativeNow().toISOString();
  const scoringConfig = getActiveScoringConfig();
  const fullSchedule = _internalReadFullSchedule();
  const problem = fullSchedule.find((p) => p.day === submission.day);

  if (submission.source === 'student_store') {
    const allSubs = readStorage(STORAGE_KEYS.SUBMISSIONS, {});
    const userSubs =
      allSubs[submission.studentId] ||
      (submission.studentId === DEMO_STUDENT.id ? { ...INITIAL_SUBMISSIONS_BY_DAY } : {});

    const allLogins = readStorage(STORAGE_KEYS.LOGIN_DAYS, {});
    const userLogins =
      allLogins[submission.studentId] ||
      (submission.studentId === DEMO_STUDENT.id ? { ...INITIAL_LOGIN_DAYS_BY_DAY } : {});

    const problemsMap = fullSchedule.reduce((acc, p) => {
      acc[p.day] = p;
      return acc;
    }, {});

    const prevScore = calculateScoreBreakdown({
      submissionsByDay: userSubs,
      loginDaysByDay: userLogins,
      problemsByDay: problemsMap,
      maxDay: 30,
      config: scoringConfig,
    });

    const nextUserSubs = {
      ...userSubs,
      [submission.day]: {
        ...userSubs[submission.day],
        status: decision,
        reviewedAt: nowIso,
        reviewedBy: adminUser.name,
        reviewerNote:
          decision === SUBMISSION_STATUS.ACCEPTED
            ? 'Verified accepted by club admin.'
            : rejectionReason.trim(),
      },
    };
    allSubs[submission.studentId] = nextUserSubs;
    writeStorage(STORAGE_KEYS.SUBMISSIONS, allSubs);

    const nextScore = calculateScoreBreakdown({
      submissionsByDay: nextUserSubs,
      loginDaysByDay: userLogins,
      problemsByDay: problemsMap,
      maxDay: 30,
      config: scoringConfig,
    });
    const delta = nextScore.totalPoints - prevScore.totalPoints;

    // Push activity & notification to student's feed
    const allActs = readStorage(STORAGE_KEYS.ACTIVITIES, {});
    const userActs = allActs[submission.studentId] || [];
    allActs[submission.studentId] = [
      {
        id: `act-adm-${Date.now()}`,
        type: decision === SUBMISSION_STATUS.ACCEPTED ? 'accepted' : 'rejected',
        title:
          decision === SUBMISSION_STATUS.ACCEPTED
            ? `Day ${submission.day} accepted by reviewer (+${delta} pts)`
            : `Day ${submission.day} submission rejected`,
        detail:
          decision === SUBMISSION_STATUS.ACCEPTED
            ? `${problem?.title} • Verified from original timestamp`
            : rejectionReason.trim(),
        points: decision === SUBMISSION_STATUS.ACCEPTED ? delta : 0,
        timestamp: nowIso,
      },
      ...userActs,
    ];
    writeStorage(STORAGE_KEYS.ACTIVITIES, allActs);

    const allNotifs = readStorage(STORAGE_KEYS.NOTIFICATIONS, {});
    const userNotifs = allNotifs[submission.studentId] || [];
    allNotifs[submission.studentId] = [
      {
        id: `notif-adm-${Date.now()}`,
        type: decision === SUBMISSION_STATUS.ACCEPTED ? 'accepted' : 'rejected',
        title:
          decision === SUBMISSION_STATUS.ACCEPTED
            ? `Day ${submission.day} solution accepted (+${delta} pts)!`
            : `Day ${submission.day} submission rejected.`,
        message:
          decision === SUBMISSION_STATUS.ACCEPTED
            ? `${problem?.title} was verified by ${adminUser.name}.`
            : rejectionReason.trim(),
        timestamp: nowIso,
        read: false,
        link: '/today',
      },
      ...userNotifs,
    ];
    writeStorage(STORAGE_KEYS.NOTIFICATIONS, allNotifs);
  } else {
    const peers = loadAdminPeerSubmissions();
    const updatedPeers = peers.map((p) =>
      p.id === submission.id
        ? {
            ...p,
            status: decision,
            reviewedAt: nowIso,
            reviewedBy: adminUser.name,
            reviewerNote:
              decision === SUBMISSION_STATUS.ACCEPTED
                ? 'Verified accepted by club admin.'
                : rejectionReason.trim(),
          }
        : p
    );
    writeStorage(STORAGE_KEYS.ADMIN_PEER_SUBMISSIONS, updatedPeers);
  }

  const ptsSummary =
    decision === SUBMISSION_STATUS.ACCEPTED
      ? `+${submission.expectedDifficultyPoints + submission.expectedTimeBonus} pts`
      : '0 pts';

  appendAuditLog({
    adminUser,
    action:
      decision === SUBMISSION_STATUS.ACCEPTED
        ? !withinDayWindow && overrideOutOfWindow
          ? 'SUBMISSION_OVERRIDE_ACCEPTED'
          : 'SUBMISSION_ACCEPTED'
        : 'SUBMISSION_REJECTED',
    module: 'Submissions',
    affectedRecord: `${submission.studentName} (${submission.regNo}) • Day ${submission.day}`,
    description:
      decision === SUBMISSION_STATUS.ACCEPTED
        ? !withinDayWindow && overrideOutOfWindow
          ? `Exceptional override accepted ${submission.problemTitle}: ${overrideReason.trim()}`
          : `Accepted ${submission.problemTitle} (${ptsSummary} computed automatically).`
        : `Rejected ${submission.problemTitle}: ${rejectionReason.trim()}`,
  });

  return { ok: true };
}

/* -------------------------------------------------------------------------- */
/*                               Announcements                                */
/* -------------------------------------------------------------------------- */

export function loadAnnouncements() {
  const list = readStorage(STORAGE_KEYS.ANNOUNCEMENTS, null);
  if (Array.isArray(list)) return list;
  writeStorage(STORAGE_KEYS.ANNOUNCEMENTS, INITIAL_ANNOUNCEMENTS);
  return INITIAL_ANNOUNCEMENTS;
}

export function getPublishedAnnouncements() {
  return loadAnnouncements().filter((a) => a.status === 'published');
}

export function saveAnnouncement(adminUser, payload) {
  const settings = loadCompetitionSettings();
  if (!hasPermission(adminUser, PERMISSIONS.MANAGE_ANNOUNCEMENTS, settings)) {
    return { ok: false, error: 'Insufficient permissions.' };
  }
  if (!payload.title?.trim() || !payload.message?.trim()) {
    return { ok: false, error: 'Title and message are required.' };
  }

  const list = loadAnnouncements();
  const nowIso = getAuthoritativeNow().toISOString();
  const isPublish = payload.status === 'published';

  if (payload.id) {
    const existing = list.find((a) => a.id === payload.id);
    if (!existing) return { ok: false, error: 'Announcement not found.' };
    const updated = list.map((a) =>
      a.id === payload.id
        ? {
            ...a,
            ...payload,
            publishedAt: isPublish && !a.publishedAt ? nowIso : a.publishedAt,
          }
        : a
    );
    writeStorage(STORAGE_KEYS.ANNOUNCEMENTS, updated);
    appendAuditLog({
      adminUser,
      action: isPublish ? 'ANNOUNCEMENT_PUBLISHED' : 'ANNOUNCEMENT_UPDATED',
      module: 'Announcements',
      affectedRecord: payload.title.trim(),
      description: isPublish ? 'Published announcement to students.' : 'Updated announcement draft.',
    });
    return { ok: true, list: updated };
  }

  const created = {
    id: `ann-${Date.now()}`,
    title: payload.title.trim(),
    message: payload.message.trim(),
    type: payload.type || 'General',
    status: isPublish ? 'published' : 'draft',
    scheduledFor: payload.scheduledFor || '',
    publishedAt: isPublish ? nowIso : null,
    createdBy: adminUser.name,
  };
  const next = [created, ...list];
  writeStorage(STORAGE_KEYS.ANNOUNCEMENTS, next);
  appendAuditLog({
    adminUser,
    action: isPublish ? 'ANNOUNCEMENT_PUBLISHED' : 'ANNOUNCEMENT_DRAFTED',
    module: 'Announcements',
    affectedRecord: created.title,
    description: isPublish
      ? `Published ${created.type} announcement.`
      : `Saved ${created.type} draft announcement.`,
  });
  return { ok: true, list: next };
}

export function deleteAnnouncement(adminUser, id) {
  const list = loadAnnouncements();
  const target = list.find((a) => a.id === id);
  const next = list.filter((a) => a.id !== id);
  writeStorage(STORAGE_KEYS.ANNOUNCEMENTS, next);
  if (target) {
    appendAuditLog({
      adminUser,
      action: 'ANNOUNCEMENT_DELETED',
      module: 'Announcements',
      affectedRecord: target.title,
      description: 'Removed announcement from history.',
    });
  }
  return { ok: true, list: next };
}

/* -------------------------------------------------------------------------- */
/*                            Leaderboard Finalize                            */
/* -------------------------------------------------------------------------- */

export function freezeFinalLeaderboard(adminUser, leaderboard, pendingCountOverride = null) {
  const settings = loadCompetitionSettings();
  if (!hasPermission(adminUser, PERMISSIONS.FREEZE_LEADERBOARD, settings)) {
    return { ok: false, error: 'Only Super Admins can freeze the final leaderboard.' };
  }
  const actualPending =
    typeof pendingCountOverride === 'number'
      ? Math.max(
          pendingCountOverride,
          getAdminSubmissionsQueue().filter((s) => s.status === SUBMISSION_STATUS.PENDING).length
        )
      : getAdminSubmissionsQueue().filter((s) => s.status === SUBMISSION_STATUS.PENDING).length;

  if (actualPending > 0) {
    return {
      ok: false,
      error: `Cannot freeze leaderboard while ${actualPending} submissions are still Pending Verification.`,
    };
  }
  const nowIso = getAuthoritativeNow().toISOString();
  const nextSettings = {
    ...settings,
    eventStatus: 'completed',
    leaderboardFrozen: true,
    frozenAt: nowIso,
    frozenBy: adminUser.name,
  };
  writeStorage(STORAGE_KEYS.COMPETITION_SETTINGS, nextSettings);
  appendAuditLog({
    adminUser,
    action: 'LEADERBOARD_FROZEN',
    module: 'Leaderboard',
    affectedRecord: 'December 2026 Final Standings',
    description: `Froze final standings (${leaderboard.length} participants). Winner #1: ${leaderboard[0]?.name}.`,
  });
  return { ok: true, settings: nextSettings };
}
