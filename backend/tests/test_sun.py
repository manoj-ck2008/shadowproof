"""Unit tests for the hero solar scene check (sun_scene)."""

from datetime import datetime
from pydantic import BaseModel
from typing import Literal, Optional
import pytest

from app.checks.common import IST
from app.checks.sun_scene import decide_sun_scene, check_sun_scene
from app.core.models import Evidence, ExifInfo
from app.core.config import SunThresholds


class MockSceneObs(BaseModel):
    time_of_day: Literal["daylight", "twilight", "night", "unclear"]
    sky_visible: bool = False
    hard_shadows_visible: Optional[bool] = None
    artificial_lighting: bool = False
    confidence: float = 0.95


def test_decide_sun_scene_decision_table():
    # 1. night + strong daylight -> fail
    obs_day = MockSceneObs(time_of_day="daylight", sky_visible=True, hard_shadows_visible=True, confidence=0.9)
    status, rule = decide_sun_scene("night", obs_day, source="ai_live")
    assert status == "fail"
    assert rule == "night_strong_daylight"

    # 2. night + strong daylight but heuristic source -> capped at warn
    status, rule = decide_sun_scene("night", obs_day, source="heuristic")
    assert status == "warn"
    assert rule == "heuristic_cap"

    # 3. night + weak light (no hard shadows or low conf) -> warn
    obs_weak = MockSceneObs(time_of_day="twilight", confidence=0.8)
    status, rule = decide_sun_scene("night", obs_weak, source="ai_live")
    assert status == "warn"
    assert rule == "night_weak_light"

    # 4. night + night -> pass
    obs_night = MockSceneObs(time_of_day="night", confidence=0.85)
    status, rule = decide_sun_scene("night", obs_night, source="ai_live")
    assert status == "pass"
    assert rule == "night_night"

    # 5. twilight + daylight + hard shadows -> fail
    obs_twilight_fail = MockSceneObs(time_of_day="daylight", hard_shadows_visible=True, confidence=0.85)
    status, rule = decide_sun_scene("twilight", obs_twilight_fail, source="ai_live")
    assert status == "fail"
    assert rule == "twilight_daylight_shadows"

    # 6. twilight + daylight (no hard shadows) -> warn
    obs_twilight_warn = MockSceneObs(time_of_day="daylight", hard_shadows_visible=False, confidence=0.85)
    status, rule = decide_sun_scene("twilight", obs_twilight_warn, source="ai_live")
    assert status == "warn"
    assert rule == "twilight_daylight"

    # 7. day + night (conf >= 0.7) -> warn
    status, rule = decide_sun_scene("day", obs_night, source="ai_live")
    assert status == "warn"
    assert rule == "day_night"

    # 8. day + daylight -> pass
    status, rule = decide_sun_scene("day", obs_day, source="ai_live")
    assert status == "pass"
    assert rule == "day_other"


def test_sun_scene_hero_fail_wording():
    # Stamped 18:50 IST at plant coords (Bangalore 13.0287, 77.5199 on 2026-09-12)
    # Sunset is 18:23, elev is -7.2 deg
    dt_hero = datetime(2026, 9, 12, 18, 50, tzinfo=IST)
    ev = Evidence(
        id="A1",
        case_id="caseA",
        kind="photo",
        filename="A1.jpg",
        sha256="abc123sha",
        exif=ExifInfo(
            taken_local=dt_hero,
            tz_assumed=False,
            lat=13.0287,
            lon=77.5199,
        ),
    )
    obs = MockSceneObs(
        time_of_day="daylight",
        sky_visible=True,
        hard_shadows_visible=True,
        confidence=0.94,
    )
    results = check_sun_scene(
        evidence=ev,
        scene_obs=obs,
        scene_source="ai_cached",
        plant_lat=13.0287,
        plant_lon=77.5199,
        thresholds=SunThresholds(),
        model_name="gemini-3.8-flash",
    )

    assert len(results) == 1
    res = results[0]
    assert res.status == "fail"
    assert res.id == "sun_scene"
    assert res.question == "light"

    # Verify mandatory verbatim sentences per Spec Patch v1.1
    mandatory_sentence = "This does not prove manipulation. It shows that the supplied timestamp and the observed lighting cannot both be right."
    limit_sentence = "Assumes the device clock and the location are correct. Indoor or artificially lit scenes can differ."
    assert mandatory_sentence in res.summary
    assert limit_sentence in res.summary

    # Ensure sun curve exists and has 144 points
    assert "sun_curve" in res.data
    assert len(res.data["sun_curve"]) == 144
    assert res.data["capture_elev"] < -6.0


def test_sun_scene_unclear_stays_info():
    dt_day = datetime(2026, 9, 12, 12, 0, tzinfo=IST)
    ev = Evidence(
        id="U1",
        case_id="case_unclear",
        kind="photo",
        filename="U1.jpg",
        sha256="unclear_sha",
        exif=ExifInfo(taken_local=dt_day, tz_assumed=False, lat=13.0287, lon=77.5199),
    )
    obs = MockSceneObs(time_of_day="unclear", confidence=0.3)
    results = check_sun_scene(
        evidence=ev,
        scene_obs=obs,
        scene_source="ai_live",
        plant_lat=13.0287,
        plant_lon=77.5199,
        thresholds=SunThresholds(),
    )
    assert len(results) == 1
    assert results[0].status == "info"
    assert "unclear" in results[0].title.lower()
