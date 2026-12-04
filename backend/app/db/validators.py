import re
from typing import Any

HH_MM_PATTERN = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")

DEFAULT_CODING_TIME_BONUS_TIERS: list[dict[str, Any]] = [
    {
        "id": "tier-15m",
        "min_seconds": 0,
        "max_seconds": 900,
        "bonus": 10,
        "label": "0–15 min",
    },
    {
        "id": "tier-30m",
        "min_seconds": 901,
        "max_seconds": 1800,
        "bonus": 8,
        "label": ">15–30 min",
    },
    {
        "id": "tier-45m",
        "min_seconds": 1801,
        "max_seconds": 2700,
        "bonus": 6,
        "label": ">30–45 min",
    },
    {
        "id": "tier-60m",
        "min_seconds": 2701,
        "max_seconds": 3600,
        "bonus": 4,
        "label": ">45–60 min",
    },
    {
        "id": "tier-90m",
        "min_seconds": 3601,
        "max_seconds": 5400,
        "bonus": 2,
        "label": ">60–90 min",
    },
    {
        "id": "tier-over",
        "min_seconds": 5401,
        "max_seconds": None,
        "bonus": 0,
        "label": ">90 min",
    },
]


def parse_hhmm_to_minutes(value: str) -> int:
    """Convert HH:MM (24-hour) to minute offset 0..1439, raising ValueError if invalid."""
    if not isinstance(value, str):
        raise ValueError("Time value must be a string in HH:MM format.")
    match = HH_MM_PATTERN.match(value.strip())
    if not match:
        raise ValueError(f"Invalid HH:MM time format: {value!r}")
    hours, minutes = int(match.group(1)), int(match.group(2))
    return hours * 60 + minutes


def validate_time_bonus_intervals_config(intervals: Any, *, require_full_day: bool = False) -> list[dict]:
    """Legacy interval container sanitizer; old hourly bonus scoring has been discontinued."""
    if intervals is None:
        return []
    if not isinstance(intervals, list):
        raise ValueError("time_bonus_intervals_json must be a list.")
    _ = require_full_day
    return [dict(item) for item in intervals if isinstance(item, dict)]


def _format_tier_label(min_sec: int, max_sec: int | None) -> str:
    if min_sec == 0 and max_sec is not None and max_sec % 60 == 0:
        return f"0–{max_sec // 60} min"
    if max_sec is None:
        prev_min = max(0, (min_sec - 1) // 60)
        return f">{prev_min} min"
    low_m = max(0, (min_sec - 1) // 60)
    high_m = (max_sec + 59) // 60
    return f">{low_m}–{high_m} min" if min_sec > 0 else f"0–{high_m} min"


def validate_coding_time_bonus_tiers_config(tiers: Any) -> list[dict]:
    """
    Validate disjoint, contiguous coding active-time bonus tiers in seconds.
    Rules:
    - Non-empty list
    - Each tier has integer min_seconds >= 0, optional integer max_seconds >= min_seconds, integer bonus >= 0
    - Sorted by min_seconds: first tier must start at 0 seconds
    - Intermediate tiers must have non-null max_seconds and next.min_seconds == prev.max_seconds + 1 (no overlaps, no gaps)
    - Open-ended tier (max_seconds=None) is allowed only as the final tier
    """
    if not isinstance(tiers, list) or len(tiers) == 0:
        raise ValueError("coding_time_bonus_tiers must contain at least one active-time tier.")

    cleaned: list[dict[str, Any]] = []
    for idx, raw in enumerate(tiers):
        if not isinstance(raw, dict):
            raise ValueError(f"Tier at index {idx} must be an object.")
        min_s = raw.get("min_seconds")
        max_s = raw.get("max_seconds")
        bonus = raw.get("bonus")

        if not isinstance(min_s, int) or isinstance(min_s, bool) or min_s < 0:
            raise ValueError(f"Tier {idx + 1}: min_seconds must be a non-negative integer.")
        if max_s is not None:
            if not isinstance(max_s, int) or isinstance(max_s, bool) or max_s < min_s:
                raise ValueError(
                    f"Tier {idx + 1}: max_seconds must be >= min_seconds ({min_s})."
                )
        if not isinstance(bonus, int) or isinstance(bonus, bool) or bonus < 0 or bonus > 10000:
            raise ValueError(f"Tier {idx + 1}: bonus must be an integer between 0 and 10000.")

        label = str(raw.get("label") or "").strip() or _format_tier_label(min_s, max_s)
        tier_id = str(raw.get("id") or "").strip() or f"tier-{idx + 1}"
        cleaned.append(
            {
                "id": tier_id,
                "min_seconds": min_s,
                "max_seconds": max_s,
                "bonus": bonus,
                "label": label,
            }
        )

    cleaned.sort(key=lambda item: (item["min_seconds"], item["max_seconds"] or 10**12))
    if cleaned[0]["min_seconds"] != 0:
        raise ValueError("First coding active-time tier must begin at 0 seconds (0 min).")

    for i in range(len(cleaned) - 1):
        cur = cleaned[i]
        nxt = cleaned[i + 1]
        if cur["max_seconds"] is None:
            raise ValueError(
                f"Overlapping range: open-ended tier '{cur['label']}' cannot be followed by '{nxt['label']}'."
            )
        expected_next = cur["max_seconds"] + 1
        if nxt["min_seconds"] < expected_next:
            raise ValueError(
                f"Overlapping coding-time bonus tiers: '{cur['label']}' and '{nxt['label']}'."
            )
        if nxt["min_seconds"] > expected_next:
            raise ValueError(
                f"Gap detected between '{cur['label']}' and '{nxt['label']}' "
                f"(expected next tier to start at {expected_next}s)."
            )

    return cleaned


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
