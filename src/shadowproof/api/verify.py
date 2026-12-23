"""Report integrity verification endpoint."""

import io
import os
import re
from fastapi import APIRouter, HTTPException, Query, Response
from fastapi.responses import HTMLResponse, JSONResponse
import qrcode

from shadowproof.api.state import get_operator_signer, store
from shadowproof.report.verify import (
    render_verify_html,
    verify_report_integrity,
    verify_report_signature,
)

router = APIRouter()

_HASH_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,128}$")


def _validate_report_hash(report_hash: str) -> str:
    if not report_hash or len(report_hash) > 128 or not _HASH_PATTERN.match(report_hash):
        raise HTTPException(status_code=400, detail="Invalid report hash format")
    return report_hash


@router.get("/verify/{report_hash}")
async def verify_report(
    report_hash: str,
    json: int = Query(0, alias="json"),
):
    """Verify cryptographic SHA-256 hash and Ed25519 signature of a stored case report."""
    _validate_report_hash(report_hash)
    stored_report = store.get_report_by_hash(report_hash)

    if stored_report is None:
        if json == 1:
            raise HTTPException(status_code=404, detail="Report hash not found")
        html_content = render_verify_html(report_hash, None, "NOT_FOUND")
        return HTMLResponse(content=html_content, status_code=404)

    is_match, status = verify_report_integrity(stored_report, report_hash)
    _, pub_pem = get_operator_signer()
    sig_valid = verify_report_signature(stored_report, pub_pem) if is_match else False
    overall_ok = is_match and (sig_valid is not False)
    redact_gps = os.environ.get("PUBLIC_REDACT_GPS", "false").lower() in ("1", "true", "yes")

    if json == 1:
        return JSONResponse(
            content={
                "ok": overall_ok,
                "match": is_match,
                "signature_valid": sig_valid,
                "status": status if sig_valid is not False else "SIGNATURE_INVALID",
                "report_hash": report_hash,
                "case_id": stored_report.get("case", {}).get("id"),
                "band": stored_report.get("band_label"),
                "material_inconsistencies": stored_report.get("material_inconsistencies", 0),
                "generated_at": stored_report.get("generated_at"),
                "canon_version": stored_report.get("canon_version"),
                "signature": stored_report.get("signature"),
            }
        )

    html_content = render_verify_html(
        report_hash, stored_report, status, redact_gps=redact_gps, signature_valid=sig_valid
    )
    return HTMLResponse(content=html_content, status_code=200)


@router.get("/api/qr/{report_hash}")
async def get_report_qr(report_hash: str):
    """Generate offline QR code image resolving to the public verify route."""
    _validate_report_hash(report_hash)
    base_url = os.environ.get("PUBLIC_BASE_URL", "http://localhost:8000").rstrip("/")
    verify_url = f"{base_url}/verify/{report_hash}"

    qr_img = qrcode.make(verify_url)
    buf = io.BytesIO()
    qr_img.save(buf, format="PNG")
    return Response(content=buf.getvalue(), media_type="image/png")
