"""Unit tests for tonnage match and capacity checks."""

from app.checks.tonnage_match import check_tonnage_match
from app.checks.capacity import check_capacity
from app.core.models import Evidence, SlipFields
from app.core.config import TonnageThresholds, CapacityThresholds


def test_tonnage_match_pass():
    # 2 slips: 5,000 kg and 4,900 kg -> sum 9.9 t vs claimed 10.0 t -> 1% diff <= 5% -> pass
    e1 = Evidence(id="S1", case_id="c", kind="slip", filename="s1.jpg", sha256="s1", slip=SlipFields(net_kg=5000.0))
    e2 = Evidence(id="S2", case_id="c", kind="slip", filename="s2.jpg", sha256="s2", slip=SlipFields(net_kg=4900.0))
    res = check_tonnage_match([e1, e2], claimed_bundle_t=10.0, thresholds=TonnageThresholds())
    assert len(res) == 1
    assert res[0].status == "pass"


def test_tonnage_match_warn_and_fail():
    e1 = Evidence(id="S1", case_id="c", kind="slip", filename="s1.jpg", sha256="s1", slip=SlipFields(net_kg=5000.0))
    # 5.0 t vs 4.5 t -> ~11% diff -> warn
    res_warn = check_tonnage_match([e1], claimed_bundle_t=4.5, thresholds=TonnageThresholds())
    assert res_warn[0].status == "warn"

    # 5.0 t vs 2.0 t -> 150% diff -> fail
    res_fail = check_tonnage_match([e1], claimed_bundle_t=2.0, thresholds=TonnageThresholds())
    assert res_fail[0].status == "fail"


def test_capacity_cases():
    t = CapacityThresholds(pass_below=0.85, fail_above=1.0)
    # 1. 80 t vs 100 t -> 80% -> pass (< 0.85)
    assert check_capacity(80.0, 100.0, t)[0].status == "pass"

    # 2. 90 t vs 100 t -> 90% -> info (0.85 <= ratio <= 1.0, Case A scenario)
    res_info = check_capacity(90.0, 100.0, t)[0]
    assert res_info.status == "info"
    assert "near authorised limit" in res_info.summary

    # 3. 120 t vs 100 t -> 120% -> fail (> 1.0)
    res_fail = check_capacity(120.0, 100.0, t)[0]
    assert res_fail.status == "fail"
