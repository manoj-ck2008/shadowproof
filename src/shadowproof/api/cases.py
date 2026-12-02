"""Claim case management, ZIP intake, SSE analysis streaming, PDF & .spbundle export."""

import asyncio
from datetime import datetime, timezone
import io
import json
from pathlib import Path
from typing import Optional
import uuid
import zipfile

from fastapi import APIRouter, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse
from PIL import Image
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from shadowproof.api.state import get_operator_signer, store
from shadowproof.checks.duplicate import compute_dihedral_hashes
from shadowproof.checks.metadata import extract_exif
from shadowproof.core.models import Case, Evidence, SlipFields
from shadowproof.core.pipeline import analyze_case
from shadowproof.crypto.bundle import export_spbundle
from shadowproof.observers.cache import compute_file_sha256
from shadowproof.observers.factory import ObserverChainFactory
from shadowproof.report.pdf import generate_pdf_report

Image.MAX_IMAGE_PIXELS = 50_000_000
MAX_ZIP_UNCOMPRESSED_BYTES = 100 * 1024 * 1024

router = APIRouter()


class CreateCaseRequest(BaseModel):
    name: str
    recycler: str
    plant_lat: float
    plant_lon: float
    capacity_t_per_month: float
    claimed_monthly_t: float
    claimed_bundle_t: float
    period: str
    profile_id: str = "ewaste_cpcb_in"
    monthly_electricity_kwh: float | None = None
    process_type: str = "unspecified"


@router.get("/cases")
async def list_cases():
    """List recent stored cases with latest report summary if available."""
    cases = store.list_cases()
    out = []
    for c in cases[:50]:
        rep = store.get_report(c.id)
        out.append(
            {
                "case": c.model_dump(mode="json"),
                "band": rep.get("band") if rep else None,
                "band_label": rep.get("band_label") if rep else None,
                "material_inconsistencies": rep.get("material_inconsistencies") if rep else None,
                "warnings": rep.get("warnings") if rep else None,
                "report_hash": rep.get("report_hash") if rep else None,
            }
        )
    return out


@router.post("/cases")
async def create_case(req: CreateCaseRequest):
    """Create a new user-submitted claim case."""
    case_id = f"case_user_{uuid.uuid4().hex[:8]}"
    case_obj = Case(
        id=case_id,
        name=req.name,
        recycler=req.recycler,
        profile_id=req.profile_id,
        plant_lat=req.plant_lat,
        plant_lon=req.plant_lon,
        capacity_t_per_month=req.capacity_t_per_month,
        claimed_monthly_t=req.claimed_monthly_t,
        claimed_bundle_t=req.claimed_bundle_t,
        monthly_electricity_kwh=req.monthly_electricity_kwh,
        process_type=req.process_type,  # type: ignore[arg-type]
        period=req.period,
        synthetic=False,
        origin="user",
        demo_key=None,
        created_at=datetime.now(timezone.utc),
    )
    store.save_case(case_obj)
    return case_obj


