"""Demo data endpoints for browsing and instantiating demo audit cases."""

import json
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse
import yaml

from shadowproof.api.state import store
from shadowproof.core.paths import get_root_dir

router = APIRouter()


def _hydrate_demo_entry(root_dir, entry: dict, group: str) -> dict:
    key = entry.get("key")
    item = dict(entry)
    item["group"] = group
    case_dir = root_dir / "demo_data" / str(key)
    case_json = case_dir / "case.json"
    if case_json.exists():
        with open(case_json, "r", encoding="utf-8") as cf:
            c_meta = json.load(cf)
        item["recycler"] = c_meta.get("recycler")
        item["period"] = c_meta.get("period")
        item["declared_bundle_t"] = c_meta.get("claimed_bundle_t")
        item["plant_lat"] = c_meta.get("plant_lat")
        item["plant_lon"] = c_meta.get("plant_lon")
    media_files = [
        p for p in case_dir.glob("*.*")
        if p.suffix.lower() in (".jpg", ".jpeg", ".png")
    ]
    item["photo_count"] = sum(
        1 for p in media_files if p.name[0].upper() in ("P", "A", "B", "C", "D")
    )
    item["slip_count"] = sum(
        1 for p in media_files if p.name[0].upper() not in ("P", "A", "B", "C", "D")
    )
    return item


@router.get("/demo/cases")
async def get_demo_cases(include_fixtures: bool = Query(False)):
    """List reference demo cases (caseA, caseB), optionally including calibration fixtures (caseC, caseD)."""
    root_dir = get_root_dir()
    manifest_file = root_dir / "demo_data" / "manifest.yaml"
    if not manifest_file.exists():
        raise HTTPException(status_code=404, detail="Demo manifest not found")

    with open(manifest_file, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}

    cases = []
    for entry in data.get("cases", []):
        if entry.get("key") not in ("caseA", "caseB"):
            continue
        cases.append(_hydrate_demo_entry(root_dir, entry, "demo"))
    if include_fixtures:
        for entry in data.get("fixtures", []):
            cases.append(_hydrate_demo_entry(root_dir, entry, "fixture"))
    return cases


@router.get("/demo/pool/{evidence_id}")
async def get_demo_pool_image(evidence_id: str):
    """Serve historical seed pool photo for side-by-side comparison studio."""
    if evidence_id in ("P_HISTORICAL_01", "P_HIST_01", "pool_orig"):
        pool_path = get_root_dir() / "demo_data" / "pool_orig.jpg"
        if pool_path.exists():
            return FileResponse(str(pool_path), media_type="image/jpeg")
    raise HTTPException(status_code=404, detail="Historical pool image not found")


@router.post("/demo/load/{key}")
async def load_demo_case(key: str):
    """Instantiate a fresh claim instance from committed demo fixtures."""
    if key not in ("caseA", "caseB", "caseC", "caseD"):
        raise HTTPException(status_code=404, detail=f"Demo case {key} does not exist")

    try:
        case_id = store.create_case_from_demo(key)
        return {"case_id": case_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to load demo case: {e}")
