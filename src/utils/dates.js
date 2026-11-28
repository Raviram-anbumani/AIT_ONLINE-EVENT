/**
 * Central authoritative IST (Asia/Kolkata) clock and competition window utilities.
 * Decade Dash runs December 1–30, 2026 (30 challenges) and concludes December 31, 2026.
 * Official daily submission window: 12:00 AM to 11:59:59 PM IST (full 24-hour day: 00:00:00–23:59:59).
 */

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
  submissionWindowStart: '00:00:00',
  submissionWindowEnd: '23:59:59',
  submissionWindowLabel: '12:00 AM – 11:59:59 PM IST',
  submissionDeadlineLabel: '11:59 PM IST',
};

let serverClockSync = null;
let serverCompetitionRange = {
  startDate: '2026-12-01',
  endDate: '2026-12-30',
  conclusionDate: '2026-12-31',
  totalDays: 30,
};

function parseYMD(dateStr, fallback) {
  if (!dateStr || typeof dateStr !== 'string') return fallback;
  const parts = dateStr.split('-').map(Number);
  if (parts.length !== 3 || parts.some((n) => Number.isNaN(n))) return fallback;
  return { year: parts[0], month: parts[1], day: parts[2] };
}

function getDatePartsForCompetitionDay(dayNumber) {
  const base = parseYMD(serverCompetitionRange.startDate, { year: 2026, month: 12, day: 1 });
  const d = new Date(Date.UTC(base.year, base.month - 1, base.day + (Number(dayNumber) - 1)));
  return {
    year: d.getUTCFullYear(),
    month: d.getUTCMonth() + 1,
    day: d.getUTCDate(),
    iso: d.toISOString().slice(0, 10),
  };
}

export function setServerCompetitionDates({ startDate, endDate, conclusionDate } = {}) {
  const start = startDate || serverCompetitionRange.startDate;
  const end = endDate || serverCompetitionRange.endDate;
  const conclusion = conclusionDate || end || serverCompetitionRange.conclusionDate;
  const sMs = new Date(`${start}T00:00:00Z`).getTime();
  const eMs = new Date(`${end}T00:00:00Z`).getTime();
  const totalDays =
    !Number.isNaN(sMs) && !Number.isNaN(eMs) && eMs >= sMs
      ? Math.round((eMs - sMs) / 86400000) + 1
      : 30;
  serverCompetitionRange = {
    startDate: start,
    endDate: end,
    conclusionDate: conclusion,
    totalDays,
  };
}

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