@router.post("/cases/import-zip")
async def import_case_zip(
    file: UploadFile = File(...),
    profile_id: str = Form("ewaste_cpcb_in"),
):
    """Import a claim bundle .zip archive with strict zip-slip & 100 MB decompression bounds."""
    raw = await file.read()
    if len(raw) > 100 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="ZIP archive exceeds 100 MB limit")

    try:
        zf = zipfile.ZipFile(io.BytesIO(raw), "r")
    except zipfile.BadZipFile:
        raise HTTPException(status_code=400, detail="Invalid ZIP archive")

    total_uncompressed = 0
    safe_entries: list[tuple[zipfile.ZipInfo, Path]] = []
    with zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            rel = Path(info.filename)
            if rel.is_absolute() or ".." in rel.parts:
                raise HTTPException(status_code=400, detail=f"Unsafe path in ZIP archive: {info.filename}")
            if "__MACOSX" in rel.parts or rel.name.startswith("._"):
                continue
            total_uncompressed += info.file_size
            if total_uncompressed > MAX_ZIP_UNCOMPRESSED_BYTES:
                raise HTTPException(status_code=400, detail="Uncompressed ZIP payload exceeds 100 MB limit")
            safe_entries.append((info, rel))

        case_id = f"case_zip_{uuid.uuid4().hex[:8]}"
        meta: dict = {
            "id": case_id,
            "name": Path(file.filename or "ZIP Import").stem,
            "recycler": "Imported Facility",
            "profile_id": profile_id,
            "plant_lat": 13.0287,
            "plant_lon": 77.5199,
            "capacity_t_per_month": 500.0,
            "claimed_monthly_t": 0.0,
            "claimed_bundle_t": 0.0,
            "period": datetime.now(timezone.utc).strftime("%Y-%m"),
            "synthetic": False,
            "origin": "user",
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        sidecars: dict[str, dict] = {}
        media_blobs: list[tuple[str, bytes]] = []
        for info, rel in safe_entries:
            data_bytes = zf.read(info.filename)
            if rel.name == "case.json":
                try:
                    parsed_meta = json.loads(data_bytes.decode("utf-8"))
                except Exception:
                    raise HTTPException(status_code=400, detail="Invalid JSON in case.json inside ZIP archive")
                parsed_meta.update({"id": case_id, "origin": "user"})
                meta.update(parsed_meta)
            elif rel.suffix.lower() == ".json":
                try:
                    sidecars[rel.stem] = json.loads(data_bytes.decode("utf-8"))
                except Exception:
                    pass
            elif rel.suffix.lower() in (".jpg", ".jpeg", ".png"):
                media_blobs.append((rel.name, data_bytes))

        case_obj = Case.model_validate(meta)
        store.save_case(case_obj)

        evidence_list: list[Evidence] = []
        for fname, content in media_blobs:
            stem = Path(fname).stem
            try:
                with Image.open(io.BytesIO(content)) as img:
                    if img.format not in ("JPEG", "PNG"):
                        continue
                    ext = ".jpg" if img.format == "JPEG" else ".png"
            except Exception:
                continue

            kind = "slip" if stem.upper().startswith("S") else "photo"
            ev_id = stem
            saved_path = store.save_file(case_id, ev_id, ext, content)
            sha = compute_file_sha256(saved_path)

            exif_info = extract_exif(saved_path) if kind == "photo" else None
            dihedral_vals, dhash_val = compute_dihedral_hashes(saved_path) if kind == "photo" else (None, None)
            slip_fields = SlipFields.model_validate(sidecars[stem]) if (kind == "slip" and stem in sidecars) else None

            evidence_list.append(
                Evidence(
                    id=ev_id,
                    case_id=case_id,
                    kind=kind,  # type: ignore[arg-type]
                    filename=f"{ev_id}{ext}",
                    sha256=sha,
                    phash=dihedral_vals[0] if dihedral_vals else None,
                    phash_mirror=dihedral_vals[4] if dihedral_vals else None,
                    dihedral_hashes=dihedral_vals,
                    dhash=dhash_val,
                    exif=exif_info,
                    slip=slip_fields,
                    slip_source="sidecar" if slip_fields else None,
                )
            )

        store.save_evidence_list(case_id, evidence_list)
        return {"case_id": case_id, "evidence_count": len(evidence_list)}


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
        dihedral_vals, dhash_val = None, None

        if kind == "photo":
            exif_info = extract_exif(saved_path)
            dihedral_vals, dhash_val = compute_dihedral_hashes(saved_path)
            phash_val, phash_m_val = dihedral_vals[0], dihedral_vals[4]

        ev_item = Evidence(
            id=ev_id,
            case_id=case_id,
            kind=kind,  # type: ignore[arg-type]
            role=role,  # type: ignore[arg-type]
            filename=f"{ev_id}{ext}",
            sha256=file_sha,
            phash=phash_val,
            phash_mirror=phash_m_val,
            dihedral_hashes=dihedral_vals,
            dhash=dhash_val,
            exif=exif_info,
            slip=None,
            slip_source=None,
        )
        new_evidence.append(ev_item)

    all_evidence = existing_evidence + new_evidence
    store.save_evidence_list(case_id, all_evidence)
    return new_evidence


@router.post("/cases/{case_id}/analyze")
async def analyze_case_sync(case_id: str):
    """Run synchronous forensic analysis on a case and return signed CaseReport JSON."""
    case = store.get_case(case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    observer = ObserverChainFactory.from_env(store=store)
    signer, _ = get_operator_signer()
    async with store.get_lock(case_id):
        report = await analyze_case(case_id, store, observer, signer=signer)
    return report.model_dump(mode="json")


@router.get("/cases/{case_id}/analyze/stream")
async def analyze_stream(case_id: str, request: Request):
    """Run forensic analysis and stream SSE updates with sequence IDs, heartbeat, and disconnect cancel."""
    case = store.get_case(case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    observer = ObserverChainFactory.from_env(store=store)
    signer, _ = get_operator_signer()

    async def event_generator():
        queue: asyncio.Queue = asyncio.Queue()
        seq = 0

        async def emit(event_type: str, data: dict):
            nonlocal seq
            seq += 1
            await queue.put({"id": str(seq), "event": event_type, "data": json.dumps(data)})

        async def worker():
            try:
                async with store.get_lock(case_id):
                    await analyze_case(case_id, store, observer, emit, signer=signer)
            except asyncio.CancelledError:
                raise
            except Exception as e:
                await queue.put({"event": "error", "data": json.dumps({"message": str(e)})})
            finally:
                await queue.put(None)

        worker_task = asyncio.create_task(worker())
        try:
            while True:
                if await request.is_disconnected():
                    worker_task.cancel()
                    break
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=15.0)
                except asyncio.TimeoutError:
                    yield {"comment": "keepalive"}
                    continue
                if msg is None:
                    break
                yield msg
        finally:
            if not worker_task.done():
                worker_task.cancel()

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
        headers={"Content-Disposition": f'attachment; filename="SHADOWPROOF-{case_id}.pdf"'},
    )


@router.get("/cases/{case_id}/report.spbundle.zip")
async def get_case_spbundle(case_id: str):
    """Export self-verifying .spbundle.zip archive for offline audit."""
    rep = store.get_report(case_id)
    if not rep:
        raise HTTPException(status_code=404, detail="Report not generated yet for this case")

    if not rep.get("signature"):
        signer, pub_pem = get_operator_signer()
        sig = signer.sign_hash(rep["report_hash"], canon_version=rep.get("canon_version") or "jcs-rfc8785-v1")
        rep["signature"] = sig.model_dump(mode="json")
        store.save_report(case_id, rep, rep["report_hash"])
    else:
        _, pub_pem = get_operator_signer()

    pdf_bytes = generate_pdf_report(rep, store)
    bundle_bytes = export_spbundle(rep, pdf_bytes, pubkey_pem=pub_pem)
    return Response(
        content=bundle_bytes,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="SHADOWPROOF-{case_id}.spbundle.zip"'},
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
