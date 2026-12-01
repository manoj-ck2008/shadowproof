"""Tests for global offline timezone resolution, solar azimuth, and shadow caliper."""

from datetime import datetime
from zoneinfo import ZoneInfo

from shadowproof.checks.shadow_caliper import evaluate_shadow_caliper
from shadowproof.checks.sun_scene import check_sun_scene, compute_sun_curve
from shadowproof.checks.timezone import resolve_local_tz
from shadowproof.core.models import Evidence, ExifInfo
from shadowproof.observers.schemas import SceneAnalysis


def test_global_tzfpy_london_sydney_bengaluru_and_dst():
    tz_lon, name_lon, ok_lon = resolve_local_tz(51.5074, -0.1278)
    assert ok_lon is True and name_lon == "Europe/London"
    dt_summer = datetime(2026, 7, 15, 13, 0, tzinfo=tz_lon)
    assert dt_summer.utcoffset().total_seconds() == 3600  # BST (+01:00)
    dt_winter = datetime(2026, 12, 15, 13, 0, tzinfo=tz_lon)
    assert dt_winter.utcoffset().total_seconds() == 0  # GMT (+00:00)

    tz_syd, name_syd, ok_syd = resolve_local_tz(-33.8688, 151.2093)
    assert ok_syd is True and name_syd == "Australia/Sydney"

    tz_blr, name_blr, ok_blr = resolve_local_tz(13.0287, 77.5199)
    assert ok_blr is True and name_blr == "Asia/Kolkata"


def test_sun_azimuth_and_shadow_caliper_uncertainty():
    # Noon in Sydney (Southern Hemisphere: sun is due North ~0/360 deg, shadow points South ~180 deg)
    tz_syd = ZoneInfo("Australia/Sydney")
    dt_syd = datetime(2026, 6, 21, 12, 0, tzinfo=tz_syd)
    ev = Evidence(
        id="SYD1",
        case_id="case_syd",
        kind="photo",
        filename="SYD1.jpg",
        sha256="sydsha",
        exif=ExifInfo(taken_local=dt_syd, tz_assumed=False, lat=-33.8688, lon=151.2093),
    )
    obs = SceneAnalysis(time_of_day="daylight", sky_visible=True, hard_shadows_visible=True, confidence=0.95)
    res = check_sun_scene(ev, obs, "ai_live", -33.8688, 151.2093)[0]
    assert res.status == "pass"
    assert res.data["capture_azimuth_deg"] is not None
    assert res.data["expected_shadow_bearing_deg"] is not None
    assert res.data["expected_shadow_ratio"] is not None
    assert len(res.data["sun_curve"][0]) == 3

    curve = compute_sun_curve(13.0287, 77.5199, datetime(2026, 9, 12).date())
    cal = evaluate_shadow_caliper((0, 0), (0, 100), (100, 0), curve, uncertainty_deg=10.0, claimed_elev_deg=-5.0)
    assert cal["valid"] is True
    assert cal["status"] == "warn"  # Never auto-fails!
    assert cal["elev_band_deg"] == [35.0, 55.0]
    assert len(cal["compatible_windows"]) >= 1
