"""Unit tests for bands and material inconsistency calculations."""

from app.core.models import CheckResult, Step
from app.core.bands import compute_bands
from app.core.config import BandThresholds


def make_result(check_id, status) -> CheckResult:
    return CheckResult(
        id=check_id,
        question="light",
        scope="item",
        evidence_ids=[],
        status=status,
        title="Test",
        summary="Test summary",
        derivation=[Step(text="Test step", kind="result")],
        data={},
        source="deterministic",
    )


def test_compute_bands_logic():
    t = BandThresholds(high_min_inconsistencies=2, review_min_warnings=2)

    # 1. Zero fails, zero warns -> LOW
    results_clean = [
        make_result("sun_scene", "pass"),
        make_result("duplicate", "pass"),
        make_result("geo", "pass"),
        make_result("slip_math", "pass"),
    ]
    mat, mat_checks, warns, band, label = compute_bands(results_clean, t)
    assert mat == 0
    assert warns == 0
    assert band == "LOW"
    assert label == "No material inconsistency detected"

    # 2. Exactly 1 fail -> REVIEW
    results_one_fail = [
        make_result("sun_scene", "fail"),
        make_result("duplicate", "pass"),
        make_result("geo", "pass"),
    ]
    mat, mat_checks, warns, band, label = compute_bands(results_one_fail, t)
    assert mat == 1
    assert "sun_scene" in mat_checks
    assert band == "REVIEW"
    assert label == "Review recommended"

    # 3. Two fails -> HIGH ("Priority review")
    results_two_fails = [
        make_result("sun_scene", "fail"),
        make_result("duplicate", "fail"),
        make_result("geo", "pass"),
    ]
    mat, mat_checks, warns, band, label = compute_bands(results_two_fails, t)
    assert mat == 2
    assert band == "HIGH"
    assert label == "Priority review"

    # 4. Zero fails, 2 warnings -> REVIEW
    results_two_warns = [
        make_result("metadata", "warn"),
        make_result("editing", "warn"),
        make_result("sun_scene", "pass"),
    ]
    mat, mat_checks, warns, band, label = compute_bands(results_two_warns, t)
    assert mat == 0
    assert warns == 2
    assert band == "REVIEW"
    assert label == "Review recommended"

    # 5. Case A scenario: 4 fails (sun_scene, duplicate, slip_math, geo) -> HIGH
    results_case_a = [
        make_result("sun_scene", "fail"),
        make_result("duplicate", "fail"),
        make_result("slip_math", "fail"),
        make_result("geo", "fail"),
        make_result("tonnage_match", "pass"),
        make_result("capacity", "info"),
        make_result("metadata", "pass"),
        make_result("editing", "pass"),
    ]
    mat, mat_checks, warns, band, label = compute_bands(results_case_a, t)
    assert mat == 4
    assert band == "HIGH"
    assert set(mat_checks) == {"sun_scene", "duplicate", "slip_math", "geo"}
