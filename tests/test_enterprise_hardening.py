"""Regression tests verifying Wave 1-5 enterprise hardening fixes."""

import asyncio
from datetime import datetime, timezone
import io
import json
from pathlib import Path
import zipfile

from fastapi.testclient import TestClient
from PIL import Image
import pytest

from shadowproof.api.main import app
from shadowproof.checks.continuity import normalize_indian_plate
from shadowproof.checks.geo import check_geo, point_in_polygon
from shadowproof.checks.metadata import extract_exif
from shadowproof.checks.slips import check_slip_math
from shadowproof.checks.sun_scene import check_sun_scene
from shadowproof.checks.tonnage_match import check_tonnage_match
from shadowproof.checks.weather_scene import check_weather_scene
from shadowproof.core.bands import compute_triage_score
from shadowproof.core.engine import _classify_evidence_kind, _safe_extract_zip
from shadowproof.core.models import Case, CheckResult, Evidence, ExifInfo, SlipFields
from shadowproof.core.pipeline import analyze_case
from shadowproof.core.profiles import load_profile
from shadowproof.crypto.bundle import verify_spbundle
from shadowproof.mcp.server import _validate_mcp_path
from shadowproof.observers.ollama import is_allowed_offline_endpoint
from shadowproof.observers.rapidocr_slip import parse_slip_ocr_text
from shadowproof.observers.schemas import SceneAnalysis
from shadowproof.storage.sqlite_repo import SQLiteCaseRepository


def test_profile_thresholds_not_clobbered_by_legacy_defaults(tmp_path):
    """carbon_mrv plant_warn_m (1500m) must survive pipeline execution."""
    repo = SQLiteCaseRepository(data_dir=tmp_path)
    case = Case(
        id="case_carbon_1",
        name="Carbon MRV Test",
        recycler="Forest Plot 7",
        profile_id="carbon_mrv",
        plant_lat=0.0,
        plant_lon=0.0,
        capacity_t_per_month=0.0,
        claimed_monthly_t=0.0,
        claimed_bundle_t=0.0,
        period="2026-09",
        origin="user",
        created_at=datetime.now(timezone.utc),
    )
    repo.save_case(case)

    class _DummyObs:
        async def read_scene(self, ev, p):
            from shadowproof.observers.schemas import SceneRead
            return SceneRead(analysis=SceneAnalysis(time_of_day="daylight", sky_visible=True, confidence=0.9), source="ai_live")

        async def read_slip(self, ev, p):
            from shadowproof.observers.schemas import SlipRead
            return SlipRead(fields=SlipFields(legible=False, confidence=0.0), source="offline_unavailable")

    report = asyncio.run(analyze_case("case_carbon_1", repo, _DummyObs()))
    assert report.thresholds["profile_id"] == "carbon_mrv"
    assert report.thresholds["geo"]["plant_warn_m"] == 1500.0
    assert report.thresholds["geo"]["speed_fail_kmh"] == 130.0


def test_strict_profile_loader_rejects_unknown():
    with pytest.raises(ValueError, match="Unknown profile"):
        load_profile("osint_general", strict=True)


def test_gps_less_photo_uses_plant_timezone(tmp_path):
    p = tmp_path / "sunset.jpg"
    Image.new("RGB", (64, 64), (200, 200, 200)).save(p, format="JPEG")
    exif = extract_exif(p, fallback_tz="UTC")
    assert exif.tz_iana is None
    assert _classify_evidence_kind(p, sidecar_exists=False) == "photo"

    # At 18:00 local in London (summer BST +01:00) the sun is still well above horizon.
    ev = Evidence(
        id="LON1",
        case_id="c_lon",
        kind="photo",
        filename="LON1.jpg",
        sha256="lonsha",
        exif=ExifInfo(taken_local=datetime(2026, 6, 21, 18, 0), tz_assumed=True, tz_iana=None),
    )
    obs = SceneAnalysis(time_of_day="daylight", sky_visible=True, hard_shadows_visible=True, confidence=0.95)
    res = check_sun_scene(ev, obs, "ai_live", 51.5074, -0.1278)[0]
    assert res.status == "pass"
    assert res.data["tz_name"] == "Europe/London"
    assert "IST" not in res.summary


