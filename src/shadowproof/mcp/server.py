"""Official MCP Server v2 for SHADOWPROOF deterministic forensic tools."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from astral import Observer
from astral.sun import azimuth, elevation, sun

from shadowproof.checks.provenance import check_provenance
from shadowproof.checks.slips import check_slip_math
from shadowproof.checks.timezone import format_tz_offset, resolve_local_tz
from shadowproof.core.config import SlipThresholds
from shadowproof.core.engine import audit_directory, verify_bundle
from shadowproof.core.models import Evidence, SlipFields


def audit_claim_bundle(path: str, profile: str = "ewaste_cpcb_in", offline: bool = True) -> dict[str, Any]:
    """Audit a claim directory or .zip bundle and return the structured CaseReport summary."""
    report = audit_directory(path=Path(path), offline=offline, profile_id=profile)
    return report.model_dump(mode="json")


def verify_report_bundle(path: str, pubkey_path: str | None = None) -> dict[str, Any]:
    """Verify a JSON report or .spbundle.zip archive offline."""
    return verify_bundle(report_or_bundle=Path(path), trusted_pubkey_pem=pubkey_path)


def compute_solar_position(lat: float, lon: float, timestamp_iso: str) -> dict[str, Any]:
    """Compute solar elevation, azimuth, expected shadow bearing, and sunset for coordinates and time."""
    dt = datetime.fromisoformat(timestamp_iso)
    tz_name = "explicit"
    if dt.tzinfo is None:
        tz, tz_name, _ = resolve_local_tz(lat, lon)
        dt = dt.replace(tzinfo=tz)
    obs = Observer(latitude=lat, longitude=lon)
    elev = elevation(obs, dt)
    az = azimuth(obs, dt)
    s = sun(obs, date=dt.date(), tzinfo=dt.tzinfo or timezone.utc)
    return {
        "lat": lat,
        "lon": lon,
        "timestamp": dt.isoformat(),
        "timezone": tz_name,
        "tz_offset": format_tz_offset(dt),
        "elevation_deg": round(elev, 2),
        "azimuth_deg": round(az, 1),
        "expected_shadow_bearing_deg": round((az + 180.0) % 360.0, 1),
        "sunrise": s["sunrise"].strftime("%H:%M"),
        "sunset": s["sunset"].strftime("%H:%M"),
    }


def inspect_c2pa_credentials(image_path: str) -> dict[str, Any]:
    """Inspect embedded C2PA Content Credentials offline for an image file."""
    p = Path(image_path)
    ev = Evidence(id=p.stem, case_id="mcp_inspect", kind="photo", filename=p.name, sha256="")
    res = check_provenance(ev, p)
    return res[0].model_dump(mode="json") if res else {"status": "info", "summary": "No photo inspected"}


def check_weighbridge_math(
    gross_kg: float,
    tare_kg: float,
    net_kg: float,
    tolerance_kg: float = 20.0,
) -> dict[str, Any]:
    """Check weighbridge arithmetic conservation (gross - tare = net) within tolerance."""
    ev = Evidence(
        id="SLIP_MCP",
        case_id="mcp_check",
        kind="slip",
        filename="slip.jpg",
        sha256="",
        slip=SlipFields(gross_kg=gross_kg, tare_kg=tare_kg, net_kg=net_kg, legible=True, confidence=1.0),
        slip_source="deterministic",
    )
    res = check_slip_math(ev, case_period="", thresholds=SlipThresholds(tolerance_kg=tolerance_kg))[0]
    return res.model_dump(mode="json")


def create_mcp_server():
    """Instantiate the MCPServer v2 exposing SHADOWPROOF forensic tools."""
    from mcp.server.mcpserver import MCPServer

    server = MCPServer(
        name="shadowproof-mcp",
        title="SHADOWPROOF Forensic Screening Server",
        description="Deterministic physical, arithmetic, spatial, and C2PA forensic screening tools.",
        version="2.0.0",
    )
    server.tool()(audit_claim_bundle)
    server.tool()(verify_report_bundle)
    server.tool()(compute_solar_position)
    server.tool()(inspect_c2pa_credentials)
    server.tool()(check_weighbridge_math)
    return server


def main() -> None:
    """Launch SHADOWPROOF MCP server over stdio."""
    server = create_mcp_server()
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
