/**
 * Central authoritative IST (Asia/Kolkata) clock and competition window utilities.
 * Decade Dash runs December 1–30, 2026 (30 challenges) and concludes December 31, 2026.
 * Official daily submission window: 12:00 AM to 11:59:59 PM IST (full 24-hour day: 00:00:00–23:59:59).
 */

import { readStorage, removeStorage, STORAGE_KEYS, writeStorage } from './storage';

export const IST_TIMEZONE = 'Asia/Kolkata';
const IST_OFFSET_MS = 5.5 * 60 * 60 * 1000;

export const SEASON_CONFIG = {
  seasonLabel: 'December 2026',
  eventStartDate: '2026-12-01',
  challengeEndDate: '2026-12-30',
  eventEndDate: '2026-12-31',
  winnerAnnouncementWindow: 'First week of January 2027 (Jan 4, 2027)',
  totalChallengeDays: 30,
  totalCalendarDays: 31,
  submissionWindowStart: '00:00:00', // 12:00:00 AM IST
  submissionWindowEnd: '23:59:59',   // 11:59:59 PM IST
  submissionWindowLabel: '12:00 AM – 11:59:59 PM IST',
  submissionDeadlineLabel: '11:59 PM IST',
};

let anchorLoadRealMs = Date.now();
let serverClockSync = null;

export function setServerClockSync(serverIsoString) {
  if (!serverIsoString) {
    serverClockSync = null;
    return;
  }
  const parsedMs = new Date(serverIsoString).getTime();
  if (!Number.isNaN(parsedMs)) {
    serverClockSync = {
      serverMs: parsedMs,
      syncedAtRealMs: Date.now(),
    };
  }
}

export const DEV_TIME_PRESETS = [
  {
    id: 'before_midnight',
    label: 'Before Start',
    sublabel: 'Nov 30 • 11:58 PM IST',
    iso: '2026-11-30T23:58:00+05:30',
  },
  {
    id: 'dec1_midnight',
    label: 'Dec 1 • 12 AM',
    sublabel: 'Dec 1 • 12:00 AM IST',
    iso: '2026-12-01T00:00:00+05:30',
  },
  {
    id: 'morning_8am',
    label: 'Day 12 • 8 AM',
    sublabel: 'Dec 12 • 08:00 AM IST',
    iso: '2026-12-12T08:00:00+05:30',
  },
  {
    id: 'midday_12pm',
    label: 'Day 12 • 12 PM',
    sublabel: 'Dec 12 • 12:00 PM IST',
    iso: '2026-12-12T12:00:00+05:30',
  },
  {
    id: 'evening_6pm',
    label: 'Day 12 • 6 PM',
    sublabel: 'Dec 12 • 06:00 PM IST',
    iso: '2026-12-12T18:00:00+05:30',
  },
  {
    id: 'last_minute_2359',
    label: 'Day 12 • 11:59 PM',
    sublabel: 'Dec 12 • 11:59:30 PM IST',
    iso: '2026-12-12T23:59:30+05:30',
  },
  {
    id: 'next_day_midnight',
    label: 'Day 13 • 12 AM',
    sublabel: 'Dec 13 • 12:00 AM IST',
    iso: '2026-12-13T00:00:00+05:30',
  },
  {
    id: 'future_day18',
    label: 'Future Day 18',
    sublabel: 'Dec 18 • 09:00 AM IST',
    iso: '2026-12-18T09:00:00+05:30',
  },
  {
    id: 'after_event_end',
    label: 'After Competition',
    sublabel: 'Jan 2, 2027 • 10:00 AM IST',
    iso: '2027-01-02T10:00:00+05:30',
  },
];

export function getDevSimulatedTimeOverride() {
  return readStorage(STORAGE_KEYS.DEV_SIMULATED_TIME, null);
}

export function setDevSimulatedTimeOverride(presetIdOrNull, customIso = null) {
  anchorLoadRealMs = Date.now();
  if (!presetIdOrNull) {
    removeStorage(STORAGE_KEYS.DEV_SIMULATED_TIME);
    return null;
  }
  const preset = DEV_TIME_PRESETS.find((p) => p.id === presetIdOrNull);
  const iso = customIso || preset?.iso;
  if (!iso) return null;
  const payload = {
    presetId: presetIdOrNull,
    baseIso: iso,
    baseMs: new Date(iso).getTime(),
    setAtRealMs: Date.now(),
  };
  writeStorage(STORAGE_KEYS.DEV_SIMULATED_TIME, payload);
  return payload;
}

/**
 * Authoritative clock abstraction.
 * Uses simulated developer override if set; otherwise ticks from Dec 12 08:30 AM IST
 * (or real time if current date is inside Dec 1–31, 2026).
 */