def test_polygon_hole_and_road_velocity_check():
    donut = {
        "type": "Polygon",
        "coordinates": [
            [[0.0, 0.0], [10.0, 0.0], [10.0, 10.0], [0.0, 10.0], [0.0, 0.0]],
            [[3.0, 3.0], [7.0, 3.0], [7.0, 7.0], [3.0, 7.0], [3.0, 3.0]],
        ],
    }
    assert point_in_polygon(1.0, 1.0, donut) is True
    assert point_in_polygon(5.0, 5.0, donut) is False

    # 105 km/h straight-line * 1.25 tortuosity = 131.25 km/h estimated road speed (> 120 fail)
    t0 = datetime(2026, 9, 12, 10, 0, tzinfo=timezone.utc)
    t1 = datetime(2026, 9, 12, 11, 0, tzinfo=timezone.utc)
    p1 = Evidence(id="P1", case_id="c", kind="photo", filename="P1.jpg", sha256="1", exif=ExifInfo(taken_local=t0, lat=0.0, lon=0.0))
    p2 = Evidence(id="P2", case_id="c", kind="photo", filename="P2.jpg", sha256="2", exif=ExifInfo(taken_local=t1, lat=0.945, lon=0.0))
    res = check_geo([p1, p2], 0.0, 0.0)
    case_res = next(r for r in res if r.scope == "case")
    assert case_res.status == "fail"
    assert case_res.data["legs"][0]["road_kmh"] > 120.0


def test_weather_missing_scene_and_rapidocr_tonnes_and_bh_plate(tmp_path):
    ev = Evidence(
        id="W1",
        case_id="c1",
        kind="photo",
        filename="W1.jpg",
        sha256="w1",
        exif=ExifInfo(taken_local=datetime(2026, 9, 12, 12, 0, tzinfo=timezone.utc), lat=13.0, lon=77.5),
    )
    res_none = asyncio.run(check_weather_scene(ev, None, 13.0, 77.5, offline_mode=True, cache_dir=tmp_path))[0]
    assert res_none.status == "info"

    fields = parse_slip_ocr_text(
        ["GROSS WT: 12.5 MT", "TARE WT: 4.5 MT", "NET WT: 8.0 MT", "22 BH 1234 AB"],
        confidence=0.9,
        line_scores=[0.95, 0.92, 0.60, 0.9],
    )
    assert fields.gross_kg == 12500.0
    assert fields.tare_kg == 4500.0
    assert fields.net_kg == 8000.0
    assert fields.confidence == 0.6
    assert normalize_indian_plate("22 BH 1234 AB") == "22BH1234AB"


def test_slip_negative_weights_and_illegible_tonnage_excluded():
    bad_slip = Evidence(
        id="S1",
        case_id="c",
        kind="slip",
        filename="S1.jpg",
        sha256="s1",
        slip=SlipFields(gross_kg=-100.0, tare_kg=0.0, net_kg=-100.0, legible=True, confidence=1.0),
        slip_source="sidecar",
    )
    res = check_slip_math(bad_slip, "2026-09")[0]
    assert res.status == "info"

    illegible = Evidence(
        id="S2",
        case_id="c",
        kind="slip",
        filename="S2.jpg",
        sha256="s2",
        slip=SlipFields(gross_kg=10000.0, tare_kg=4000.0, net_kg=6000.0, legible=False, confidence=0.2),
        slip_source="ocr_local",
    )
    ton = check_tonnage_match([illegible], claimed_bundle_t=6.0)[0]
    assert ton.status == "info"


