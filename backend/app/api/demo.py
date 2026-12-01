"""Demo data endpoints for browsing and instantiating demo audit cases."""

import json
from pathlib import Path
from fastapi import APIRouter, HTTPException
import yaml

from app.core.store import CaseStore

ROOT_DIR = Path(__file__).resolve().parent.parent.parent.parent
router = APIRouter()
store = CaseStore()


@router.get("/demo/cases")
async def get_demo_cases():
    """List available demo cases (Case A and Case B only per Spec Patch v1.1)."""
    manifest_file = ROOT_DIR / "demo_data" / "manifest.yaml"
    if not manifest_file.exists():
        raise HTTPException(status_code=404, detail="Demo manifest not found")

    with open(manifest_file, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}

    cases = []
    for entry in data.get("cases", []):
        key = entry.get("key")
        if key not in ("caseA", "caseB"):
            continue
        item = dict(entry)
        case_dir = ROOT_DIR / "demo_data" / key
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
            1 for p in media_files if p.name[0].upper() in ("P", "A", "B", "C")
        )
        item["slip_count"] = sum(
            1 for p in media_files if p.name[0].upper() not in ("P", "A", "B", "C")
        )
        cases.append(item)
    return cases


@router.post("/demo/load/{key}")
async def load_demo_case(key: str):
    """Instantiate a fresh claim instance from committed demo fixtures."""
    if key not in ("caseA", "caseB", "caseC"):
        raise HTTPException(status_code=404, detail=f"Demo case {key} does not exist")

    try:
        case_id = store.create_case_from_demo(key)
        return {"case_id": case_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to load demo case: {e}")