export function getAuthoritativeNow() {
  if (serverClockSync) {
    const elapsed = Math.max(0, Date.now() - serverClockSync.syncedAtRealMs);
    return new Date(serverClockSync.serverMs + elapsed);
  }

  const override = getDevSimulatedTimeOverride();
  if (override && typeof override.baseMs === 'number') {
    const elapsed = Math.max(0, Date.now() - (override.setAtRealMs ?? anchorLoadRealMs));
    return new Date(override.baseMs + elapsed);
  }

  return new Date(Date.now());
}

/**
 * Extracts deterministic calendar & clock fields in Asia/Kolkata regardless of browser TZ.
 */
export function getISTParts(input = getAuthoritativeNow()) {
  const date = input instanceof Date ? input : new Date(input);
  const istShifted = new Date(date.getTime() + IST_OFFSET_MS);
  const year = istShifted.getUTCFullYear();
  const month = istShifted.getUTCMonth() + 1;
  const day = istShifted.getUTCDate();
  const hour = istShifted.getUTCHours();
  const minute = istShifted.getUTCMinutes();
  const second = istShifted.getUTCSeconds();

  return {
    year,
    month,
    day,
    hour,
    minute,
    second,
    dateKey: `${year}-${String(month).padStart(2, '0')}-${String(day).padStart(2, '0')}`,
    ms: date.getTime(),
  };
}

/**
 * Returns active December 2026 day (0 if before Dec 1, 1..31 inside Dec 2026).
 */
export function getCompetitionDayFromIST(now = getAuthoritativeNow()) {
  const parts = getISTParts(now);
  if (parts.year < 2026 || (parts.year === 2026 && parts.month < 12)) {
    return 0;
  }
  if (parts.year > 2026) {
    return 31;
  }
  return Math.min(Math.max(parts.day, 1), 31);
}

export function getActiveChallengeDay(now = getAuthoritativeNow()) {
  const day = getCompetitionDayFromIST(now);
  return Math.min(Math.max(day, 1), 30);
}

function parseWindowTimeToTuple(str, fallbackTuple) {
  if (!str || typeof str !== 'string') return fallbackTuple;
  const parts = str.split(':').map(Number);
  if (parts.some((n) => Number.isNaN(n)) || parts.length < 2) return fallbackTuple;
  return [parts[0], parts[1], parts[2] ?? (fallbackTuple[2] || 0)];
}

export function getConfiguredWindowTimes() {
  const settings = readStorage(STORAGE_KEYS.COMPETITION_SETTINGS, null);
  // Migrate untouched legacy noon default non-destructively to full-day 23:59:59
  const isLegacyUntouched =
    settings && settings.submissionWindowEnd === '12:00' && !settings.customWindowEdited;

  const startStr = settings?.submissionWindowStart || SEASON_CONFIG.submissionWindowStart;
  const endStr = isLegacyUntouched
    ? SEASON_CONFIG.submissionWindowEnd
    : settings?.submissionWindowEnd || SEASON_CONFIG.submissionWindowEnd;

  return {
    startStr: startStr.length === 5 ? `${startStr}:00` : startStr,
    endStr: endStr === '23:59' ? '23:59:59' : endStr.length === 5 ? `${endStr}:00` : endStr,
  };
}

export function getISTMidnightMs(year, month, day) {
  const mm = String(month).padStart(2, '0');
  const dd = String(day).padStart(2, '0');
  return new Date(`${year}-${mm}-${dd}T00:00:00.000+05:30`).getTime();
}

export function getISTDayEndMs(year, month, day) {
  const mm = String(month).padStart(2, '0');
  const dd = String(day).padStart(2, '0');
  const { endStr } = getConfiguredWindowTimes();
  const [eh, em, es] = parseWindowTimeToTuple(endStr, [23, 59, 59]);
  const hh = String(eh).padStart(2, '0');
  const min = String(em).padStart(2, '0');
  const sec = String(es).padStart(2, '0');
  return new Date(`${year}-${mm}-${dd}T${hh}:${min}:${sec}.999+05:30`).getTime();
}

export function getISTDayStartMs(year, month, day) {
  const mm = String(month).padStart(2, '0');
  const dd = String(day).padStart(2, '0');
  const { startStr } = getConfiguredWindowTimes();
  const [sh, sm, ss] = parseWindowTimeToTuple(startStr, [0, 0, 0]);
  const hh = String(sh).padStart(2, '0');
  const min = String(sm).padStart(2, '0');
  const sec = String(ss).padStart(2, '0');
  return new Date(`${year}-${mm}-${dd}T${hh}:${min}:${sec}.000+05:30`).getTime();
}

/**
 * Checks whether an ISO timestamp falls inside the competition day's IST submission window
 * (default 00:00:00.000 to 23:59:59.999 IST — inclusive of 12:00 AM through 11:59:59 PM).
 */