def test_security_zip_loopback_mcp_and_override_validation(tmp_path, monkeypatch):
    # Zip traversal blocked via backslash & prefix
    bad_zip = tmp_path / "bad.zip"
    with zipfile.ZipFile(bad_zip, "w") as zf:
        zf.writestr("..\\evil.txt", b"x")
    with pytest.raises(ValueError, match="Unsafe zip path"):
        _safe_extract_zip(bad_zip, tmp_path / "out")

    # Loopback bypass rejected; explicit allowlist permits Docker host
    assert is_allowed_offline_endpoint("http://127.0.0.1:11434") is True
    assert is_allowed_offline_endpoint("http://localhost.evil.com:11434") is False
    monkeypatch.setenv("SHADOWPROOF_ALLOWED_AI_HOSTS", "ollama")
    assert is_allowed_offline_endpoint("http://ollama:11434") is True

    # MCP path guard blocks outside directories
    monkeypatch.setenv("SHADOWPROOF_MCP_ALLOWED_DIRS", str(tmp_path))
    with pytest.raises(ValueError, match="Access denied"):
        _validate_mcp_path(str(Path.cwd() / "README.md"))

    # Unmanifested file rejected by verify_spbundle
    bun = tmp_path / "extra.spbundle.zip"
    with zipfile.ZipFile(bun, "w") as zf:
        zf.writestr("manifest.json", json.dumps({"files": {"report.json": "0" * 64}}))
        zf.writestr("report.json", json.dumps({"report_hash": "0" * 64}))
        zf.writestr("sneaky.txt", b"unlisted")
    ver = verify_spbundle(bun)
    assert ver.ok is False
    assert any("Unmanifested" in e for e in ver.errors)

    # Signed override rejects invalid check_id and blank rationale
    client = TestClient(app)
    case_id = client.post("/api/demo/load/caseA").json()["case_id"]
    bad_ovr = client.post(
        f"/api/cases/{case_id}/evidence/A1/override",
        json={"check_id": "invalid_check", "auditor_name": "Auditor", "observed": {}, "rationale": "x"},
    )
    assert bad_ovr.status_code == 400
    blank_ovr = client.post(
        f"/api/cases/{case_id}/evidence/A1/override",
        json={"check_id": "sun_scene", "auditor_name": "Auditor", "observed": {}, "rationale": "   "},
    )
    assert blank_ovr.status_code == 400


def test_triage_score_and_signed_override_and_c2pa_populated():
    score = compute_triage_score(
        [
            CheckResult(id="sun_scene", question="light", scope="item", status="fail", title="t", summary="s", derivation=[]),
            CheckResult(id="metadata", question="light", scope="item", status="warn", title="t", summary="s", derivation=[]),
        ],
        {"sun_scene": 30, "metadata": 5},
    )
    assert score == 32  # 30 + round(2.5) (Python round-half-to-even)

    client = TestClient(app)
    case_id = client.post("/api/demo/load/caseD").json()["case_id"]
    rep = client.post(f"/api/cases/{case_id}/analyze").json()
    d1 = next(e for e in rep["evidence"] if e["id"] == "D1")
    assert d1["c2pa"] is not None
    assert d1["c2pa"]["present"] is True

    # /verify confirms Ed25519 signature status
    vr = client.get(f"/verify/{rep['report_hash']}?json=1").json()
    assert vr["signature_valid"] is True
    assert vr["status"] == "MATCH"

    # Case A pool duplicate check executes ORB when pool_orig.jpg is mapped
    case_a = client.post("/api/demo/load/caseA").json()["case_id"]
    rep_a = client.post(f"/api/cases/{case_a}/analyze").json()
    assert "caseC" in [c["key"] for c in client.get("/api/demo/cases?include_fixtures=true").json()]
    assert rep_a["material_inconsistencies"] == 4


def test_no_api_import_cycle():
    import shadowproof.api
    import shadowproof.api.main
    assert shadowproof.api.main.app is not None
    assert not hasattr(shadowproof.api, "app")


