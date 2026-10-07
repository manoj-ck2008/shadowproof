"""Unit tests for weighbridge slip arithmetic and period verification."""

from app.core.models import Evidence, SlipFields
from app.core.config import SlipThresholds
from app.checks.slips import check_slip_math


def test_slip_math_case_a_contradiction():
    # S2 planted contradiction: Gross 11,200, tare 4,980, stated net 7,100 (diff 880 kg)
    ev = Evidence(
        id="S2",
        case_id="caseA",
        kind="slip",
        filename="S2.jpg",
        sha256="s2sha256",
        slip=SlipFields(
            slip_no="SLIP-102",
            date="2026-09-12",
            time="14:30",
            gross_kg=11200.0,
            tare_kg=4980.0,
            net_kg=7100.0,
            legible=True,
            confidence=0.98,
        ),
        slip_source="sidecar",
    )

    results = check_slip_math(ev, case_period="2026-09", thresholds=SlipThresholds())
    assert len(results) == 1
    res = results[0]
    assert res.status == "fail"
    assert res.id == "slip_math"
    assert res.data["difference_kg"] == 880.0
    assert "discrepancy of 880 kg" in res.summary


def test_slip_math_clean_case_b():
    ev = Evidence(
        id="S1",
        case_id="caseB",
        kind="slip",
        filename="S1.jpg",
        sha256="s1sha256",
        slip=SlipFields(
            slip_no="SLIP-001",
            date="2026-09-10",
            time="11:15",
            gross_kg=14500.0,
            tare_kg=5200.0,
            net_kg=9300.0,
            legible=True,
            confidence=0.99,
        ),
        slip_source="sidecar",
    )

    results = check_slip_math(ev, case_period="2026-09", thresholds=SlipThresholds())
    assert len(results) == 1
    res = results[0]
    assert res.status == "pass"
    assert res.data["difference_kg"] == 0.0


def test_slip_math_date_outside_period():
    ev = Evidence(
        id="S3",
        case_id="caseC",
        kind="slip",
        filename="S3.jpg",
        sha256="s3sha256",
        slip=SlipFields(
            slip_no="SLIP-099",
            date="2026-08-25",  # August instead of September
            time="10:00",
            gross_kg=10000.0,
            tare_kg=4000.0,
            net_kg=6000.0,
            legible=True,
            confidence=0.95,
        ),
        slip_source="sidecar",
    )

    results = check_slip_math(ev, case_period="2026-09", thresholds=SlipThresholds())
    assert len(results) == 1
    res = results[0]
    assert res.status == "warn"
    assert "outside claim period" in res.summary


def test_slip_math_illegible_info():
    ev = Evidence(
        id="S4",
        case_id="case_user",
        kind="slip",
        filename="S4.jpg",
        sha256="s4sha256",
        slip=SlipFields(legible=False),
        slip_source="deterministic",
    )

    results = check_slip_math(ev, case_period="2026-09", thresholds=SlipThresholds())
    assert len(results) == 1
    res = results[0]
    assert res.status == "info"
