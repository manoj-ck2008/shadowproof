"""Hero check: Physical consistency between claimed capture timestamp and observed scene lighting."""

from datetime import datetime
import math
from typing import Any, Literal
from astral import Observer
from astral.sun import azimuth, elevation, sun

from shadowproof.core.models import CheckResult, Evidence, ExifInfo, Source, Step
from shadowproof.core.config import SunThresholds
from shadowproof.checks.common import (
    IST,
    step_ai,
    step_assumption,
    step_calc,
    step_input,
    step_result,
    step_rule,
)
from shadowproof.checks.timezone import format_tz_offset, resolve_local_tz


def strong_daylight(o: Any, min_conf: float = 0.7) -> bool:
    """Determine if scene observation indicates robust daylight with hard cast shadows or sky."""
    return (
        o.time_of_day == "daylight"
        and o.confidence >= min_conf
        and (getattr(o, "hard_shadows_visible", None) is True or getattr(o, "sky_visible", False) is True)
        and not getattr(o, "artificial_lighting", False)
    )


def decide_sun_scene(
    sun_state: Literal["day", "twilight", "night"],
    o: Any,
    source: Source,
    min_conf: float = 0.7,
) -> tuple[Literal["pass", "warn", "fail", "info"], str]:
    """Pure decision function matching the specification decision table."""
    if getattr(o, "time_of_day", "unclear") == "unclear":
        status: Literal["pass", "warn", "fail", "info"] = "info"
        rule = "unclear"
    elif sun_state == "night":
        if strong_daylight(o, min_conf):
            status = "fail"
            rule = "night_strong_daylight"
        elif o.time_of_day in ("daylight", "twilight"):
            status = "warn"
            rule = "night_weak_light"
        else:
            status = "pass"
            rule = "night_night"
    elif sun_state == "twilight":
        if strong_daylight(o, min_conf) and getattr(o, "hard_shadows_visible", None) is True:
            status = "fail"
            rule = "twilight_daylight_shadows"
        elif o.time_of_day == "daylight":
            status = "warn"
            rule = "twilight_daylight"
        else:
            status = "pass"
            rule = "twilight_other"
    else:  # day
        if o.time_of_day == "night" and o.confidence >= min_conf:
            status = "warn"
            rule = "day_night"
        else:
            status = "pass"
            rule = "day_other"

    if source == "heuristic" and status == "fail":
        status = "warn"
        rule = "heuristic_cap"

    return status, rule


def compute_sun_curve(lat: float, lon: float, dt_date: Any, tzinfo: Any = IST) -> list[list[float]]:
    """Compute solar elevation and azimuth every 10 minutes throughout the day (144 points)."""
    obs = Observer(latitude=lat, longitude=lon)
    curve: list[list[float]] = []
    for minutes in range(0, 1440, 10):
        h = minutes // 60
        m = minutes % 60
        dt_point = datetime(dt_date.year, dt_date.month, dt_date.day, h, m, tzinfo=tzinfo)
        try:
            elev_val = elevation(obs, dt_point)
            az_val = azimuth(obs, dt_point)
            curve.append([minutes, round(elev_val, 2), round(az_val, 1)])
        except Exception:
            curve.append([minutes, 0.0, 0.0])
    return curve