export function isTimestampWithinSubmissionWindow(timestampIso, targetDay) {
  if (!timestampIso || typeof targetDay !== 'number' || targetDay < 1 || targetDay > 30) {
    return false;
  }
  const tsMs = new Date(timestampIso).getTime();
  if (Number.isNaN(tsMs)) return false;

  const startMs = getISTDayStartMs(2026, 12, targetDay);
  const endMs = getISTDayEndMs(2026, 12, targetDay);
  return tsMs >= startMs && tsMs <= endMs;
}

/**
 * Returns current submission window state for the authoritative clock:
 * - 'pre_season': Before Dec 1 12:00 AM IST
 * - 'open': Today (1..30) and inside configured window (default full 24h: 00:00:00–23:59:59 IST)
 * - 'closed': Outside configured window on active day
 * - 'finale': Dec 31 or later
 */
export function getSubmissionWindowState(now = getAuthoritativeNow()) {
  const competitionDay = getCompetitionDayFromIST(now);
  if (competitionDay === 0) return 'pre_season';
  if (competitionDay >= 31) return 'finale';

  const nowMs = now.getTime();
  const startMs = getISTDayStartMs(2026, 12, competitionDay);
  const endMs = getISTDayEndMs(2026, 12, competitionDay);

  if (nowMs >= startMs && nowMs <= endMs) {
    return 'open';
  }
  return 'closed';
}

export function getDailyWindowCountdown(now = getAuthoritativeNow()) {
  const parts = getISTParts(now);
  const compDay = getCompetitionDayFromIST(now);
  if (compDay === 0) {
    const dec1Start = getISTMidnightMs(2026, 12, 1);
    return splitDuration(Math.max(0, dec1Start - parts.ms));
  }
  if (compDay >= 31) {
    return splitDuration(0);
  }
  const dayEndMs = getISTDayEndMs(2026, 12, compDay);
  return splitDuration(Math.max(0, dayEndMs - parts.ms));
}

export function getNextMidnightUnlockCountdown(now = getAuthoritativeNow()) {
  const parts = getISTParts(now);
  const nextMidnightMs = getISTMidnightMs(parts.year, parts.month, parts.day) + 86400 * 1000;
  return splitDuration(Math.max(0, nextMidnightMs - parts.ms));
}

export function getCompetitionEndRemaining(now = getAuthoritativeNow()) {
  const end = new Date('2026-12-31T23:59:59+05:30').getTime();
  return splitDuration(Math.max(0, end - now.getTime()));
}

export function splitDuration(diffMs) {
  const totalSeconds = Math.floor(diffMs / 1000);
  const days = Math.floor(totalSeconds / 86400);
  const hours = Math.floor((totalSeconds % 86400) / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = totalSeconds % 60;
  return {
    totalMs: diffMs,
    days,
    hours,
    minutes,
    seconds,
    isExpired: diffMs <= 0,
  };
}

export function getDecDateString(dayNumber) {
  return `2026-12-${String(dayNumber).padStart(2, '0')}`;
}

export function formatDecDisplayDate(dayNumber, options = { short: false }) {
  const date = new Date(2026, 11, dayNumber);
  return date.toLocaleDateString('en-US', {
    weekday: options.short ? undefined : 'short',
    month: options.short ? 'short' : 'long',
    day: 'numeric',
    year: options.short ? undefined : 'numeric',
  });
}

export function getDecemberFirstWeekdayOffset() {
  return new Date(2026, 11, 1).getDay();
}

export function formatISTTimeString(isoOrDate) {
  if (!isoOrDate) return '—';
  const date = isoOrDate instanceof Date ? isoOrDate : new Date(isoOrDate);
  if (Number.isNaN(date.getTime())) return String(isoOrDate);
  return new Intl.DateTimeFormat('en-US', {
    timeZone: IST_TIMEZONE,
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
    hour12: true,
  }).format(date);
}

export function formatISTClockOnly(isoOrDate) {
  const date = isoOrDate instanceof Date ? isoOrDate : new Date(isoOrDate);
  return new Intl.DateTimeFormat('en-US', {
    timeZone: IST_TIMEZONE,
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: true,
  }).format(date);
}

export function formatCountdownClock(duration) {
  const pad = (n) => String(n).padStart(2, '0');
  if (duration.days > 0) {
    return `${duration.days}d ${pad(duration.hours)}h ${pad(duration.minutes)}m`;
  }
  return `${pad(duration.hours)}h ${pad(duration.minutes)}m ${pad(duration.seconds)}s`;
}

export const getCurrentEventNow = getAuthoritativeNow;
export const getCurrentChallengeDay = getCompetitionDayFromIST;
export const formatTimestamp = formatISTTimeString;
