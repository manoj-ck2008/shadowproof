"""Inspection endpoints: Error Level Analysis (ELA), Auditor Overrides, Shadow Caliper, and raw evidence."""

from datetime import datetime, timezone
import io
from functools import lru_cache
import math
from typing import Any
import uuid

from fastapi import APIRouter, HTTPException, Response
from fastapi.responses import FileResponse
import numpy as np
from PIL import Image, ImageChops, ImageOps
from pydantic import BaseModel

from shadowproof.api.state import get_operator_signer, store
from shadowproof.checks.shadow_caliper import evaluate_shadow_caliper
from shadowproof.core.models import SlipFields
from shadowproof.core.pipeline import analyze_case
from shadowproof.crypto.signing import Ed25519Signer
from shadowproof.observers.factory import ObserverChainFactory
from shadowproof.observers.schemas import SceneAnalysis


def _contains_non_finite(val: Any) -> bool:
    if isinstance(val, float):
        return not math.isfinite(val)
    if isinstance(val, dict):
        return any(_contains_non_finite(v) for v in val.values())
    if isinstance(val, list):
        return any(_contains_non_finite(v) for v in val)
    return False

router = APIRouter()
Image.MAX_IMAGE_PIXELS = 50_000_000


@lru_cache(maxsize=64)
def _compute_ela_jpeg(file_path_str: str, sha256: str, quality: int = 90) -> bytes:
    """Compute informational Error Level Analysis heatmap JPEG (never an automated fail trigger)."""
    with Image.open(file_path_str) as img:
        rgb = ImageOps.exif_transpose(img).convert("RGB")
        rgb.thumbnail((1280, 1280), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        rgb.save(buf, format="JPEG", quality=quality)
        buf.seek(0)
        with Image.open(buf) as recomp:
            diff = ImageChops.difference(rgb, recomp.convert("RGB"))
            arr = np.asarray(diff, dtype=np.float32) * 18.0
            arr = np.clip(arr, 0, 255).astype(np.uint8)
            out_img = Image.fromarray(arr, mode="RGB")
            out_buf = io.BytesIO()
            out_img.save(out_buf, format="JPEG", quality=88)
            return out_buf.getvalue()


@router.get("/cases/{case_id}/evidence/{evidence_id}/ela")
async def get_evidence_ela(case_id: str, evidence_id: str):
    """Return informational Error Level Analysis JPEG heatmap for an evidence image."""
    ev_list = store.get_evidence_list(case_id)
    ev = next((e for e in ev_list if e.id == evidence_id), None)
    if ev is None:
        raise HTTPException(status_code=404, detail="Evidence item not found")
    f_path = store.get_file_path(case_id, evidence_id)
    if not f_path or not f_path.exists():
        raise HTTPException(status_code=404, detail="Evidence file not found")

    ela_bytes = _compute_ela_jpeg(str(f_path), ev.sha256 or evidence_id)
    return Response(
        content=ela_bytes,
        media_type="image/jpeg",
        headers={
            "Cache-Control": "public, max-age=3600",
            "X-ShadowProof-Notice": "Informational ELA visualization only; not an automated failure signal.",
        },
    )


@router.get("/cases/{case_id}/evidence/{evidence_id}/file")
async def get_evidence_file(case_id: str, evidence_id: str):
    """Serve stored image file for side-by-side comparison and inspector drawer."""
    f_path = store.get_file_path(case_id, evidence_id)
    if not f_path or not f_path.exists():
        raise HTTPException(status_code=404, detail="Evidence file not found")
    media_type = "image/png" if f_path.suffix.lower() == ".png" else "image/jpeg"
    return FileResponse(str(f_path), media_type=media_type, headers={"Cache-Control": "public, max-age=3600"})


class OverrideRequest(BaseModel):
    check_id: str
    auditor_name: str
    auditor_id: str | None = None
    observed: dict[str, Any]
    rationale: str


@router.get("/cases/{case_id}/overrides")
async def list_auditor_overrides(case_id: str):
    """Return signed auditor override history for a case with live signature verification status."""
    case = store.get_case(case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    _, pub_pem = get_operator_signer()
    records = store.get_overrides(case_id)
    out: list[dict[str, Any]] = []
    for rec in records:
        sig_b64 = rec.get("signature_b64")
        if sig_b64:
            unsigned_payload = {
                "id": rec.get("id"),
                "case_id": rec.get("case_id"),
                "evidence_id": rec.get("evidence_id"),
                "check_id": rec.get("check_id"),
                "auditor_name": rec.get("auditor_name"),
                "auditor_id": rec.get("auditor_id"),
                "observed": rec.get("observed"),
                "rationale": rec.get("rationale"),
                "created_at": rec.get("created_at"),
            }
            valid = Ed25519Signer.verify_payload_signature(unsigned_payload, str(sig_b64), pub_pem)
            if not valid:
                # Backward-compatible check for records created before id/created_at were included.
                legacy_payload = {
                    k: unsigned_payload[k]
                    for k in ("case_id", "evidence_id", "check_id", "auditor_name", "auditor_id", "observed", "rationale")
                }
                valid = Ed25519Signer.verify_payload_signature(legacy_payload, str(sig_b64), pub_pem)
            rec["signature_valid"] = valid
        else:
            rec["signature_valid"] = None
        out.append(rec)
    return out


@router.post("/cases/{case_id}/evidence/{evidence_id}/override")
async def submit_auditor_override(case_id: str, evidence_id: str, req: OverrideRequest):
    """Validate, cryptographically sign, persist an auditor override, and re-evaluate the case."""
    case = store.get_case(case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    ev_list = store.get_evidence_list(case_id)
    if not any(e.id == evidence_id for e in ev_list):
        raise HTTPException(status_code=404, detail="Evidence item not found")

    if req.check_id not in ("sun_scene", "slip_math"):
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported override check_id '{req.check_id}'. Must be 'sun_scene' or 'slip_math'.",
        )
    if not req.auditor_name.strip() or not req.rationale.strip():
        raise HTTPException(status_code=400, detail="auditor_name and rationale must not be empty")
    if _contains_non_finite(req.observed):
        raise HTTPException(status_code=400, detail="observed payload must not contain NaN or Infinity values")

    try:
        if req.check_id == "sun_scene":
            validated_obs = SceneAnalysis.model_validate(req.observed).model_dump()
        else:
            validated_obs = SlipFields.model_validate(req.observed).model_dump()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid observed payload for {req.check_id}: {exc}")

    if _contains_non_finite(validated_obs):
        raise HTTPException(status_code=400, detail="observed payload must not contain NaN or Infinity values")

    signer, _ = get_operator_signer()
    record_payload = {
        "id": f"ovr_{uuid.uuid4().hex[:8]}",
        "case_id": case_id,
        "evidence_id": evidence_id,
        "check_id": req.check_id,
        "auditor_name": req.auditor_name.strip(),
        "auditor_id": req.auditor_id.strip() if req.auditor_id else None,
        "observed": validated_obs,
        "rationale": req.rationale.strip(),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    sig_b64, key_fp = signer.sign_payload(record_payload)
    record_payload["signature_b64"] = sig_b64
    record_payload["key_fingerprint"] = key_fp
    store.save_override(record_payload)

    observer = ObserverChainFactory.from_env(store=store)
    async with store.get_lock(case_id):
        updated_report = await analyze_case(case_id, store, observer, signer=signer)
    return updated_report.model_dump(mode="json")


class CaliperRequest(BaseModel):
    base_xy: tuple[float, float]
    top_xy: tuple[float, float]
    tip_xy: tuple[float, float]
    sun_curve: list[list[float]]
    uncertainty_deg: float = 10.0
    claimed_elev_deg: float | None = None


@router.post("/tools/shadow-caliper")
async def run_shadow_caliper(req: CaliperRequest):
    """Evaluate perspective-honest 3-point shadow caliper geometry."""
    for pt in req.sun_curve:
        if not isinstance(pt, list) or len(pt) < 2:
            raise HTTPException(status_code=400, detail="Each sun_curve point must contain at least [minute, elevation_deg]")
    if not (1.0 <= req.uncertainty_deg <= 45.0):
        raise HTTPException(status_code=400, detail="uncertainty_deg must be between 1.0 and 45.0")
    return evaluate_shadow_caliper(
        base_xy=req.base_xy,
        top_xy=req.top_xy,
        tip_xy=req.tip_xy,
        sun_curve=req.sun_curve,
        uncertainty_deg=req.uncertainty_deg,
        claimed_elev_deg=req.claimed_elev_deg,
    )
