"""Offline hermetic verification tests ensuring complete operation without network access."""

import asyncio
import os
import socket
import time
from unittest.mock import patch
import pytest
from starlette.testclient import TestClient

from app.core.store import CaseStore
from app.core.pipeline import analyze_case
from app.ai.client import GeminiObserver
from app.report.verify import compute_report_hash, verify_report_integrity
from app.main import app

client = TestClient(app)


orig_connect = socket.socket.connect


def block_external_network(self, address, *args, **kwargs):
    """Hermetic barrier that forbids external network connections while allowing local loopback."""
    if isinstance(address, tuple) and len(address) >= 2:
        host = str(address[0])
        if host in ("127.0.0.1", "localhost", "::1"):
            return orig_connect(self, address, *args, **kwargs)
    raise RuntimeError(f"Forbidden external network connection to {address} attempted in offline test")


@pytest.fixture(autouse=True)
def enforce_offline_environment(monkeypatch):
    """Set OFFLINE_MODE=true and block raw socket connections for true hermetic validation."""
    monkeypatch.setenv("OFFLINE_MODE", "true")
    monkeypatch.setattr(socket.socket, "connect", block_external_network)


def test_offline_case_a_execution_and_invariants():
    """Case A must execute offline in <= 2.0s and yield exactly 4 material contradictions."""
    store = CaseStore()
    case_id = store.create_case_from_demo("caseA")
    observer = GeminiObserver(offline_mode=True)

    start_time = time.perf_counter()
    report = asyncio.run(analyze_case(case_id, store, observer))
    duration_s = time.perf_counter() - start_time

    # Performance invariant: offline execution finishes in <= 2.0s
    assert duration_s <= 2.0, f"Analysis took {duration_s:.3f}s, exceeding 2.0s limit"

    # Material contradiction count
    assert report.material_inconsistencies == 4
    assert set(report.material_checks) == {"sun_scene", "duplicate", "slip_math", "geo"}
    assert report.band == "HIGH"
    assert report.band_label == "Priority review"

    # 1. Sun scene physical contradiction
    sun_res = next(r for r in report.results if r.id == "sun_scene")
    assert sun_res.status == "fail"
    mandatory_phrase = "This does not prove manipulation. It shows that the supplied timestamp and the observed lighting cannot both be right."
    assert mandatory_phrase in sun_res.summary
    limits_phrase = "Assumes the device clock and the location are correct. Indoor or artificially lit scenes can differ."
    assert limits_phrase in sun_res.summary

    # 2. Duplicate image reuse against pool
    dup_res = next(r for r in report.results if r.id == "duplicate")
    assert dup_res.status == "fail"

    # 3. Weighbridge arithmetic contradiction
    slip_res = next(r for r in report.results if r.id == "slip_math" and "S2" in r.evidence_ids)
    assert slip_res.status == "fail"
    assert slip_res.data.get("difference_kg") == 880.0

    # 4. Spatial / velocity contradiction
    geo_res = next(r for r in report.results if r.id == "geo" and r.scope == "case")
    assert geo_res.status == "fail"

    # Other checks must be clean
    tonnage_res = next(r for r in report.results if r.id == "tonnage_match")
    assert tonnage_res.status == "pass"

    capacity_res = next(r for r in report.results if r.id == "capacity")
    assert capacity_res.status == "info"


def test_offline_case_b_clean_claim():
    """Case B must run offline and produce zero fails, zero warns, and LOW band."""
    store = CaseStore()
    case_id = store.create_case_from_demo("caseB")
    observer = GeminiObserver(offline_mode=True)

    start_time = time.perf_counter()
    report = asyncio.run(analyze_case(case_id, store, observer))
    duration_s = time.perf_counter() - start_time

    assert duration_s <= 2.0
    assert report.material_inconsistencies == 0
    assert report.warnings == 0
    assert report.band == "LOW"
    assert report.band_label == "No material inconsistency detected"

    for r in report.results:
        assert r.status in ("pass", "info")


def test_offline_report_verification_match_and_mismatch():
    """Report integrity endpoint must return MATCH for original report and MISMATCH when altered."""
    store = CaseStore()
    case_id = store.create_case_from_demo("caseA")
    observer = GeminiObserver(offline_mode=True)
    report = asyncio.run(analyze_case(case_id, store, observer))
    report_hash = report.report_hash

    # Authentic report check
    res_match = client.get(f"/verify/{report_hash}?json=1")
    assert res_match.status_code == 200
    data_match = res_match.json()
    assert data_match["status"] == "MATCH"
    assert data_match["match"] is True

    # Tampered report in memory
    raw_dict = report.model_dump(mode="json")
    raw_dict["material_inconsistencies"] = 0  # Tampering with findings count
    is_match, status_str = verify_report_integrity(raw_dict, report_hash)
    assert is_match is False
    assert status_str == "MISMATCH"
