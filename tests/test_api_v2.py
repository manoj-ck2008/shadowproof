"""Tests for hardened FastAPI v2 endpoints: ZIP intake, .spbundle, ELA, overrides, pubkey, auth."""

import io
import zipfile
from fastapi.testclient import TestClient

from shadowproof.api.main import app
from shadowproof.crypto.bundle import verify_spbundle

client = TestClient(app)


def test_well_known_pubkey_and_config():
    res_pub = client.get("/.well-known/shadowproof-pubkey.pem")
    assert res_pub.status_code == 200
    assert b"BEGIN PUBLIC KEY" in res_pub.content

    res_cfg = client.get("/api/config")
    assert res_cfg.status_code == 200
    cfg = res_cfg.json()
    assert len(cfg["profiles"]) >= 5


def test_spbundle_download_ela_and_override(tmp_path):
    res_load = client.post("/api/demo/load/caseA")
    assert res_load.status_code == 200
    case_id = res_load.json()["case_id"]

    with client.stream("GET", f"/api/cases/{case_id}/analyze/stream") as stream_resp:
        assert stream_resp.status_code == 200
        for _ in stream_resp.iter_lines():
            pass

    # Download .spbundle.zip and verify offline with /.well-known pubkey
    res_bun = client.get(f"/api/cases/{case_id}/report.spbundle.zip")
    assert res_bun.status_code == 200
    bun_path = tmp_path / "dl.spbundle.zip"
    bun_path.write_bytes(res_bun.content)
    pub_pem = client.get("/.well-known/shadowproof-pubkey.pem").content
    ver = verify_spbundle(bun_path, trusted_pubkey_pem=pub_pem)
    assert ver.ok is True
    assert ver.signature_valid is True

    # ELA heatmap
    res_ela = client.get(f"/api/cases/{case_id}/evidence/A1/ela")
    assert res_ela.status_code == 200
    assert res_ela.headers["content-type"] == "image/jpeg"
    assert "Informational" in res_ela.headers["x-shadowproof-notice"]

    # Auditor override flips A1 scene reading to night -> sun_scene changes from fail to pass
    res_ovr = client.post(
        f"/api/cases/{case_id}/evidence/A1/override",
        json={
            "check_id": "sun_scene",
            "auditor_name": "Inspector Mehta",
            "observed": {
                "time_of_day": "night",
                "sky_visible": False,
                "hard_shadows_visible": False,
                "confidence": 1.0,
            },
            "rationale": "Site bay floodlights confirmed.",
        },
    )
    assert res_ovr.status_code == 200
    rep_after = res_ovr.json()
    assert rep_after["material_inconsistencies"] == 3
    assert rep_after["signature"] is not None


def test_sync_analyze_endpoint_and_docs_csp():
    load_res = client.post("/api/demo/load/caseA")
    assert load_res.status_code == 200
    case_id = load_res.json()["case_id"]

    res_an = client.post(f"/api/cases/{case_id}/analyze")
    assert res_an.status_code == 200
    rep = res_an.json()
    assert rep["band"] == "HIGH"
    assert rep["signature"] is not None

    docs_res = client.get("/docs")
    assert docs_res.status_code == 200
    assert "cdn.jsdelivr.net" in docs_res.headers.get("content-security-policy", "")


def test_sdk_audit_directory_populates_dihedral_hashes():
    from pathlib import Path
    from shadowproof.core.engine import audit_directory

    rep = audit_directory(Path("demo_data/caseA"), offline=True)
    photos = [e for e in rep.evidence if e.kind == "photo"]
    assert len(photos) >= 1
    assert photos[0].dihedral_hashes is not None
    assert len(photos[0].dihedral_hashes) == 8
    assert photos[0].dhash is not None


def test_import_zip_and_zip_slip_guard():
    # Reject zip-slip
    bad_buf = io.BytesIO()
    with zipfile.ZipFile(bad_buf, "w") as zf:
        zf.writestr("../../evil.txt", b"boom")
    res_bad = client.post(
        "/api/cases/import-zip",
        files={"file": ("bad.zip", bad_buf.getvalue(), "application/zip")},
    )
    assert res_bad.status_code == 400

    # Valid ZIP from demo caseB
    from pathlib import Path

    good_buf = io.BytesIO()
    with zipfile.ZipFile(good_buf, "w") as zf:
        for p in Path("demo_data/caseB").glob("*.*"):
            zf.write(p, arcname=p.name)
    res_ok = client.post(
        "/api/cases/import-zip",
        files={"file": ("caseB.zip", good_buf.getvalue(), "application/zip")},
    )
    assert res_ok.status_code == 200
    assert res_ok.json()["evidence_count"] == 5


def test_bearer_auth_and_security_headers(monkeypatch):
    monkeypatch.setenv("SHADOWPROOF_API_KEY", "secret-token-123")
    res_unauth = client.get("/api/cases")
    assert res_unauth.status_code == 401
    res_health = client.get("/api/health")
    assert res_health.status_code == 200
    assert "content-security-policy" in res_health.headers
    res_ok = client.get("/api/cases", headers={"Authorization": "Bearer secret-token-123"})
    assert res_ok.status_code == 200
    assert "worker-src 'self' blob:" in res_ok.headers.get("content-security-policy", "")

    # Bad JSON in case.json inside zip -> 400 (not 500)
    bad_json_buf = io.BytesIO()
    with zipfile.ZipFile(bad_json_buf, "w") as zf:
        zf.writestr("__MACOSX/._case.json", b"\x00\x05\x16\x07")
        zf.writestr("case.json", b"{not valid json")
    res_bad_json = client.post(
        "/api/cases/import-zip",
        files={"file": ("corrupt.zip", bad_json_buf.getvalue(), "application/zip")},
        headers={"Authorization": "Bearer secret-token-123"},
    )
    assert res_bad_json.status_code == 400
