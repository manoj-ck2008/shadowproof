"""Tests for Typer+Rich CLI and MCP Server v2 tools."""

import json
from pathlib import Path
from typer.testing import CliRunner

from shadowproof.cli.main import app as cli_app
from shadowproof.mcp.server import (
    audit_claim_bundle,
    check_weighbridge_math,
    compute_solar_position,
    create_mcp_server,
    inspect_c2pa_credentials,
    verify_report_bundle,
)

runner = CliRunner()


def test_cli_profiles_keygen_audit_and_verify(tmp_path):
    res_prof = runner.invoke(cli_app, ["profiles", "list"])
    assert res_prof.exit_code == 0
    assert "ewaste_cpcb_in" in res_prof.stdout

    keys_dir = tmp_path / "keys"
    res_kg = runner.invoke(cli_app, ["keygen", "--out", str(keys_dir)])
    assert res_kg.exit_code == 0
    priv_p = keys_dir / "shadowproof.key.pem"
    pub_p = keys_dir / "shadowproof.pub.pem"
    assert priv_p.exists() and pub_p.exists()

    pdf_p = tmp_path / "caseA.pdf"
    bundle_p = tmp_path / "caseA.spbundle.zip"
    res_audit = runner.invoke(
        cli_app,
        [
            "audit",
            "demo_data/caseA",
            "--offline",
            "--json",
            "--pdf",
            str(pdf_p),
            "--bundle",
            str(bundle_p),
            "--sign-key",
            str(priv_p),
            "--fail-on",
            "high",
        ],
    )
    assert res_audit.exit_code == 2  # Case A is HIGH band
    parsed = json.loads(res_audit.stdout)
    assert parsed["material_inconsistencies"] == 4
    assert pdf_p.exists() and pdf_p.stat().st_size > 5000
    assert bundle_p.exists()

    res_verify = runner.invoke(
        cli_app, ["verify", str(bundle_p), "--pubkey", str(pub_p), "--json"]
    )
    assert res_verify.exit_code == 0
    v_parsed = json.loads(res_verify.stdout)
    assert v_parsed["ok"] is True
    assert v_parsed["signature_valid"] is True


def test_mcp_server_and_tools():
    srv = create_mcp_server()
    assert srv is not None

    solar = compute_solar_position(13.0287, 77.5199, "2026-09-12T18:58:00+05:30")
    assert solar["elevation_deg"] < -6.0
    assert solar["expected_shadow_bearing_deg"] >= 0.0

    slip = check_weighbridge_math(11200.0, 4980.0, 7100.0)
    assert slip["status"] == "fail"
    assert slip["data"]["difference_kg"] == 880.0

    c2pa_res = inspect_c2pa_credentials("demo_data/caseA/A1.jpg")
    assert c2pa_res["status"] == "info"

    rep = audit_claim_bundle("demo_data/caseB", offline=True)
    assert rep["band"] == "LOW"
    assert rep["material_inconsistencies"] == 0
