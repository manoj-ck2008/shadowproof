"""Optional historical weather & solar irradiance cross-check (weather_scene)."""

import json
from pathlib import Path
from typing import Any
import httpx

from shadowproof.checks.common import step_assumption, step_input, step_result, step_rule
from shadowproof.core.models import CheckResult, Evidence, ExifInfo
from shadowproof.core.paths import get_root_dir


def _weather_cache_path(lat: float, lon: float, date_str: str, cache_dir: Path | None = None) -> Path:
    base = cache_dir or (get_root_dir() / "demo_data" / "cache" / "weather")
    base.mkdir(parents=True, exist_ok=True)
    key = f"{lat:.2f}_{lon:.2f}_{date_str}.json"
    return base / key


async def fetch_or_load_weather(
    lat: float,
    lon: float,
    date_str: str,
    offline_mode: bool = True,
    weather_enabled: bool = False,
    cache_dir: Path | None = None,
) -> tuple[dict[str, Any] | None, str]:
    """Load cached weather reanalysis JSON, or query Open-Meteo Archive when online & enabled."""
    c_path = _weather_cache_path(lat, lon, date_str, cache_dir=cache_dir)
    if c_path.exists():
        try:
            return json.loads(c_path.read_text(encoding="utf-8")), "cached"
        except Exception:
            pass

    if offline_mode or not weather_enabled:
        return None, "disabled_or_offline"

    url = "https://archive-api.open-meteo.com/v1/archive"
    params: dict[str, str | int | float] = {
        "latitude": round(lat, 4),
        "longitude": round(lon, 4),
        "start_date": date_str,
        "end_date": date_str,
        "hourly": "cloud_cover,precipitation,direct_normal_irradiance",
        "timezone": "auto",
    }
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.get(url, params=params)
            resp.raise_for_status()
            payload = resp.json()
            c_path.write_text(json.dumps(payload), encoding="utf-8")
            return payload, "live"
    except Exception:
        return None, "unavailable"


async def check_weather_scene(
    evidence: Evidence,
    scene_obs: Any,
    plant_lat: float,
    plant_lon: float,
    offline_mode: bool = True,
    weather_enabled: bool = False,
    cache_dir: Path | None = None,
    screening_note: str | None = None,
) -> list[CheckResult]:
    """Compare hard-shadow / clear-sky readings against historical reanalysis weather (never auto-fails)."""
    if evidence.kind != "photo":
        return []

    exif = evidence.exif or ExifInfo()
    if exif.taken_local is None:
        return [
            CheckResult(
                id="weather_scene",
                question="light",
                scope="item",
                evidence_ids=[evidence.id],
                status="info",
                title=f"Weather check skipped for {evidence.id}",
                summary="Capture timestamp missing; historical weather comparison skipped.",
                derivation=[step_input("Missing timestamp."), step_result("Weather check skipped.")],
                source="deterministic",
                threshold_note=screening_note,
            )
        ]

    lat = exif.lat if exif.lat is not None else plant_lat
    lon = exif.lon if exif.lon is not None else plant_lon
    date_str = exif.taken_local.strftime("%Y-%m-%d")
    hour_idx = exif.taken_local.hour

    payload, fetch_state = await fetch_or_load_weather(
        lat, lon, date_str, offline_mode=offline_mode, weather_enabled=weather_enabled, cache_dir=cache_dir
    )
    if payload is None:
        return [
            CheckResult(
                id="weather_scene",
                question="light",
                scope="item",
                evidence_ids=[evidence.id],
                status="info",
                title=f"Historical weather unassessed for {evidence.id}",
                summary=f"Historical weather reanalysis unavailable ({fetch_state}).",
                derivation=[
                    step_input(f"Requested historical weather for {lat:.2f}, {lon:.2f} on {date_str}."),
                    step_result(f"Weather check unassessed ({fetch_state})."),
                ],
                data={"state": fetch_state},
                source="deterministic",
                threshold_note=screening_note,
            )
        ]

    hourly = payload.get("hourly") or {}
    clouds = hourly.get("cloud_cover") or []
    precip = hourly.get("precipitation") or []
    dni = hourly.get("direct_normal_irradiance") or []

    if hour_idx >= len(clouds) or hour_idx >= len(precip) or hour_idx >= len(dni):
        return [
            CheckResult(
                id="weather_scene",
                question="light",
                scope="item",
                evidence_ids=[evidence.id],
                status="info",
                title=f"Weather hour missing for {evidence.id}",
                summary="Hourly weather series did not cover capture hour.",
                derivation=[step_result("Incomplete hourly weather series.")],
                source="deterministic",
                threshold_note=screening_note,
            )
        ]

    cloud_pct = float(clouds[hour_idx] or 0.0)
    precip_mm = float(precip[hour_idx] or 0.0)
    dni_wm2 = float(dni[hour_idx] or 0.0)

    hard_shadows = getattr(scene_obs, "hard_shadows_visible", None) is True
    sky_vis = getattr(scene_obs, "sky_visible", False) is True

    derivation = [
        step_input(f"Reanalysis weather at {lat:.2f}, {lon:.2f} ({date_str} {hour_idx:02d}:00): cloud={cloud_pct:.0f}%, DNI={dni_wm2:.1f} W/m2, precip={precip_mm:.1f} mm."),
        step_rule("Heavy overcast warning triggers only when cloud >= 95%, DNI < 25 W/m2, precip >= 2.0 mm, and photo shows clear sky + hard shadows."),
    ]

    if hard_shadows and sky_vis and cloud_pct >= 95.0 and dni_wm2 < 25.0 and precip_mm >= 2.0:
        status = "warn"
        title = f"Weather contrast warning for {evidence.id}"
        summary = (
            "Historical reanalysis indicates heavy overcast/rain at capture time, contrasting with clear sky "
            "and hard cast shadows; microclimate variation possible."
        )
        derivation.append(step_assumption("Reanalysis grid cells (~10-25 km) can miss localized breaks in cloud cover."))
        derivation.append(step_result(summary))
    else:
        status = "pass"
        title = f"Scene consistent with weather reanalysis for {evidence.id}"
        summary = f"Observed illumination reconciles with historical weather ({cloud_pct:.0f}% cloud, {dni_wm2:.0f} W/m2 DNI)."
        derivation.append(step_result(summary))

    return [
        CheckResult(
            id="weather_scene",
            question="light",
            scope="item",
            evidence_ids=[evidence.id],
            status=status,  # type: ignore[arg-type]
            title=title,
            summary=summary,
            derivation=derivation,
            data={
                "cloud_cover_pct": cloud_pct,
                "precipitation_mm": precip_mm,
                "direct_normal_irradiance_wm2": dni_wm2,
                "cache_state": fetch_state,
            },
            source="deterministic",
            threshold_note=screening_note,
        )
    ]
