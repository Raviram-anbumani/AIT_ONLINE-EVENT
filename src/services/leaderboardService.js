/**
 * Leaderboard ranking service backed by centralized tie-breaking rules in `utils/leaderboard.js`.
 * Reflects manual point adjustments and peer submission verifications stored locally.
 */

import { MOCK_LEADERBOARD_PEERS } from '../data/mockStudents';
import { rankLeaderboard } from '../utils/leaderboard';
import { calculatePeerTotalPoints, calculateTimeBonus, getDifficultyPoints } from '../utils/scoring';
import { readStorage, STORAGE_KEYS } from '../utils/storage';

export function buildRankedLeaderboard(currentUser, currentUserStats) {
  const adjustments = readStorage(STORAGE_KEYS.POINT_ADJUSTMENTS, []);
  const adjByStudent = Array.isArray(adjustments)
    ? adjustments.reduce((acc, a) => {
        acc[a.studentId] = (acc[a.studentId] || 0) + Number(a.amount || 0);
        return acc;
      }, {})
    : {};

  const peerSubs = readStorage(STORAGE_KEYS.ADMIN_PEER_SUBMISSIONS, []);
  const peerSubsByStudent = Array.isArray(peerSubs)
    ? peerSubs.reduce((acc, s) => {
        if (!acc[s.studentId]) acc[s.studentId] = [];
        acc[s.studentId].push(s);
        return acc;
      }, {})
    : {};

  const hydratedPeers = MOCK_LEADERBOARD_PEERS.filter((p) => p.id !== currentUser?.id).map(
    (peer) => {
      const pSubs = peerSubsByStudent[peer.id] || [];
      const extraAcceptedToday = pSubs.filter(
        (s) => s.day === 12 && s.status === 'accepted' && s.id !== 'psub-4'
      );
      let extraDiff = 0;
      let extraTime = 0;
      extraAcceptedToday.forEach((s) => {
        extraDiff += getDifficultyPoints(s.difficulty);
        extraTime += calculateTimeBonus(s.submittedAt, s.day);
      });

      const manualAdjustmentPoints = adjByStudent[peer.id] || 0;
      const computedPoints =
        calculatePeerTotalPoints({
          easySolved: peer.easySolved,
          mediumSolved: peer.mediumSolved,
          hardSolved: peer.hardSolved,
          loginDaysCount: peer.loginDaysCount,
          timeBonusPoints: peer.timeBonusPoints + extraTime,
          longestStreak: peer.longestStreak + (extraAcceptedToday.length > 0 ? 1 : 0),
          manualAdjustmentPoints,
        }) + extraDiff;

      return {
        ...peer,
        points: computedPoints,
        timeBonusPoints: peer.timeBonusPoints + extraTime,
        solvedCount: peer.solvedCount + extraAcceptedToday.length,
        currentStreak: peer.currentStreak + (extraAcceptedToday.length > 0 ? 1 : 0),
        longestStreak: peer.longestStreak + (extraAcceptedToday.length > 0 ? 1 : 0),
      };
    }
  );

  const currentEntry = currentUser
    ? {
        id: currentUser.id,
        name: currentUser.name,
        regNo: currentUser.regNo,
        college: currentUser.college || 'SVCE',
        department: currentUser.department,
        year: currentUser.year,
        leetcodeUsername: currentUser.leetcodeUsername,
        avatarColor: currentUser.avatarColor || '#7357E8',
        points: currentUserStats.totalPoints,
        problemPoints: currentUserStats.problemPoints,
        loginPoints: currentUserStats.loginPoints,
        timeBonusPoints: currentUserStats.timeBonusPoints,
        streakBonus: currentUserStats.streakBonus,
        solvedCount: currentUserStats.solvedCount,
        currentStreak: currentUserStats.currentStreak,
        longestStreak: currentUserStats.longestStreak,
        earliestAcceptedTimeMs: currentUserStats.earliestAcceptedTimeMs,
        rankMovement: currentUserStats.totalPoints > 433 ? 1 : 0,
        isCurrentUser: true,
      }
    : null;

  const combined = currentEntry ? [...hydratedPeers, currentEntry] : hydratedPeers;
  return rankLeaderboard(combined);
}
