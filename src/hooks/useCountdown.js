import { useCallback, useEffect, useState } from 'react';
import {
  getAuthoritativeNow,
  getCompetitionDayFromIST,
  getCompetitionEndRemaining,
  getDailyWindowCountdown,
  getISTParts,
  getNextMidnightUnlockCountdown,
  getSubmissionWindowState,
} from '../utils/dates';

export const CLOCK_UPDATE_EVENT = 'decdash-clock-updated';

export function notifyClockUpdated() {
  window.dispatchEvent(new CustomEvent(CLOCK_UPDATE_EVENT));
}

function buildSnapshot() {
  const now = getAuthoritativeNow();
  const istParts = getISTParts(now);
  const currentCompDay = getCompetitionDayFromIST(now);
  const windowState = getSubmissionWindowState(now);
  return {
    now,
    istParts,
    currentCompDay,
    windowState,
    dailyWindowRemaining: getDailyWindowCountdown(now),
    nextUnlockRemaining: getNextMidnightUnlockCountdown(now),
    competitionRemaining: getCompetitionEndRemaining(now),
  };
}

export function useCountdown() {
  const [tick, setTick] = useState(buildSnapshot);

  const refreshClock = useCallback(() => {
    setTick(buildSnapshot());
  }, []);

  useEffect(() => {
    const timer = window.setInterval(refreshClock, 1000);
    window.addEventListener(CLOCK_UPDATE_EVENT, refreshClock);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener(CLOCK_UPDATE_EVENT, refreshClock);
    };
  }, [refreshClock]);

  return tick;
}
