"""Hypothesis property-based invariants for geometry, JCS canonical hashing, bands, and hashes."""

import math
from hypothesis import given, settings, strategies as st

from shadowproof.checks.duplicate import hamming_hex
from shadowproof.checks.geo import haversine_km
from shadowproof.core.bands import compute_bands
from shadowproof.core.config import BandThresholds
from shadowproof.core.models import CheckResult, QUESTION_OF
from shadowproof.crypto.canonical import compute_canonical_bytes, compute_canonical_hash


lat_strat = st.floats(min_value=-89.9, max_value=89.9, allow_nan=False, allow_infinity=False)
lon_strat = st.floats(min_value=-180.0, max_value=180.0, allow_nan=False, allow_infinity=False)


@given(lat_strat, lon_strat, lat_strat, lon_strat)
@settings(max_examples=80)
def test_haversine_metric_invariants(lat1: float, lon1: float, lat2: float, lon2: float):
    d_ab = haversine_km(lat1, lon1, lat2, lon2)
    d_ba = haversine_km(lat2, lon2, lat1, lon1)
    assert math.isfinite(d_ab)
    assert 0.0 <= d_ab <= 20050.0
    assert math.isclose(d_ab, d_ba, rel_tol=1e-9, abs_tol=1e-9)
    assert haversine_km(lat1, lon1, lat1, lon1) == 0.0


@given(
    st.dictionaries(
        keys=st.text(min_size=1, max_size=12),
        values=st.one_of(
            st.integers(min_value=-1_000_000, max_value=1_000_000),
            st.floats(min_value=-1e6, max_value=1e6, allow_nan=False, allow_infinity=False),
            st.text(max_size=24),
            st.booleans(),
            st.none(),
        ),
        max_size=12,
    )
)
@settings(max_examples=80)
def test_rfc8785_key_order_invariance(payload: dict):
    d1 = dict(payload)
    d1["canon_version"] = "jcs-rfc8785-v1"

    keys_rev = list(reversed(list(d1.keys())))
    d2 = {k: d1[k] for k in keys_rev}

    assert compute_canonical_bytes(d1) == compute_canonical_bytes(d2)
    assert compute_canonical_hash(d1) == compute_canonical_hash(d2)


@given(
    st.lists(
        st.sampled_from(["pass", "warn", "fail", "info"]),
        min_size=1,
        max_size=10,
    )
)
@settings(max_examples=60)
def test_band_monotonicity_adding_fail_never_lowers_band(statuses: list[str]):
    order = {"LOW": 0, "REVIEW": 1, "HIGH": 2}
    thresh = BandThresholds(high_min_inconsistencies=2, review_min_warnings=2)

    check_names = list(QUESTION_OF.keys())
    base_results = [
        CheckResult(
            id=check_names[i % len(check_names)],
            question=QUESTION_OF[check_names[i % len(check_names)]],
            scope="case",
            evidence_ids=[],
            status=st_val,  # type: ignore[arg-type]
            title=f"Check {i}",
            summary="Synthetic check",
            derivation=[],
            data={},
        )
        for i, st_val in enumerate(statuses)
    ]

    _, _, _, base_band, _ = compute_bands(base_results, thresh)

    extra_fail = CheckResult(
        id="provenance",
        question="provenance",
        scope="case",
        evidence_ids=[],
        status="fail",
        title="Added fail",
        summary="Monotonicity check",
        derivation=[],
        data={},
    )
    _, _, _, after_band, _ = compute_bands(base_results + [extra_fail], thresh)
    assert order[after_band] >= order[base_band]


@given(
    st.text(alphabet="0123456789abcdef", min_size=16, max_size=16),
    st.text(alphabet="0123456789abcdef", min_size=16, max_size=16),
)
@settings(max_examples=80)
def test_hamming_hex_symmetry_and_identity(h1: str, h2: str):
    d_self, diff_self = hamming_hex(h1, h1)
    assert d_self == 0
    assert int(diff_self, 16) == 0

    d_12, diff_12 = hamming_hex(h1, h2)
    d_21, diff_21 = hamming_hex(h2, h1)
    assert d_12 == d_21
    assert diff_12 == diff_21
    assert 0 <= d_12 <= 64
