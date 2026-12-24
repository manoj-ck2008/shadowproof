"""Cryptographic report hashing and verification (RFC 8785 JCS + Ed25519 + legacy v1.1 fallback)."""

import html
from typing import Any

from shadowproof.crypto.canonical import compute_canonical_hash
from shadowproof.crypto.signing import Ed25519Signer


def compute_report_hash(report_dict: dict[str, Any]) -> str:
    """Compute SHA-256 hex digest of the canonical CaseReport JSON."""
    return compute_canonical_hash(report_dict)


def verify_report_integrity(stored_report: dict[str, Any], expected_hash: str) -> tuple[bool, str]:
    """Recompute report hash and verify integrity against the requested hash."""
    recomputed = compute_report_hash(stored_report)
    is_match = recomputed == expected_hash
    return is_match, "MATCH" if is_match else "MISMATCH"


def verify_report_signature(
    stored_report: dict[str, Any],
    pubkey_pem: bytes | None,
) -> bool | None:
    """Verify Ed25519 signature envelope against operator public key PEM when present."""
    sig_info = stored_report.get("signature")
    if not isinstance(sig_info, dict) or not sig_info.get("value_b64"):
        return None
    if not pubkey_pem:
        return False
    report_hash = str(stored_report.get("report_hash", ""))
    return Ed25519Signer.verify_hash_signature(report_hash, str(sig_info["value_b64"]), pubkey_pem)


def render_verify_html(
    report_hash: str,
    stored_report: dict[str, Any] | None,
    integrity_status: str,
    redact_gps: bool = False,
    signature_valid: bool | None = None,
) -> str:
    """Render public browser verification page with strict HTML escaping."""
    if stored_report is None:
        case_id = "Not Found"
        generated_at = "N/A"
        band = "N/A"
        mat_count = 0
        status_color = "#e53e3e"
        status_label = "REPORT NOT FOUND"
        status_desc = "No stored report matches the requested SHA-256 hash."
    elif integrity_status == "MATCH":
        case_id = stored_report.get("case", {}).get("id", "Unknown")
        generated_at = stored_report.get("generated_at", "Unknown")
        band = stored_report.get("band_label", "Unknown")
        mat_count = stored_report.get("material_inconsistencies", 0)
        status_color = "#2f855a"
        status_label = "MATCH"
        sig_info = stored_report.get("signature")
        if isinstance(sig_info, dict) and sig_info.get("value_b64"):
            fp = html.escape(str(sig_info.get("key_fingerprint", ""))[:24])
            if signature_valid is True:
                sig_note = f"Ed25519 signature VERIFIED (key {fp})."
            elif signature_valid is False:
                sig_note = f"Ed25519 signature INVALID for current operator key (key {fp})."
                status_color = "#c53030"
                status_label = "SIGNATURE_INVALID"
            else:
                sig_note = f"Ed25519 signature present, not verified offline (key {fp})."
        else:
            sig_note = "No Ed25519 signature envelope attached."
        status_desc = (
            "Integrity: MATCH (recomputed from the stored report).<br/>"
            "This confirms the stored report has not been altered since it was generated. "
            "It does not verify the certificates, photos or claims it analyses. "
            f"{sig_note}"
        )
    else:
        case_id = stored_report.get("case", {}).get("id", "Unknown")
        generated_at = stored_report.get("generated_at", "Unknown")
        band = stored_report.get("band_label", "Unknown")
        mat_count = stored_report.get("material_inconsistencies", 0)
        status_color = "#c53030"
        status_label = "MISMATCH"
        status_desc = (
            "Integrity: MISMATCH (computed hash differs from stored record).<br/>"
            "The stored report data does not match the requested integrity hash. "
            "The document contents may have been modified or corrupted."
        )

    safe_report_hash = html.escape(str(report_hash), quote=True)
    safe_case_id = html.escape(str(case_id), quote=True)
    safe_generated_at = html.escape(str(generated_at), quote=True)
    safe_band = html.escape(str(band), quote=True)
    safe_status_label = html.escape(str(status_label), quote=True)
    safe_title_hash = html.escape(str(report_hash)[:12], quote=True)
    gps_note = (
        '<div class="info-row"><span class="label">Privacy Mode:</span>'
        '<span class="val">Coordinates redacted on public view</span></div>'
        if redact_gps
        else ""
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>SHADOWPROOF Verification - {safe_title_hash}</title>
  <style>
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
      background: #f7fafc;
      color: #1a202c;
      margin: 0;
      padding: 40px 20px;
      display: flex;
      justify-content: center;
    }}
    .container {{
      max-width: 640px;
      width: 100%;
      background: #ffffff;
      border: 1px solid #e2e8f0;
      border-radius: 8px;
      padding: 32px;
      box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.05);
    }}
    .header {{
      border-bottom: 2px solid #edf2f7;
      padding-bottom: 16px;
      margin-bottom: 24px;
    }}
    .title {{
      font-size: 14px;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: #718096;
      font-weight: 600;
      margin: 0;
    }}
    .logo {{
      font-size: 24px;
      font-weight: 700;
      color: #2d3748;
      margin: 4px 0 0 0;
    }}
    .badge {{
      display: inline-block;
      font-size: 16px;
      font-weight: 700;
      color: {status_color};
      background: #f7fafc;
      border: 2px solid {status_color};
      padding: 8px 16px;
      border-radius: 6px;
      margin: 16px 0;
    }}
    .info-row {{
      display: flex;
      justify-content: space-between;
      padding: 10px 0;
      border-bottom: 1px solid #edf2f7;
      font-size: 14px;
    }}
    .label {{
      color: #718096;
    }}
    .val {{
      font-family: monospace;
      font-weight: 600;
      word-break: break-all;
    }}
    .desc {{
      margin-top: 24px;
      padding: 16px;
      background: #f7fafc;
      border-radius: 6px;
      font-size: 13px;
      line-height: 1.6;
      color: #4a5568;
    }}
  </style>
</head>
<body>
  <div class="container">
    <div class="header">
      <div class="title">Cryptographic Integrity Verification</div>
      <div class="logo">SHADOWPROOF REPORT</div>
    </div>
    <div>
      <div class="badge">{safe_status_label}</div>
    </div>
    <div class="info-row">
      <span class="label">Case ID:</span>
      <span class="val">{safe_case_id}</span>
    </div>
    <div class="info-row">
      <span class="label">Audit Status:</span>
      <span class="val">{safe_band} ({mat_count} material inconsistencies)</span>
    </div>
    <div class="info-row">
      <span class="label">Generated At:</span>
      <span class="val">{safe_generated_at}</span>
    </div>
    <div class="info-row">
      <span class="label">Report SHA-256:</span>
      <span class="val">{safe_report_hash}</span>
    </div>
    {gps_note}
    <div class="desc">
      {status_desc}
    </div>
  </div>
</body>
</html>
"""