export function getAuthoritativeNow() {
  if (serverClockSync) {
    const elapsed = Math.max(0, Date.now() - serverClockSync.syncedAtRealMs);
    return new Date(serverClockSync.serverMs + elapsed);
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
 * Returns active competition day relative to synced competition startDate/endDate
 * (0 if before startDate, 1..totalDays during season, totalDays + 1 if after endDate).
 */
export function getCompetitionDayFromIST(now = getAuthoritativeNow()) {
  const parts = getISTParts(now);
  const start = parseYMD(serverCompetitionRange.startDate, { year: 2026, month: 12, day: 1 });
  const startUtc = Date.UTC(start.year, start.month - 1, start.day);
  const todayUtc = Date.UTC(parts.year, parts.month - 1, parts.day);
  const diffDays = Math.round((todayUtc - startUtc) / 86400000) + 1;
  if (diffDays < 1) return 0;
  if (diffDays > serverCompetitionRange.totalDays) return serverCompetitionRange.totalDays + 1;
  return diffDays;
}

export function getActiveChallengeDay(now = getAuthoritativeNow()) {
  const day = getCompetitionDayFromIST(now);
  return Math.min(Math.max(day, 1), serverCompetitionRange.totalDays || 30);
}

function parseWindowTimeToTuple(str, fallbackTuple) {
  if (!str || typeof str !== 'string') return fallbackTuple;
  const parts = str.split(':').map(Number);
  if (parts.some((n) => Number.isNaN(n)) || parts.length < 2) return fallbackTuple;
  return [parts[0], parts[1], parts[2] ?? (fallbackTuple[2] || 0)];
}

export function getConfiguredWindowTimes() {
  return {
    startStr: SEASON_CONFIG.submissionWindowStart,
    endStr: SEASON_CONFIG.submissionWindowEnd,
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
  const maxDay = serverCompetitionRange.totalDays || 30;
  if (!timestampIso || typeof targetDay !== 'number' || targetDay < 1 || targetDay > maxDay) {
    return false;
  }
  const tsMs = new Date(timestampIso).getTime();
  if (Number.isNaN(tsMs)) return false;

  const { year, month, day } = getDatePartsForCompetitionDay(targetDay);
  const startMs = getISTDayStartMs(year, month, day);
  const endMs = getISTDayEndMs(year, month, day);
  return tsMs >= startMs && tsMs <= endMs;
}

/**
 * Returns current submission window state for the authoritative clock:
 * - 'pre_season': Before startDate 12:00 AM IST
 * - 'open': Today (1..totalDays) and inside configured window (00:00:00–23:59:59 IST)
 * - 'closed': Outside configured window on active day
 * - 'finale': After endDate
 */
export function getSubmissionWindowState(now = getAuthoritativeNow()) {
  const competitionDay = getCompetitionDayFromIST(now);
  const maxDay = serverCompetitionRange.totalDays || 30;
  if (competitionDay === 0) return 'pre_season';
  if (competitionDay > maxDay) return 'finale';

  const { year, month, day } = getDatePartsForCompetitionDay(competitionDay);
  const nowMs = now.getTime();
  const startMs = getISTDayStartMs(year, month, day);
  const endMs = getISTDayEndMs(year, month, day);

  if (nowMs >= startMs && nowMs <= endMs) {
    return 'open';
  }
  return 'closed';
}

export function getDailyWindowCountdown(now = getAuthoritativeNow()) {
  const parts = getISTParts(now);
  const compDay = getCompetitionDayFromIST(now);
  const maxDay = serverCompetitionRange.totalDays || 30;
  if (compDay === 0) {
    const start = parseYMD(serverCompetitionRange.startDate, { year: 2026, month: 12, day: 1 });
    const startMs = getISTMidnightMs(start.year, start.month, start.day);
    return splitDuration(Math.max(0, startMs - parts.ms));
  }
  if (compDay > maxDay) {
    return splitDuration(0);
  }
  const { year, month, day } = getDatePartsForCompetitionDay(compDay);
  const dayEndMs = getISTDayEndMs(year, month, day);
  return splitDuration(Math.max(0, dayEndMs - parts.ms));
}

export function getNextMidnightUnlockCountdown(now = getAuthoritativeNow()) {
  const parts = getISTParts(now);
  const nextMidnightMs = getISTMidnightMs(parts.year, parts.month, parts.day) + 86400 * 1000;
  return splitDuration(Math.max(0, nextMidnightMs - parts.ms));
}

export function getCompetitionCountdownSummary(now = getAuthoritativeNow(), rangeOverride = null) {
  const startStr = rangeOverride?.startDate ?? serverCompetitionRange.startDate;
  const endStr = rangeOverride?.endDate ?? serverCompetitionRange.endDate;
  const startParts = parseYMD(startStr, null);
  const endParts = parseYMD(endStr, null);
  if (!startParts || !endParts) {
    return {
      phase: 'invalid',
      label: 'Competition Dates Unavailable',
      targetDate: null,
      targetDateFormatted: '—',
      duration: splitDuration(0),
      endDuration: splitDuration(0),
      isEnded: false,
    };
  }

  const startMs = getISTMidnightMs(startParts.year, startParts.month, startParts.day);
  const endIsoDate = `${endParts.year}-${String(endParts.month).padStart(2, '0')}-${String(endParts.day).padStart(2, '0')}`;
  const endMs = new Date(`${endIsoDate}T23:59:59+05:30`).getTime();
  const nowDate = now instanceof Date ? now : new Date(now);
  const nowMs = Number.isNaN(nowDate.getTime()) ? Date.now() : nowDate.getTime();
  const endRemaining = splitDuration(Math.max(0, endMs - nowMs));

  if (nowMs < startMs) {
    return {
      phase: 'upcoming',
      label: 'Competition Starts In',
      targetDate: startStr,
      targetDateFormatted: formatCalendarCardDate(startStr),
      duration: splitDuration(Math.max(0, startMs - nowMs)),
      endDuration: endRemaining,
      isEnded: false,
    };
  }
  if (nowMs <= endMs) {
    return {
      phase: 'active',
      label: 'Competition Ends',
      targetDate: endStr,
      targetDateFormatted: formatCalendarCardDate(endStr),
      duration: endRemaining,
      endDuration: endRemaining,
      isEnded: false,
    };
  }
  return {
    phase: 'ended',
    label: 'Competition Ended',
    targetDate: endStr,
    targetDateFormatted: formatCalendarCardDate(endStr),
    duration: splitDuration(0),
    endDuration: splitDuration(0),
    isEnded: true,
  };
}

export function getCompetitionEndRemaining(now = getAuthoritativeNow(), rangeOverride = null) {
  return getCompetitionCountdownSummary(now, rangeOverride).duration;
}

export function formatCompetitionCountdownText(summaryOrDuration) {
  if (summaryOrDuration && typeof summaryOrDuration === 'object' && 'phase' in summaryOrDuration) {
    if (summaryOrDuration.phase === 'ended' || summaryOrDuration.isEnded) {
      return 'Competition Ended';
    }
    if (summaryOrDuration.phase === 'invalid') {
      return '—';
    }
    return formatCountdownClock(summaryOrDuration.duration);
  }
  return formatCountdownClock(summaryOrDuration || splitDuration(0));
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

const SHORT_MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const LONG_MONTHS = [
  'January',
  'February',
  'March',
  'April',
  'May',
  'June',
  'July',
  'August',
  'September',
  'October',
  'November',
  'December',
];
const SHORT_WEEKDAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];

export function resolveCompetitionCalendarDate(dayNumber, explicitDateStr = null) {
  if (explicitDateStr && typeof explicitDateStr === 'string') {
    const parsed = parseYMD(explicitDateStr, null);
    if (parsed) {
      return {
        year: parsed.year,
        month: parsed.month,
        day: parsed.day,
        iso: `${parsed.year}-${String(parsed.month).padStart(2, '0')}-${String(parsed.day).padStart(2, '0')}`,
      };
    }
  }
  return getDatePartsForCompetitionDay(dayNumber);
}

export function formatCalendarCardDate(dateStrOrDay, fallbackDayNumber = null) {
  let parts;
  if (typeof dateStrOrDay === 'string' && dateStrOrDay.includes('-')) {
    parts = resolveCompetitionCalendarDate(fallbackDayNumber ?? 1, dateStrOrDay);
  } else {
    const dayNum = Number(dateStrOrDay ?? fallbackDayNumber ?? 1);
    parts = resolveCompetitionCalendarDate(Number.isNaN(dayNum) ? 1 : dayNum);
  }
  const dd = String(parts.day).padStart(2, '0');
  const mmm = SHORT_MONTHS[parts.month - 1] || 'Dec';
  return `${dd} ${mmm} ${parts.year}`;
}

export function getDecDateString(dayNumber) {
  return getDatePartsForCompetitionDay(dayNumber).iso;
}

export function formatDecDisplayDate(dayNumber, options = { short: false }, explicitDateStr = null) {
  const { year, month, day } = resolveCompetitionCalendarDate(dayNumber, explicitDateStr);
  if (options.short) {
    return `${String(day).padStart(2, '0')} ${SHORT_MONTHS[month - 1]} ${year}`;
  }
  const weekdayIdx = new Date(Date.UTC(year, month - 1, day)).getUTCDay();
  const weekday = SHORT_WEEKDAYS[weekdayIdx] || '';
  const monthName = LONG_MONTHS[month - 1] || '';
  return `${weekday}, ${monthName} ${day}, ${year}`;
}

export function getDecemberFirstWeekdayOffset() {
  const start = parseYMD(serverCompetitionRange.startDate, { year: 2026, month: 12, day: 1 });
  return new Date(Date.UTC(start.year, start.month - 1, 1)).getUTCDay();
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

export function getCalendarStartWeekdayOffset(dateStr, fallbackDayNumber = 1) {
  const parts = resolveCompetitionCalendarDate(fallbackDayNumber, dateStr);
  return new Date(Date.UTC(parts.year, parts.month - 1, parts.day)).getUTCDay();
}

export function getMonthFirstWeekdayOffset(dateStr) {
  return getCalendarStartWeekdayOffset(dateStr, 1);
}

export const getCurrentEventNow = getAuthoritativeNow;
export const getCurrentChallengeDay = getCompetitionDayFromIST;
export const formatTimestamp = formatISTTimeString;
