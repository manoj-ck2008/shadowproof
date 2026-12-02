"""Inspection endpoints: Error Level Analysis (ELA), Auditor Overrides, Shadow Caliper, and raw evidence."""

import io
from functools import lru_cache
from typing import Any

from fastapi import APIRouter, HTTPException, Response
from fastapi.responses import FileResponse
import numpy as np
from PIL import Image, ImageChops, ImageOps
from pydantic import BaseModel

from shadowproof.api.state import get_operator_signer, store
from shadowproof.checks.shadow_caliper import evaluate_shadow_caliper
from shadowproof.core.pipeline import analyze_case
from shadowproof.observers.factory import ObserverChainFactory

router = APIRouter()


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


@router.post("/cases/{case_id}/evidence/{evidence_id}/override")
async def submit_auditor_override(case_id: str, evidence_id: str, req: OverrideRequest):
    """Persist an auditor observation override and re-evaluate + re-hash the case report."""
    case = store.get_case(case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    ev_list = store.get_evidence_list(case_id)
    if not any(e.id == evidence_id for e in ev_list):
        raise HTTPException(status_code=404, detail="Evidence item not found")

    store.save_override(
        {
            "case_id": case_id,
            "evidence_id": evidence_id,
            "check_id": req.check_id,
            "auditor_name": req.auditor_name,
            "auditor_id": req.auditor_id,
            "observed": req.observed,
            "rationale": req.rationale,
        }
    )

    observer = ObserverChainFactory.from_env(store=store)
    signer, _ = get_operator_signer()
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
    return evaluate_shadow_caliper(
        base_xy=req.base_xy,
        top_xy=req.top_xy,
        tip_xy=req.tip_xy,
        sun_curve=req.sun_curve,
        uncertainty_deg=req.uncertainty_deg,
        claimed_elev_deg=req.claimed_elev_deg,
    )
