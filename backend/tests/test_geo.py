"""Unit tests for geographical distance and route velocity checks."""

from datetime import datetime, timedelta
from app.checks.common import IST
from app.core.models import Evidence, ExifInfo
from app.core.config import GeoThresholds
from app.checks.geo import check_geo, haversine_km


def test_haversine_distance():
    # Bangalore plant (13.0287, 77.5199) to point 100m away (13.0295, 77.5199)
    d = haversine_km(13.0287, 77.5199, 13.0295, 77.5199) * 1000.0
    assert 80 < d < 100


def test_geo_case_a_contradiction():
    # Plant at Bangalore: 13.0287, 77.5199
    # A2: At plant at 14:00 IST
    # A3: Planted 250+ km away (e.g. Chennai 13.0827, 80.2707) stamped at 14:45 IST (45 mins later)
    t_base = datetime(2026, 9, 12, 14, 0, tzinfo=IST)
    a2 = Evidence(
        id="A2",
        case_id="caseA",
        kind="photo",
        filename="A2.jpg",
        sha256="a2sha",
        exif=ExifInfo(
            taken_local=t_base,
            lat=13.0287,
            lon=77.5199,
        ),
    )
    a3 = Evidence(
        id="A3",
        case_id="caseA",
        kind="photo",
        filename="A3.jpg",
        sha256="a3sha",
        exif=ExifInfo(
            taken_local=t_base + timedelta(minutes=45),
            lat=13.0827,
            lon=80.2707,  # Chennai ~290 km away
        ),
    )

    results = check_geo(
        evidence_list=[a2, a3],
        plant_lat=13.0287,
        plant_lon=77.5199,
        thresholds=GeoThresholds(),
    )

    # We expect:
    # 1 item result for A2 (pass, at plant)
    # 1 item result for A3 (fail, > 500m)
    # 1 case result for leg velocity (fail, > 120 km/h)
    assert len(results) == 3

    a2_res = next(r for r in results if r.scope == "item" and "A2" in r.evidence_ids)
    assert a2_res.status == "pass"

    a3_res = next(r for r in results if r.scope == "item" and "A3" in r.evidence_ids)
    assert a3_res.status == "fail"
    assert a3_res.data["distance_m"] > 250000.0

    case_res = next(r for r in results if r.scope == "case")
    assert case_res.status == "fail"
    assert case_res.data["legs"][0]["kmh"] > 120.0
    assert "Implausible travel speed" in case_res.title


def test_geo_clean_case_b():
    t_base = datetime(2026, 9, 10, 11, 0, tzinfo=IST)
    p1 = Evidence(
        id="B1",
        case_id="caseB",
        kind="photo",
        filename="B1.jpg",
        sha256="b1sha",
        exif=ExifInfo(taken_local=t_base, lat=13.0289, lon=77.5201),
    )
    p2 = Evidence(
        id="B2",
        case_id="caseB",
        kind="photo",
        filename="B2.jpg",
        sha256="b2sha",
        exif=ExifInfo(taken_local=t_base + timedelta(minutes=15), lat=13.0288, lon=77.5198),
    )
    results = check_geo([p1, p2], plant_lat=13.0287, plant_lon=77.5199, thresholds=GeoThresholds())
    for r in results:
        assert r.status == "pass"


def test_geo_single_photo_stays_info():
    t_base = datetime(2026, 9, 10, 11, 0, tzinfo=IST)
    p1 = Evidence(
        id="B1",
        case_id="case_single",
        kind="photo",
        filename="B1.jpg",
        sha256="b1sha",
        exif=ExifInfo(taken_local=t_base, lat=13.0289, lon=77.5201),
    )
    results = check_geo([p1], plant_lat=13.0287, plant_lon=77.5199, thresholds=GeoThresholds())
    case_res = next(r for r in results if r.scope == "case")
    assert case_res.status == "info"
