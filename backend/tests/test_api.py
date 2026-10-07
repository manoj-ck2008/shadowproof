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
