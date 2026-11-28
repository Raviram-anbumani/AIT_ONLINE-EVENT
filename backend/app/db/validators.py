import re
from typing import Any

HH_MM_PATTERN = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")


def parse_hhmm_to_minutes(value: str) -> int:
    """Convert HH:MM (24-hour) to minute offset 0..1439, raising ValueError if invalid."""
    if not isinstance(value, str):
        raise ValueError("Time value must be a string in HH:MM format.")
    match = HH_MM_PATTERN.match(value.strip())
    if not match:
        raise ValueError(f"Invalid HH:MM time format: {value!r}")
    hours, minutes = int(match.group(1)), int(match.group(2))
    return hours * 60 + minutes


def validate_time_bonus_intervals_config(intervals: Any, *, require_full_day: bool = True) -> list[dict]:
    """Validate non-overlapping, valid time-bonus intervals (and full 24h contiguous coverage by default)."""
    if not isinstance(intervals, list) or len(intervals) == 0:
        raise ValueError("time_bonus_intervals_json must be a non-empty list.")

    parsed: list[tuple[int, int, dict]] = []
    for idx, item in enumerate(intervals):
        if not isinstance(item, dict):
            raise ValueError(f"Interval at index {idx} must be an object.")
        start_str = item.get("startTime")
        end_str = item.get("endTime")
        bonus = item.get("bonus")
        start_min = parse_hhmm_to_minutes(str(start_str))
        end_min = parse_hhmm_to_minutes(str(end_str))
        if start_min > end_min:
            raise ValueError(f"Interval {start_str}–{end_str} has startTime after endTime.")
        if not isinstance(bonus, int) or isinstance(bonus, bool) or bonus < 0:
            raise ValueError(f"Interval {start_str}–{end_str} must have non-negative integer bonus.")
        parsed.append((start_min, end_min, dict(item)))

    parsed.sort(key=lambda entry: entry[0])
    for i in range(1, len(parsed)):
        prev_start, prev_end, _ = parsed[i - 1]
        cur_start, cur_end, _ = parsed[i]
        if cur_start <= prev_end:
            raise ValueError(
                f"Overlapping time bonus intervals: {prev_start}..{prev_end} and {cur_start}..{cur_end}."
            )
        if require_full_day and cur_start != prev_end + 1:
            raise ValueError(
                f"Gap detected between minute {prev_end} and minute {cur_start} in 24-hour bonus schedule."
            )

    if require_full_day:
        if parsed[0][0] != 0 or parsed[-1][1] != 1439:
            raise ValueError(
                "24-hour time bonus schedule must cover 00:00 through 23:59 contiguously."
            )

    return [entry[2] for entry in parsed]


def validate_streak_milestones_config(milestones: Any) -> list[dict]:
    """Validate streak milestone definitions."""
    if not isinstance(milestones, list) or len(milestones) == 0:
        raise ValueError("streak_milestones_json must be a non-empty list.")

    seen_days: set[int] = set()
    cleaned: list[dict] = []
    for item in milestones:
        if not isinstance(item, dict):
            raise ValueError("Each streak milestone must be an object.")
        days = item.get("days")
        bonus = item.get("bonus")
        if not isinstance(days, int) or isinstance(days, bool) or days < 1 or days > 365:
            raise ValueError(f"Invalid streak milestone days: {days!r}")
        if not isinstance(bonus, int) or isinstance(bonus, bool) or bonus < 0:
            raise ValueError(f"Invalid streak milestone bonus: {bonus!r}")
        if days in seen_days:
            raise ValueError(f"Duplicate streak milestone day count: {days}")
        seen_days.add(days)
        cleaned.append(dict(item))

    cleaned.sort(key=lambda m: m["days"])
    return cleaned
