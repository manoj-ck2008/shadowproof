"""Unit tests for editing signals (software tags and modification timestamps)."""

from datetime import datetime, timedelta
from app.checks.common import IST
from app.core.models import Evidence, ExifInfo
from app.core.config import EditingThresholds
from app.checks.editing import check_editing


def test_editing_photoshop_tag_warn():
    dt = datetime(2026, 9, 12, 11, 30, tzinfo=IST)
    ev = Evidence(
        id="P1",
        case_id="caseC",
        kind="photo",
        filename="P1.jpg",
        sha256="p1sha",
        exif=ExifInfo(
            taken_local=dt,
            software="Adobe Photoshop CC 2024",
        ),
    )
    results = check_editing(ev, thresholds=EditingThresholds())
    assert len(results) == 1
    assert results[0].status == "warn"
    assert "Metadata signal: editing software" in results[0].summary


def test_editing_modified_gap_warn():
    dt_taken = datetime(2026, 9, 12, 11, 30, tzinfo=IST)
    dt_mod = dt_taken + timedelta(minutes=15)
    ev = Evidence(
        id="P2",
        case_id="caseC",
        kind="photo",
        filename="P2.jpg",
        sha256="p2sha",
        exif=ExifInfo(
            taken_local=dt_taken,
            modified=dt_mod,
        ),
    )
    results = check_editing(ev, thresholds=EditingThresholds())
    assert len(results) == 1
    assert results[0].status == "warn"
    assert "modification time differs" in results[0].summary


def test_editing_clean_pass():
    dt = datetime(2026, 9, 12, 11, 30, tzinfo=IST)
    ev = Evidence(
        id="P3",
        case_id="caseB",
        kind="photo",
        filename="P3.jpg",
        sha256="p3sha",
        exif=ExifInfo(
            taken_local=dt,
            modified=dt,
            make="Samsung",
            model="Galaxy S22",
        ),
    )
    results = check_editing(ev, thresholds=EditingThresholds())
    assert len(results) == 1
    assert results[0].status == "pass"
