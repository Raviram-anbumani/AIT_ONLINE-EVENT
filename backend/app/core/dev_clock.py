"""
Isolated development/testing clock simulation controller.
Disabled by default and strictly unavailable when ENVIRONMENT == 'production'.
"""

from datetime import datetime, timezone
from threading import Lock

from fastapi import HTTPException, status

from app.core.config import Settings
from app.core.time_ist import ensure_utc, get_authoritative_now_utc, to_ist

_lock = Lock()
_simulated_base_utc: datetime | None = None
_set_at_real_utc: datetime | None = None


def get_effective_now_utc(settings: Settings) -> datetime:
    """
    Return the authoritative server UTC time by default.
    Only returns a simulated timestamp when `settings.allow_dev_clock_override`
    is True AND a Super Admin has explicitly activated simulation.
    """
    real_now = get_authoritative_now_utc()
    if not settings.allow_dev_clock_override:
        return real_now

    with _lock:
        if _simulated_base_utc is None or _set_at_real_utc is None:
            return real_now
        elapsed = real_now - _set_at_real_utc
        if elapsed.total_seconds() < 0:
            return _simulated_base_utc
        return _simulated_base_utc + elapsed


def set_simulated_now(
    *,
    target_dt: datetime | None,
    settings: Settings,
) -> dict:
    """Activate or reset the isolated dev clock. Blocked in production."""
    if not settings.allow_dev_clock_override:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Time simulation is disabled in production.",
        )

    global _simulated_base_utc, _set_at_real_utc
    real_now = get_authoritative_now_utc()
    with _lock:
        if target_dt is None:
            _simulated_base_utc = None
            _set_at_real_utc = None
        else:
            _simulated_base_utc = ensure_utc(target_dt).astimezone(timezone.utc)
            _set_at_real_utc = real_now

    return get_dev_clock_status(settings)


def get_dev_clock_status(settings: Settings) -> dict:
    real_now = get_authoritative_now_utc()
    effective = get_effective_now_utc(settings)
    with _lock:
        active = bool(settings.allow_dev_clock_override and _simulated_base_utc is not None)
    return {
        "enabled_in_env": settings.allow_dev_clock_override,
        "active": active,
        "effective_now_ist": to_ist(effective).isoformat(),
        "server_now_ist": to_ist(real_now).isoformat(),
    }
