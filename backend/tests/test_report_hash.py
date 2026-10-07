"""Unit tests for report hashing, canonical determinism, and tamper verification."""

from datetime import datetime, timezone
from app.core.models import Case, CaseReport, CheckResult, Step
from app.report.verify import compute_report_hash, verify_report_integrity


def create_sample_report_dict() -> dict:
    case = Case(
        id="case_test_01",
        name="Test Claim Sample",
        recycler="Recycler Corp",
        plant_lat=13.0287,
        plant_lon=77.5199,
        capacity_t_per_month=500.0,
        claimed_monthly_t=450.0,
        claimed_bundle_t=15.1,
        period="2026-09",
        synthetic=True,
        created_at=datetime(2026, 10, 7, 9, 0, tzinfo=timezone.utc),
    )
    result = CheckResult(
        id="sun_scene",
        question="light",
        scope="item",
        evidence_ids=["A1"],
        status="fail",
        title="Solar and lighting conflict in A1",
        summary="Timestamp falls 35 min after sunset, but scene reads as daylight.",
        derivation=[
            Step(text="Capture timestamp: 18:58 IST", kind="input", tag="[Input]"),
            Step(text="Observed daylight scene", kind="ai", tag="[AI reading, cached]"),
        ],
        data={"capture_elev": -9.2},
        source="ai_cached",
    )
    report = CaseReport(
        case=case,
        evidence=[],
        results=[result],
        material_inconsistencies=1,
        material_checks=["sun_scene"],
        warnings=0,
        band="REVIEW",
        band_label="Review recommended",
        ai_status="cached",
        thresholds={"screening_note": "Threshold note"},
        generated_at=datetime(2026, 10, 7, 9, 30, tzinfo=timezone.utc),
        elapsed_ms=145,
        report_hash="",
    )
    d = report.model_dump(mode="json")
    h = compute_report_hash(d)
    d["report_hash"] = h
    return d


def test_report_hash_determinism_and_tamper_detection():
    rep = create_sample_report_dict()
    orig_hash = rep["report_hash"]

    # 1. Verification of pristine report succeeds (MATCH)
    is_match, status = verify_report_integrity(rep, orig_hash)
    assert is_match is True
    assert status == "MATCH"

    # 2. Modifying even 1 byte/character causes MISMATCH
    tampered_rep = dict(rep)
    # Alter summary by 1 character
    tampered_rep["results"][0]["summary"] += "!"
    is_match_tampered, status_tampered = verify_report_integrity(tampered_rep, orig_hash)
    assert is_match_tampered is False
    assert status_tampered == "MISMATCH"

    # 3. Altering elapsed_ms causes MISMATCH
    tampered_ms = dict(rep)
    tampered_ms["elapsed_ms"] = 999
    is_match_ms, status_ms = verify_report_integrity(tampered_ms, orig_hash)
    assert is_match_ms is False
    assert status_ms == "MISMATCH"