def check_sun_scene(
    evidence: Evidence,
    scene_obs: Any,
    scene_source: Source,
    plant_lat: float,
    plant_lon: float,
    thresholds: SunThresholds | None = None,
    screening_note: str | None = None,
    model_name: str | None = None,
    fallback_tz: str = "UTC",
) -> list[CheckResult]:
    """Evaluate physical compatibility between timestamp and scene illumination."""
    if evidence.kind != "photo":
        return []

    t = thresholds or SunThresholds()
    exif = evidence.exif or ExifInfo()

    if exif.taken_local is None:
        return [
            CheckResult(
                id="sun_scene",
                question="light",
                scope="item",
                evidence_ids=[evidence.id],
                status="info",
                title=f"Solar check skipped for {evidence.id}",
                summary=f"Photo {evidence.id} has no capture timestamp to test against solar position.",
                derivation=[
                    step_input(f"Photo {evidence.id} lacks timestamp metadata."),
                    step_result("Capture time required to perform solar physical constraint check."),
                ],
                source=scene_source,
                threshold_note=screening_note,
            )
        ]

    dt_aware = exif.taken_local
    used_plant_coords = False
    if exif.lat is not None and exif.lon is not None:
        lat, lon = exif.lat, exif.lon
    else:
        lat, lon = plant_lat, plant_lon
        used_plant_coords = True

    tz_name = exif.tz_iana or "local"
    if exif.tz_assumed and exif.tz_iana is None:
        tz_used, tz_name, _ = resolve_local_tz(lat, lon, fallback_tz=fallback_tz)
        dt_aware = dt_aware.replace(tzinfo=tz_used)
    else:
        tz_used = dt_aware.tzinfo or IST

    tz_offset_str = format_tz_offset(dt_aware)
    if tz_name == "Asia/Kolkata" or (tz_offset_str == "+05:30" and tz_name in ("local", "Asia/Kolkata")):
        tz_label = "IST"
    else:
        tz_label = tz_offset_str

    obs = Observer(latitude=lat, longitude=lon)
    try:
        elev = elevation(obs, dt_aware)
        sun_az = azimuth(obs, dt_aware)
        expected_shadow_bearing = round((sun_az + 180.0) % 360.0, 1)
        expected_shadow_ratio = round(1.0 / math.tan(math.radians(elev)), 2) if elev > 1.0 else None
        s = sun(obs, date=dt_aware.date(), tzinfo=tz_used)
        sunset_dt = s["sunset"]
        sunrise_dt = s["sunrise"]
        dawn_dt = s.get("dawn", sunrise_dt)
        dusk_dt = s.get("dusk", sunset_dt)
    except Exception as e:
        return [
            CheckResult(
                id="sun_scene",
                question="light",
                scope="item",
                evidence_ids=[evidence.id],
                status="info",
                title=f"Solar calculation failed for {evidence.id}",
                summary=f"Could not compute solar coordinates: {e}",
                derivation=[step_calc(f"Astronomical calculations returned error: {e}")],
                source=scene_source,
                threshold_note=screening_note,
            )
        ]

    if elev >= t.day_min_elev_deg:
        sun_state: Literal["day", "twilight", "night"] = "day"
        sun_state_display = "day"
    elif elev >= t.twilight_min_elev_deg:
        sun_state = "twilight"
        sun_state_display = f"twilight (sun {elev:.1f} deg)"
    else:
        sun_state = "night"
        sun_state_display = "sun more than 6 deg below the horizon"

    status, rule = decide_sun_scene(sun_state, scene_obs, scene_source, min_conf=t.ai_min_confidence)

    capture_minutes = dt_aware.hour * 60 + dt_aware.minute
    sun_curve = compute_sun_curve(lat, lon, dt_aware.date(), tzinfo=tz_used)

    derivation: list[Step] = []
    coord_source = "plant coordinates" if used_plant_coords else "EXIF GPS"
    derivation.append(
        step_input(
            f"Photo {evidence.id} stamped {dt_aware.strftime('%H:%M')} {tz_label} on {dt_aware.strftime('%Y-%m-%d')} at {lat:.4f}, {lon:.4f} ({coord_source})."
        )
    )

    if exif.tz_assumed:
        derivation.append(step_assumption(f"No EXIF offset; inferred local timezone {tz_name} ({tz_offset_str}) from coordinates."))
    if used_plant_coords:
        derivation.append(step_assumption("Photo lacks GPS tags; recycler plant location coordinates assumed."))

    derivation.append(step_calc(f"Computed sunset on that date: {sunset_dt.strftime('%H:%M')} {tz_label}."))
    ratio_txt = f", shadow/height ratio {expected_shadow_ratio:.2f}" if expected_shadow_ratio is not None else ""
    derivation.append(
        step_calc(
            f"Solar position at capture: elevation {elev:.1f} deg, azimuth {sun_az:.1f} deg "
            f"(expected shadow bearing {expected_shadow_bearing:.1f} deg{ratio_txt}, {sun_state_display}). "
            "Solar position gives an independent physical constraint against which a claimed capture time can be tested."
        )
    )

    model_detail = f" by {model_name}" if model_name else ""
    shadow_txt = "hard shadows visible" if getattr(scene_obs, "hard_shadows_visible", None) is True else "no hard shadows"
    sky_txt = "sky visible" if getattr(scene_obs, "sky_visible", False) is True else "sky obscured"
    artificial_txt = ", artificial lighting detected" if getattr(scene_obs, "artificial_lighting", False) else ""

    derivation.append(
        step_ai(
            f"Scene read{model_detail}: {scene_obs.time_of_day}, {sky_txt}, {shadow_txt}{artificial_txt}, confidence {scene_obs.confidence:.2f}.",
            source=scene_source,
        )
    )

    if rule == "heuristic_cap":
        derivation.append(step_rule("Scene read by heuristic; a fail needs an AI reading."))
    elif rule in ("night_strong_daylight", "twilight_daylight_shadows"):
        derivation.append(step_rule("Hard-edged cast shadows and bright illumination require the sun above the horizon."))

    mandatory_closing = (
        "This does not prove manipulation. It shows that the supplied timestamp "
        "and the observed lighting cannot both be right.\n"
        "Assumes the device clock and the location are correct. Indoor or artificially lit scenes can differ."
    )

    if status == "fail":
        if sun_state == "night":
            minutes_after_sunset = int((dt_aware - sunset_dt).total_seconds() / 60)
            if minutes_after_sunset > 0:
                summary = (
                    f"Timestamp {dt_aware.strftime('%H:%M')} {tz_label} is {minutes_after_sunset} min after sunset "
                    f"({sunset_dt.strftime('%H:%M')}), but the scene reads as daylight. {mandatory_closing}"
                )
            else:
                summary = (
                    f"Timestamp {dt_aware.strftime('%H:%M')} {tz_label} has sun elevation {elev:.1f} deg "
                    f"(sun more than 6 deg below the horizon), but the scene reads as daylight. {mandatory_closing}"
                )
        else:
            summary = (
                f"Timestamp {dt_aware.strftime('%H:%M')} {tz_label} falls in twilight (sun {elev:.1f} deg), "
                f"but the scene shows daylight with hard shadows. {mandatory_closing}"
            )
        title = f"Solar and lighting conflict in {evidence.id}"
        derivation.append(step_result(f"Timestamp and lighting conflict. {mandatory_closing}"))

    elif status == "warn":
        if rule == "heuristic_cap":
            summary = (
                f"Timestamp falls when sun is below horizon ({elev:.1f} deg), but scene heuristic indicates possible daylight. "
                "Scene read by heuristic; a fail needs an AI reading."
            )
            title = f"Potential solar discrepancy in {evidence.id} (heuristic)"
            derivation.append(step_result("Possible discrepancy between timestamp and heuristic scene observation."))
        elif rule == "day_night":
            summary = (
                f"Timestamp {dt_aware.strftime('%H:%M')} {tz_label} is daytime, but scene reads as night or enclosed space. "
                "Flash, shed or indoor lighting possible."
            )
            title = f"Dark scene during daytime in {evidence.id}"
            derivation.append(step_result("Scene is dark during daylight hours; indoor enclosure or artificial cover possible."))
        else:
            summary = (
                f"Timestamp {dt_aware.strftime('%H:%M')} {tz_label} falls in {sun_state_display}, "
                f"and scene lighting reads as {scene_obs.time_of_day}."
            )
            title = f"Lighting ambiguity in {evidence.id}"
            derivation.append(step_result("Confidence or illumination signals insufficient to confirm a strict contradiction."))

    elif status == "info":
        title = f"Lighting unclear in {evidence.id}"
        summary = (
            f"Scene lighting in {evidence.id} could not be classified cleanly "
            f"(timestamp {dt_aware.strftime('%H:%M')} {tz_label}, solar elevation {elev:.1f} deg)."
        )
        derivation.append(step_result("Illumination could not be classified reliably; physical comparison unassessed."))

    else:
        status = "pass"
        title = f"Lighting consistent with timestamp in {evidence.id}"
        summary = (
            f"Observed lighting ({scene_obs.time_of_day}) is consistent with solar elevation "
            f"({elev:.1f} deg, {sun_state_display}) at {dt_aware.strftime('%H:%M')} {tz_label}."
        )
        derivation.append(step_result("Claimed capture time and physical illumination constraints are compatible."))

    data = {
        "lat": lat,
        "lon": lon,
        "used_plant_coords": used_plant_coords,
        "capture_time": dt_aware.isoformat(),
        "capture_minutes": capture_minutes,
        "capture_elev": round(elev, 2),
        "capture_azimuth_deg": round(sun_az, 1),
        "expected_shadow_bearing_deg": expected_shadow_bearing,
        "expected_shadow_ratio": expected_shadow_ratio,
        "tz_name": tz_name,
        "tz_offset": tz_offset_str,
        "sun_state": sun_state,
        "sun_state_display": sun_state_display,
        "dawn": dawn_dt.strftime("%H:%M"),
        "sunrise": sunrise_dt.strftime("%H:%M"),
        "sunset": sunset_dt.strftime("%H:%M"),
        "dusk": dusk_dt.strftime("%H:%M"),
        "scene": {
            "time_of_day": scene_obs.time_of_day,
            "sky_visible": getattr(scene_obs, "sky_visible", False),
            "hard_shadows_visible": getattr(scene_obs, "hard_shadows_visible", None),
            "artificial_lighting": getattr(scene_obs, "artificial_lighting", False),
            "confidence": scene_obs.confidence,
            "source": scene_source,
            "model": model_name,
        },
        "rule": rule,
        "sun_curve": sun_curve,
    }

    return [
        CheckResult(
            id="sun_scene",
            question="light",
            scope="item",
            evidence_ids=[evidence.id],
            status=status,
            title=title,
            summary=summary,
            derivation=derivation,
            data=data,
            source=scene_source,
            threshold_note=screening_note,
        )
    ]