def test_wave6_security_geo_pool_override_and_auth(tmp_path, monkeypatch):
    # 1. Null Island (0, 0) skips plant proximity check with status='info'
    t0 = datetime(2026, 9, 12, 10, 0, tzinfo=timezone.utc)
    p1 = Evidence(id="N1", case_id="cn", kind="photo", filename="N1.jpg", sha256="n1", exif=ExifInfo(taken_local=t0, lat=12.97, lon=77.59))
    geo_res = check_geo([p1], 0.0, 0.0)
    assert any(r.status == "info" and "not specified" in r.title.lower() for r in geo_res)

    # 2. Historical pool row with only d0 + d4 must expose horizontal_mirror, never rot90/rot270
    repo = SQLiteCaseRepository(data_dir=tmp_path)
    with repo._connect() as conn:
        conn.execute("DELETE FROM phash_index")
        conn.execute(
            """
            INSERT INTO phash_index (case_id, evidence_id, origin, phash_d0, phash_d4)
            VALUES (?, ?, ?, ?, ?)
            """,
            ("seed", "HIST_M", "seed", "0000000000000000", "ffffffffffffffff"),
        )
        conn.commit()
    pool = repo.get_pool()
    assert len(pool) == 1
    assert pool[0]["dihedral_hashes"] == []
    assert pool[0]["phash_mirror"] == "ffffffffffffffff"

    # 3. Streaming zip cap aborts oversized archive
    big_zip = tmp_path / "bomb.zip"
    monkeypatch.setattr("shadowproof.core.engine.MAX_BUNDLE_UNCOMPRESSED_BYTES", 1024)
    with zipfile.ZipFile(big_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("huge.txt", b"A" * 4096)
    with pytest.raises(ValueError, match="100 MB uncompressed limit"):
        _safe_extract_zip(big_zip, tmp_path / "out_bomb")

    # 4. import-zip blocks case.json mass-assignment & handles sidecars cleanly
    client = TestClient(app)
    zbuf = io.BytesIO()
    img_buf = io.BytesIO()
    Image.new("RGB", (64, 64), (120, 120, 120)).save(img_buf, format="JPEG")
    with zipfile.ZipFile(zbuf, "w") as zf:
        zf.writestr("case.json", json.dumps({"name": "Safe Zip", "origin": "demo", "demo_key": "caseA", "profile_id": "carbon_mrv"}))
        zf.writestr("sub/S1.jpg", img_buf.getvalue())
        zf.writestr("sub/S1.json", json.dumps({"gross_kg": "not-a-number"}))
    zbuf.seek(0)
    resp = client.post(
        "/api/cases/import-zip",
        files={"file": ("bundle.zip", zbuf.getvalue(), "application/zip")},
        data={"profile_id": "ewaste_cpcb_in"},
    )
    assert resp.status_code == 200
    cid = resp.json()["case_id"]
    assert "sub/S1.json" in resp.json()["skipped_files"]
    stored_case = next(c["case"] for c in client.get("/api/cases?limit=20").json() if c["case"]["id"] == cid)
    assert stored_case["origin"] == "user"
    assert stored_case["demo_key"] is None
    assert stored_case["profile_id"] == "ewaste_cpcb_in"

    # 5. Override rejects NaN/Inf and signs id + created_at; GET reports signature_valid=True
    bad_nan = client.post(
        f"/api/cases/{cid}/evidence/S1/override",
        content=json.dumps({"check_id": "slip_math", "auditor_name": "Auditor", "observed": {"gross_kg": float("nan")}, "rationale": "test"}),
        headers={"Content-Type": "application/json"},
    )
    assert bad_nan.status_code == 400
    ok_ovr = client.post(
        f"/api/cases/{cid}/evidence/S1/override",
        json={
            "check_id": "slip_math",
            "auditor_name": "Priya Nair",
            "observed": {"gross_kg": 1000.0, "tare_kg": 400.0, "net_kg": 600.0, "legible": True, "confidence": 1.0},
            "rationale": "Verified on paper ticket.",
        },
    )
    assert ok_ovr.status_code == 200
    history = client.get(f"/api/cases/{cid}/overrides").json()
    assert len(history) == 1
    assert history[0]["signature_valid"] is True

    # 6. verify_bundle(.json) honors trusted_pubkey_pem
    from shadowproof.core.engine import verify_bundle
    from shadowproof.crypto.signing import Ed25519Signer

    rep = ok_ovr.json()
    rep_path = tmp_path / "rep.json"
    rep_path.write_text(json.dumps(rep), encoding="utf-8")
    _, wrong_pub, _ = Ed25519Signer.generate_keypair_files(tmp_path, name="wrong")
    bad_ver = verify_bundle(rep_path, trusted_pubkey_pem=wrong_pub)
    assert bad_ver["ok"] is False
    assert bad_ver["signature_valid"] is False

    # 7. Auth session cookie flow
    monkeypatch.setenv("SHADOWPROOF_API_KEY", "test-secret-123")
    assert client.get("/api/cases").status_code == 401
    assert client.post("/api/auth/session", json={"api_key": "wrong"}).status_code == 401
    login = client.post("/api/auth/session", json={"api_key": "test-secret-123"})
    assert login.status_code == 200
    assert "httponly" in login.headers.get("set-cookie", "").lower()
    assert "samesite=strict" in login.headers.get("set-cookie", "").lower()
    assert client.get("/api/cases").status_code == 200
    client.delete("/api/auth/session")
    assert client.get("/api/cases").status_code == 401
