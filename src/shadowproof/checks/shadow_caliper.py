"""Perspective-honest 3-point Shadow Caliper geometry helper.

Caliper outputs are strictly analyst inspection overlays ('info' or 'warn'), never 'fail'.
"""

import math
from typing import Any


def evaluate_shadow_caliper(
    base_xy: tuple[float, float],
    top_xy: tuple[float, float],
    tip_xy: tuple[float, float],
    sun_curve: list[list[float]],
    uncertainty_deg: float = 10.0,
    claimed_elev_deg: float | None = None,
) -> dict[str, Any]:
    """Compute conservative solar elevation interval from a 3-point object + shadow measurement."""
    obj_h = math.hypot(top_xy[0] - base_xy[0], top_xy[1] - base_xy[1])
    shad_len = math.hypot(tip_xy[0] - base_xy[0], tip_xy[1] - base_xy[1])

    if obj_h <= 1e-6 or shad_len <= 1e-6:
        return {
            "valid": False,
            "status": "info",
            "reason": "Object height and shadow length must both be positive.",
            "compatible_windows": [],
        }

    elev_raw = math.degrees(math.atan2(obj_h, shad_len))
    elev_min = max(0.0, elev_raw - uncertainty_deg)
    elev_max = min(90.0, elev_raw + uncertainty_deg)

    # Extract contiguous compatible time windows from sun_curve ([minute, elev, ...])
    windows: list[dict[str, Any]] = []
    current_start: int | None = None
    last_min: int | None = None

    for pt in sun_curve:
        if not isinstance(pt, (list, tuple)) or len(pt) < 2:
            continue
        minute = int(pt[0])
        elev = float(pt[1])
        if elev_min <= elev <= elev_max:
            if current_start is None:
                current_start = minute
            last_min = minute
        else:
            if current_start is not None and last_min is not None:
                windows.append(
                    {
                        "start_minute": current_start,
                        "end_minute": last_min,
                        "start_hhmm": f"{current_start // 60:02d}:{current_start % 60:02d}",
                        "end_hhmm": f"{last_min // 60:02d}:{last_min % 60:02d}",
                    }
                )
                current_start = None
                last_min = None

    if current_start is not None and last_min is not None:
        windows.append(
            {
                "start_minute": current_start,
                "end_minute": last_min,
                "start_hhmm": f"{current_start // 60:02d}:{current_start % 60:02d}",
                "end_hhmm": f"{last_min // 60:02d}:{last_min % 60:02d}",
            }
        )

    status = "info"
    if claimed_elev_deg is not None and not (elev_min <= claimed_elev_deg <= elev_max):
        status = "warn"

    return {
        "valid": True,
        "status": status,
        "object_px": round(obj_h, 2),
        "shadow_px": round(shad_len, 2),
        "ratio_l_over_h": round(shad_len / obj_h, 3),
        "elev_raw_deg": round(elev_raw, 2),
        "uncertainty_deg": uncertainty_deg,
        "elev_band_deg": [round(elev_min, 2), round(elev_max, 2)],
        "compatible_windows": windows,
        "note": "Monocular 2D shadow measurements carry camera-pitch and slope uncertainty; analyst inspection aid only.",
    }
