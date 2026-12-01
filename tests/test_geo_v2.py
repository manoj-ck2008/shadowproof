"""Tests for geofence polygons, device-aware route velocity, road tortuosity, and offline geocoder."""

from datetime import datetime, timedelta

from shadowproof.checks.common import IST
from shadowproof.checks.geo import check_geo, point_in_polygon
from shadowproof.checks.geocoder import nearest_place
from shadowproof.core.models import Evidence, ExifInfo


def test_offline_reverse_geocoder():
    place = nearest_place(13.0827, 80.2707)
    assert place == "Chennai, IN"
    assert nearest_place(0.0, 0.0) is None  # Middle of Atlantic


def test_geofence_polygon_ray_casting():
    poly = {
        "type": "Polygon",
        "coordinates": [
            [
                [77.515, 13.025],
                [77.525, 13.025],
                [77.525, 13.035],
                [77.515, 13.035],
                [77.515, 13.025],
            ]
        ],
    }
    assert point_in_polygon(13.030, 77.520, poly) is True
    assert point_in_polygon(13.040, 77.520, poly) is False


def test_device_signature_caps_different_cameras_at_warn():
    t0 = datetime(2026, 9, 12, 12, 0, tzinfo=IST)
    p1 = Evidence(
        id="P1",
        case_id="case_dev",
        kind="photo",
        filename="P1.jpg",
        sha256="s1",
        exif=ExifInfo(taken_local=t0, lat=13.0287, lon=77.5199, make="Apple", model="iPhone 15"),
    )
    p2 = Evidence(
        id="P2",
        case_id="case_dev",
        kind="photo",
        filename="P2.jpg",
        sha256="s2",
        exif=ExifInfo(
            taken_local=t0 + timedelta(minutes=30),
            lat=13.0827,
            lon=80.2707,  # Chennai ~290 km away
            make="Samsung",
            model="Galaxy S24",
        ),
    )
    res = check_geo([p1, p2], 13.0287, 77.5199)
    case_res = next(r for r in res if r.scope == "case")
    assert case_res.status == "warn"
    assert "different camera models" in case_res.summary.lower()
    assert case_res.data["legs"][0]["road_kmh"] > case_res.data["legs"][0]["kmh"]
