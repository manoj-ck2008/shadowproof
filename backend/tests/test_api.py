"""API endpoint tests using FastAPI test client."""

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_api_health():
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["ok"] is True
    assert "ai" in data
    assert "cache_entries" in data


def test_api_demo_cases():
    resp = client.get("/api/demo/cases")
    assert resp.status_code == 200
    cases = resp.json()
    assert len(cases) == 2
    keys = [c["key"] for c in cases]
    assert keys == ["caseA", "caseB"]
    assert cases[0]["photo_count"] == 3
    assert cases[0]["slip_count"] == 2
    assert cases[0]["declared_bundle_t"] == 15.1
    assert cases[0]["recycler"] == "Apex Green Recyclers Ltd"


def test_api_config():
    resp = client.get("/api/config")
    assert resp.status_code == 200
    cfg = resp.json()
    assert "weights" in cfg
    assert cfg["weights"]["sun_scene"] == 30


def test_api_demo_load_and_report_flow():
    # 1. Load Case A
    resp_load = client.post("/api/demo/load/caseA")
    assert resp_load.status_code == 200
    case_id = resp_load.json()["case_id"]
    assert case_id.startswith("demo_caseA_")

    # 2. Thumbnail endpoint
    resp_thumb = client.get(f"/api/cases/{case_id}/thumb/A1")
    assert resp_thumb.status_code == 200
    assert resp_thumb.headers["content-type"] == "image/jpeg"

    # 3. Analyze stream endpoint (read single event or stream response)
    with client.stream("GET", f"/api/cases/{case_id}/analyze/stream") as stream_resp:
        assert stream_resp.status_code == 200
        # Read lines from stream
        lines = []
        for line in stream_resp.iter_lines():
            if line:
                lines.append(line)
            if len(lines) > 20:
                break
        assert len(lines) > 0

    # 4. Fetch stored report
    resp_rep = client.get(f"/api/cases/{case_id}/report")
    assert resp_rep.status_code == 200
    rep = resp_rep.json()
    assert rep["material_inconsistencies"] == 4
    report_hash = rep["report_hash"]
    assert len(report_hash) == 64

    # 5. Verify endpoint JSON
    resp_verify_json = client.get(f"/verify/{report_hash}?json=1")
    assert resp_verify_json.status_code == 200
    assert resp_verify_json.json()["status"] == "MATCH"

    # 6. Verify endpoint HTML
    resp_verify_html = client.get(f"/verify/{report_hash}")
    assert resp_verify_html.status_code == 200
    assert "MATCH" in resp_verify_html.text
    assert "SHADOWPROOF REPORT" in resp_verify_html.text


def test_qr_endpoint_returns_valid_png():
    fake_hash = "a" * 64
    resp = client.get(f"/api/qr/{fake_hash}")
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "image/png"
    assert resp.content.startswith(b"\x89PNG")


def test_verify_html_escapes_xss_payload():
    from app.report.verify import render_verify_html
    payload = "<script>alert(1)</script>"
    html_out = render_verify_html(payload, None, "NOT_FOUND")
    assert "<script>" not in html_out
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html_out


def test_verify_rejects_path_traversal():
    resp = client.get("/verify/..etc")
    assert resp.status_code == 400
    resp_chars = client.get("/verify/bad$hash!")
    assert resp_chars.status_code == 400
    resp_qr = client.get("/api/qr/bad$hash!")
    assert resp_qr.status_code == 400


def test_upload_rejects_non_jpeg_png_with_exact_detail():
    import io
    from PIL import Image

    create_resp = client.post(
        "/api/cases",
        json={
            "name": "Upload Validation Case",
            "recycler": "Test Plant",
            "plant_lat": 13.0,
            "plant_lon": 77.5,
            "capacity_t_per_month": 100.0,
            "claimed_monthly_t": 50.0,
            "claimed_bundle_t": 5.0,
            "period": "2026-09",
        },
    )
    assert create_resp.status_code == 200
    case_id = create_resp.json()["id"]

    buf = io.BytesIO()
    Image.new("RGB", (32, 32), color=(100, 120, 140)).save(buf, format="WEBP")
    buf.seek(0)

    up_resp = client.post(
        f"/api/cases/{case_id}/evidence",
        files=[("files", ("bad.webp", buf.getvalue(), "image/webp"))],
        data={"kinds": "photo"},
    )
    assert up_resp.status_code == 400
    assert "not JPEG or PNG" in up_resp.json()["detail"]
