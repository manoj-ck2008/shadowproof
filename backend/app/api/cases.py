"""Claim case management, asset upload, and SSE analysis streaming endpoints."""

import asyncio
from datetime import datetime, timezone
import io
import json
from pathlib import Path
from typing import Literal, Optional
import uuid

from fastapi import APIRouter, File, Form, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse
from PIL import Image
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

Image.MAX_IMAGE_PIXELS = 50_000_000

from app.core.models import Case, Evidence
from app.core.store import CaseStore
from app.core.pipeline import analyze_case
from app.ai.client import GeminiObserver
from app.ai.cache import compute_file_sha256
from app.checks.duplicate import compute_image_phashes
from app.checks.metadata import extract_exif
from app.report.pdf import generate_pdf_report

router = APIRouter()
store = CaseStore()


class CreateCaseRequest(BaseModel):
    name: str
    recycler: str
    plant_lat: float
    plant_lon: float
    capacity_t_per_month: float
    claimed_monthly_t: float
    claimed_bundle_t: float
    period: str  # YYYY-MM


@router.post("/cases")
async def create_case(req: CreateCaseRequest):
    """Create a new user-submitted claim case."""
    case_id = f"case_user_{uuid.uuid4().hex[:8]}"
    case_obj = Case(
        id=case_id,
        name=req.name,
        recycler=req.recycler,
        plant_lat=req.plant_lat,
        plant_lon=req.plant_lon,
        capacity_t_per_month=req.capacity_t_per_month,
        claimed_monthly_t=req.claimed_monthly_t,
        claimed_bundle_t=req.claimed_bundle_t,
        period=req.period,
        synthetic=False,
        origin="user",
        demo_key=None,
        created_at=datetime.now(timezone.utc),
    )
    store.save_case(case_obj)
    return case_obj


@router.post("/cases/{case_id}/evidence")
async def upload_evidence(
    case_id: str,
    files: list[UploadFile] = File(...),
    kinds: list[str] = Form(...),
    roles: Optional[list[str]] = Form(None),
):
    """Upload multipart evidence assets (JPEG/PNG only, max 15MB each)."""
    case = store.get_case(case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    if len(files) != len(kinds):
        raise HTTPException(status_code=400, detail="Mismatch between files and kinds counts")

    existing_evidence = store.get_evidence_list(case_id)
    new_evidence: list[Evidence] = []

    photo_idx = sum(1 for e in existing_evidence if e.kind == "photo") + 1
    slip_idx = sum(1 for e in existing_evidence if e.kind == "slip") + 1

    for i, file in enumerate(files):
        content = await file.read()
        if len(content) > 15 * 1024 * 1024:
            raise HTTPException(status_code=400, detail=f"File {file.filename} exceeds 15 MB limit")

        # Verify image using Pillow
        try:
            with Image.open(io.BytesIO(content)) as img:
                img_format = img.format
                if img_format not in ("JPEG", "PNG"):
                    raise HTTPException(status_code=400, detail=f"File {file.filename} is not JPEG or PNG")
                ext = ".jpg" if img_format == "JPEG" else ".png"
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(status_code=400, detail=f"File {file.filename} is not a valid image")

        kind = kinds[i].lower()
        if kind not in ("photo", "slip"):
            raise HTTPException(status_code=400, detail=f"Invalid kind '{kind}', must be photo or slip")

        role = roles[i] if roles and i < len(roles) else None

        if kind == "photo":
            ev_id = f"P{photo_idx}"
            photo_idx += 1
        else:
            ev_id = f"S{slip_idx}"
            slip_idx += 1

        saved_path = store.save_file(case_id, ev_id, ext, content)
        file_sha = compute_file_sha256(saved_path)

        exif_info = None
        phash_val, phash_m_val = None, None

        if kind == "photo":
            exif_info = extract_exif(saved_path)
            phash_val, phash_m_val = compute_image_phashes(saved_path)

        ev_item = Evidence(
            id=ev_id,
            case_id=case_id,
            kind=kind,
            role=role,
            filename=f"{ev_id}{ext}",
            sha256=file_sha,
            phash=phash_val,
            phash_mirror=phash_m_val,
            exif=exif_info,
            slip=None,
            slip_source=None,
        )
        new_evidence.append(ev_item)

    all_evidence = existing_evidence + new_evidence
    store.save_evidence_list(case_id, all_evidence)
    return new_evidence


@router.get("/cases/{case_id}/analyze/stream")
async def analyze_stream(case_id: str):
    """Run forensic analysis and stream SSE updates in real-time."""
    case = store.get_case(case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    observer = GeminiObserver()

    async def event_generator():
        queue: asyncio.Queue = asyncio.Queue()

        async def emit(event_type: str, data: dict):
            await queue.put({"event": event_type, "data": json.dumps(data)})

        async def worker():
            try:
                async with store.get_lock(case_id):
                    await analyze_case(case_id, store, observer, emit)
            except Exception as e:
                await queue.put({"event": "error", "data": json.dumps({"message": str(e)})})
            finally:
                await queue.put(None)  # Sentinel to end stream

        asyncio.create_task(worker())

        while True:
            msg = await queue.get()
            if msg is None:
                break
            yield msg

    return EventSourceResponse(event_generator())


@router.get("/cases/{case_id}/report")
async def get_case_report(case_id: str):
    """Fetch the latest stored report for a claim case."""
    rep = store.get_report(case_id)
    if not rep:
        raise HTTPException(status_code=404, detail="Report not generated yet for this case")
    return rep


@router.get("/cases/{case_id}/report.pdf")
async def get_case_report_pdf(case_id: str):
    """Generate and return PDF report for a claim case."""
    rep = store.get_report(case_id)
    if not rep:
        raise HTTPException(status_code=404, detail="Report not generated yet for this case")
    pdf_bytes = generate_pdf_report(rep, store)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="SHADOWPROOF-{case_id}.pdf"'
        },
    )


@router.get("/cases/{case_id}/thumb/{evidence_id}")
async def get_thumbnail(case_id: str, evidence_id: str):
    """Retrieve 640px JPEG thumbnail for an evidence item."""
    thumb_path = store.get_thumbnail_path(case_id, evidence_id)
    if not thumb_path or not thumb_path.exists():
        raise HTTPException(status_code=404, detail="Thumbnail not found")

    return FileResponse(
        str(thumb_path),
        media_type="image/jpeg",
        headers={"Cache-Control": "public, max-age=3600"},
    )
