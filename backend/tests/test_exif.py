"""Unit tests for EXIF metadata extraction and completeness checking."""

from datetime import datetime
from app.checks.common import IST
from app.core.models import Evidence, ExifInfo
from app.checks.metadata import check_metadata


def test_metadata_complete_pass():
    dt = datetime(2026, 9, 12, 11, 30, tzinfo=IST)
    ev = Evidence(
        id="P1",
        case_id="caseA",
        kind="photo",
        filename="P1.jpg",
        sha256="p1sha",
        exif=ExifInfo(
            taken_local=dt,
            tz_assumed=False,
            lat=13.0287,
            lon=77.5199,
        ),
    )
    results = check_metadata(ev)
    assert len(results) == 1
    assert results[0].status == "pass"
    assert "valid capture timestamp and GPS coordinates" in results[0].summary


def test_metadata_missing_gps_warn():
    dt = datetime(2026, 9, 12, 11, 30, tzinfo=IST)
    ev = Evidence(
        id="P2",
        case_id="caseC",
        kind="photo",
        filename="P2.jpg",
        sha256="p2sha",
        exif=ExifInfo(taken_local=dt, lat=None, lon=None),
    )
    results = check_metadata(ev)
    assert len(results) == 1
    assert results[0].status == "warn"
    assert "missing GPS coordinates" in results[0].summary


def test_metadata_missing_time_warn():
    ev = Evidence(
        id="P3",
        case_id="caseC",
        kind="photo",
        filename="P3.jpg",
        sha256="p3sha",
        exif=ExifInfo(lat=13.0287, lon=77.5199),
    )
    results = check_metadata(ev)
    assert len(results) == 1
    assert results[0].status == "warn"
    assert "missing timestamp" in results[0].summary
