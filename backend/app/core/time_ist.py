from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


@dataclass(frozen=True, slots=True)
class CompetitionContext:
    """Authoritative competition schedule & daily submission-window snapshot."""

    competition_name: str
    tagline: str
    start_date: date
    end_date: date
    conclusion_date: date
    winner_announcement_period: str
    timezone_name: str
    submission_window_start: time
    submission_window_end: time
    status: str  # "upcoming" | "active" | "completed"
    total_days: int
    current_day: int
    completed_days: int
    today_local: date
    now_utc: datetime
    now_local: datetime
    visible_max_date: date | None
    visible_max_day: int
    is_submission_window_open: bool
    window_opens_at_local: datetime | None
    window_closes_at_exclusive_local: datetime | None
    window_display_close_local: datetime | None
    remaining_seconds: int


def get_authoritative_now_utc() -> datetime:
    """Return authoritative UTC timestamp from server clock."""
    return datetime.now(timezone.utc)


def ensure_utc(dt: datetime) -> datetime:
    """Normalize any datetime into timezone-aware UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def get_zone(tz_name: str | None = None) -> ZoneInfo:
    """Resolve competition timezone (defaults to Asia/Kolkata)."""
    cleaned = (tz_name or "").strip()
    return ZoneInfo(cleaned or "Asia/Kolkata")


def to_competition_tz(dt: datetime, tz_name: str = "Asia/Kolkata") -> datetime:
    """Convert any aware or UTC-assumed datetime into the competition timezone."""
    return ensure_utc(dt).astimezone(get_zone(tz_name))


def to_ist(dt: datetime) -> datetime:
    """Convert any aware or UTC-assumed datetime into Asia/Kolkata."""
    return ensure_utc(dt).astimezone(IST)


def get_submission_window_bounds(
    target_date: date,
    *,
    window_start: time = time(0, 0, 0),
    window_end: time = time(23, 59, 59),
    tz_name: str = "Asia/Kolkata",
) -> tuple[datetime, datetime, datetime, datetime, datetime]:
    """
    Compute [start, exclusive_end) submission window bounds for target_date.

    For the full-day rule (00:00:00 through 23:59:59), the exclusive closing bound is
    exact next-day midnight `target_date + 1 day at 00:00:00` so every sub-second instant
    inside 23:59:59.* belongs to the day and 00:00:00 next day is strictly excluded.
    """
    tz = get_zone(tz_name)
    start_local = datetime.combine(target_date, window_start, tzinfo=tz)
    next_day_midnight = datetime.combine(
        target_date + timedelta(days=1), time(0, 0, 0), tzinfo=tz
    )
    if window_end >= time(23, 59, 59):
        end_exclusive_local = next_day_midnight
    else:
        end_exclusive_local = datetime.combine(target_date, window_end, tzinfo=tz) + timedelta(
            seconds=1
        )
    display_close_local = datetime.combine(target_date, window_end, tzinfo=tz)
    return (
        ensure_utc(start_local),
        ensure_utc(end_exclusive_local),
        start_local,
        end_exclusive_local,
        display_close_local,
    )


def is_within_submission_window(
    ts_utc: datetime,
    target_date: date,
    *,
    window_start: time = time(0, 0, 0),
    window_end: time = time(23, 59, 59),
    tz_name: str = "Asia/Kolkata",
) -> bool:
    """Return True iff ts_utc lies inside [competition_day_start, exclusive_next_day_start)."""
    start_utc, end_exclusive_utc, _, _, _ = get_submission_window_bounds(
        target_date,
        window_start=window_start,
        window_end=window_end,
        tz_name=tz_name,
    )
    normalized = ensure_utc(ts_utc)
    return start_utc <= normalized < end_exclusive_utc


def compute_competition_context(
    comp_settings,
    now_utc: datetime | None = None,
) -> CompetitionContext:
    """Resolve authoritative competition status, day index, visibility cutoff, and window."""
    authoritative_utc = ensure_utc(now_utc or get_authoritative_now_utc())
    tz_name = getattr(comp_settings, "timezone", None) or "Asia/Kolkata"
    now_local = to_competition_tz(authoritative_utc, tz_name)
    today_local = now_local.date()

    start_date: date = comp_settings.start_date
    end_date: date = comp_settings.end_date
    total_days = max(1, (end_date - start_date).days + 1)
    win_start: time = comp_settings.submission_window_start
    win_end: time = comp_settings.submission_window_end

    if comp_settings.event_status == "setup" or today_local < start_date:
        status = "upcoming"
        current_day = 0
        completed_days = 0
        visible_max_date = None
        visible_max_day = 0
        is_window_open = False
        win_open_local = None
        win_close_excl_local = None
        win_display_close_local = None
        remaining_seconds = 0
    elif comp_settings.event_status == "completed" or today_local > end_date:
        status = "completed"
        current_day = total_days
        completed_days = total_days
        visible_max_date = end_date
        visible_max_day = total_days
        is_window_open = False
        win_open_local = None
        win_close_excl_local = None
        win_display_close_local = None
        remaining_seconds = 0
    else:
        status = "active"
        current_day = (today_local - start_date).days + 1
        completed_days = max(0, current_day - 1)
        visible_max_date = today_local
        visible_max_day = current_day
        start_utc, end_excl_utc, win_open_local, win_close_excl_local, win_display_close_local = (
            get_submission_window_bounds(
                today_local,
                window_start=win_start,
                window_end=win_end,
                tz_name=tz_name,
            )
        )
        is_window_open = start_utc <= authoritative_utc < end_excl_utc
        remaining_seconds = (
            max(0, int((end_excl_utc - authoritative_utc).total_seconds()))
            if is_window_open
            else 0
        )

    return CompetitionContext(
        competition_name=comp_settings.competition_name,
        tagline=comp_settings.tagline,
        start_date=start_date,
        end_date=end_date,
        conclusion_date=comp_settings.conclusion_date,
        winner_announcement_period=comp_settings.winner_announcement_period,
        timezone_name=tz_name,
        submission_window_start=win_start,
        submission_window_end=win_end,
        status=status,
        total_days=total_days,
        current_day=current_day,
        completed_days=completed_days,
        today_local=today_local,
        now_utc=authoritative_utc,
        now_local=now_local,
        visible_max_date=visible_max_date,
        visible_max_day=visible_max_day,
        is_submission_window_open=is_window_open,
        window_opens_at_local=win_open_local,
        window_closes_at_exclusive_local=win_close_excl_local,
        window_display_close_local=win_display_close_local,
        remaining_seconds=remaining_seconds,
    )
