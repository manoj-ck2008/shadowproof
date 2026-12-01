"""Tests for CPCB energy_balance and cross-document continuity checks."""

from datetime import datetime

from shadowproof.checks.common import IST
from shadowproof.checks.continuity import check_continuity, normalize_indian_plate, normalize_slip_no
from shadowproof.checks.energy_balance import check_energy_balance
from shadowproof.core.models import Case, Evidence, ExifInfo, SlipFields
from shadowproof.observers.schemas import SceneAnalysis, SceneRead
from shadowproof.storage import SQLiteCaseRepository


def _make_case(case_id: str, kwh: float | None = None, proc: str = "unspecified", origin: str = "user") -> Case:
    return Case(
        id=case_id,
        name="Test Case",
        recycler="Test Plant",
        plant_lat=13.0,
        plant_lon=77.5,
        capacity_t_per_month=500.0,
        claimed_monthly_t=400.0,
        claimed_bundle_t=15.0,
        monthly_electricity_kwh=kwh,
        process_type=proc,  # type: ignore[arg-type]
        period="2026-09",
        origin=origin,  # type: ignore[arg-type]
        created_at=datetime.now(IST),
    )


def test_energy_balance_thresholds_and_dg_assumption():
    # Missing inputs -> info
    res_info = check_energy_balance(None, 400.0, "mechanical_shredding")[0]
    assert res_info.status == "info"

    # Ghost plant: 400 t mechanical shredding with only 1,000 kWh (2.5 kWh/t < 25) -> fail + DG assumption
    res_fail = check_energy_balance(1000.0, 400.0, "mechanical_shredding")[0]
    assert res_fail.status == "fail"
    assert any("DG" in s.text for s in res_fail.derivation)

    # Normal plant: 32,000 kWh / 400 t = 80 kWh/t -> pass
    res_pass = check_energy_balance(32000.0, 400.0, "mechanical_shredding")[0]
    assert res_pass.status == "pass"


def test_indian_plate_normalization():
    assert normalize_indian_plate("KA 01 EA 4912") == "KA01EA4912"
    assert normalize_indian_plate("ka-04-mb-8172") == "KA04MB8172"
    assert normalize_indian_plate("MH OI AB I234") == "MH01AB1234"
    assert normalize_slip_no("SLIP-A-101") == "SLIPA101"


def test_continuity_serial_dedup_and_plate_load_checks(tmp_path):
    repo = SQLiteCaseRepository(data_dir=tmp_path)
    repo.register_slips(
        "prior_case_99",
        "user",
        [{"evidence_id": "S1", "slip_no_norm": "SLIP555", "vehicle_no_norm": "KA01EA4912"}],
    )

    c = _make_case("case_curr", origin="user")
    s1 = Evidence(
        id="S1",
        case_id="case_curr",
        kind="slip",
        filename="S1.jpg",
        sha256="s1",
        slip=SlipFields(
            slip_no="SLIP-555",
            date="2026-09-12",
            time="11:30",
            vehicle_no="KA-01-EA-4912",
            gross_kg=12000.0,
            tare_kg=4000.0,
            net_kg=8000.0,
            legible=True,
            confidence=0.98,
        ),
        slip_source="sidecar",
    )
    res_dup = check_continuity(c, [s1], store=repo)[0]
    assert res_dup.status == "fail"
    assert "prior_case_99" in res_dup.summary

    # Plate mismatch + empty truck warning
    s2 = Evidence(
        id="S2",
        case_id="case_curr",
        kind="slip",
        filename="S2.jpg",
        sha256="s2",
        slip=SlipFields(
            slip_no="SLIP-UNIQUE-777",
            date="2026-09-12",
            time="12:00",
            vehicle_no="KA-01-EA-4912",
            gross_kg=12000.0,
            tare_kg=4000.0,
            net_kg=8000.0,
            legible=True,
            confidence=0.98,
        ),
        slip_source="sidecar",
    )
    p1 = Evidence(
        id="P1",
        case_id="case_curr",
        kind="photo",
        role="truck_in",
        filename="P1.jpg",
        sha256="p1",
        exif=ExifInfo(taken_local=datetime(2026, 9, 12, 11, 55, tzinfo=IST)),
    )
    reads = {
        "P1": SceneRead(
            analysis=SceneAnalysis(
                time_of_day="daylight",
                sky_visible=True,
                truck_state="empty",
                visible_text=["TN 09 XY 9999"],
                confidence=0.92,
            ),
            source="ai_live",
        )
    }
    res_warn = check_continuity(c, [s2, p1], scene_reads=reads, store=repo)[0]
    assert res_warn.status == "warn"
    assert "empty" in res_warn.summary.lower()
    assert "mismatch" in res_warn.summary.lower()
