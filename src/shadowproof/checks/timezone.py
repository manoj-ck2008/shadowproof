"""Global offline IANA timezone resolution using tzfpy and zoneinfo."""

from datetime import datetime, tzinfo
from zoneinfo import ZoneInfo

from shadowproof.checks.common import IST


def resolve_local_tz(
    lat: float | None,
    lon: float | None,
    fallback_tz: str = "Asia/Kolkata",
) -> tuple[tzinfo, str, bool]:
    """Resolve local timezone from GPS coordinates offline via tzfpy.

    Returns (tzinfo, tz_name, resolved_from_gps).
    """
    if lat is not None and lon is not None:
        try:
            import tzfpy

            iana = tzfpy.get_tz(float(lon), float(lat))
            if iana:
                return ZoneInfo(iana), iana, True
        except Exception:
            pass

    try:
        return ZoneInfo(fallback_tz), fallback_tz, False
    except Exception:
        return IST, "Asia/Kolkata", False


def format_tz_offset(dt_aware: datetime) -> str:
    """Format a timezone-aware datetime offset such as '+05:30' or '+01:00'."""
    off = dt_aware.utcoffset()
    if off is None:
        return "+00:00"
    total_min = int(off.total_seconds() // 60)
    sign = "+" if total_min >= 0 else "-"
    total_min = abs(total_min)
    return f"{sign}{total_min // 60:02d}:{total_min % 60:02d}"
