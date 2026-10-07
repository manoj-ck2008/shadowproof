#!/usr/bin/env python3
"""Pre-warm AI cache for demo evidence files.

If GEMINI_API_KEY is available, issues structured calls to warm the cache.
If running offline or without an API key, generates synthetic high-fidelity cache entries
for demo cases A, B, and C so that the offline demo runs completely deterministic and offline.
"""

import asyncio
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "backend"))
load_dotenv(ROOT_DIR / ".env")

from app.ai.prompts import PROMPT_VERSION
from app.ai.cache import DiskAICache, compute_file_sha256
from app.ai.client import GeminiObserver
from app.core.models import Evidence


DEMO_DIR = ROOT_DIR / "demo_data"


# Deterministic ground-truth observations for synthetic demo scenes
SYNTHETIC_OBSERVATIONS = {
    "A1.jpg": {
        "time_of_day": "daylight",
        "sky_visible": True,
        "hard_shadows_visible": True,
        "artificial_lighting": False,
        "vehicles_visible": 1,
        "truck_state": "loaded",
        "visible_text": [],
        "confidence": 0.94,
        "notes": "Bright high-noon daylight scene with pronounced hard-edged cast shadows across the yard.",
    },
    "A2.jpg": {
        "time_of_day": "daylight",
        "sky_visible": True,
        "hard_shadows_visible": False,
        "artificial_lighting": False,
        "vehicles_visible": 0,
        "truck_state": "unclear",
        "visible_text": [],
        "confidence": 0.92,
        "notes": "Daylight facility view with visible sky.",
    },
    "A3.jpg": {
        "time_of_day": "daylight",
        "sky_visible": True,
        "hard_shadows_visible": False,
        "artificial_lighting": False,
        "vehicles_visible": 0,
        "truck_state": "unclear",
        "visible_text": [],
        "confidence": 0.91,
        "notes": "Daylight highway transit viewpoint.",
    },
    "B1.jpg": {
        "time_of_day": "daylight",
        "sky_visible": True,
        "hard_shadows_visible": False,
        "artificial_lighting": False,
        "vehicles_visible": 1,
        "truck_state": "loaded",
        "visible_text": [],
        "confidence": 0.95,
        "notes": "Daylight weighbridge platform ramp.",
    },
    "B2.jpg": {
        "time_of_day": "daylight",
        "sky_visible": True,
        "hard_shadows_visible": False,
        "artificial_lighting": False,
        "vehicles_visible": 0,
        "truck_state": "no_truck",
        "visible_text": [],
        "confidence": 0.95,
        "notes": "Daylight storage silo yard.",
    },
    "B3.jpg": {
        "time_of_day": "daylight",
        "sky_visible": True,
        "hard_shadows_visible": False,
        "artificial_lighting": False,
        "vehicles_visible": 0,
        "truck_state": "no_truck",
        "visible_text": [],
        "confidence": 0.95,
        "notes": "Daylight facility gate entrance.",
    },
    "C1.jpg": {
        "time_of_day": "twilight",
        "sky_visible": True,
        "hard_shadows_visible": False,
        "artificial_lighting": False,
        "vehicles_visible": 0,
        "truck_state": "unclear",
        "visible_text": [],
        "confidence": 0.85,
        "notes": "Dusk twilight illumination across yard.",
    },
    "C2.jpg": {
        "time_of_day": "daylight",
        "sky_visible": True,
        "hard_shadows_visible": False,
        "artificial_lighting": False,
        "vehicles_visible": 1,
        "truck_state": "unclear",
        "visible_text": [],
        "confidence": 0.90,
        "notes": "Daylight view without location metadata.",
    },
    "C3.jpg": {
        "time_of_day": "daylight",
        "sky_visible": True,
        "hard_shadows_visible": False,
        "artificial_lighting": False,
        "vehicles_visible": 0,
        "truck_state": "unclear",
        "visible_text": [],
        "confidence": 0.90,
        "notes": "Daylight view with editor tags in EXIF.",
    },
    "C4.jpg": {
        "time_of_day": "twilight",
        "sky_visible": True,
        "hard_shadows_visible": False,
        "artificial_lighting": False,
        "vehicles_visible": 0,
        "truck_state": "unclear",
        "confidence": 0.85,
        "notes": "Cropped near-duplicate twilight frame.",
    },
}


async def warm_cache() -> int:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    model = os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")
    cache = DiskAICache()

    demo_photo_files = []
    for c_name in ("caseA", "caseB", "caseC"):
        c_dir = DEMO_DIR / c_name
        if c_dir.exists():
            for p in sorted(c_dir.glob("*.jpg")):
                if not p.name.startswith("S"):
                    demo_photo_files.append((c_name, p))

    print(f"Warming cache for {len(demo_photo_files)} demo photos (PROMPT_VERSION={PROMPT_VERSION})...")

    if api_key and os.environ.get("OFFLINE_MODE", "false").lower() not in ("1", "true"):
        print(f"Connecting to live Gemini API ({model})...")
        obs = GeminiObserver(api_key=api_key, model=model, cache=cache)
        for c_name, p in demo_photo_files:
            sha256 = compute_file_sha256(p)
            ev = Evidence(id=p.stem, case_id=c_name, kind="photo", filename=p.name, sha256=sha256)
            res = await obs.read_scene(ev, p)
            print(f"  {c_name}/{p.name} [{res.source}]: {res.analysis.time_of_day}, conf {res.analysis.confidence:.2f}")
    else:
        print("Operating in offline/synthetic mode. Generating committed cache entries...")
        for c_name, p in demo_photo_files:
            sha256 = compute_file_sha256(p)
            obs_data = SYNTHETIC_OBSERVATIONS.get(p.name, {
                "time_of_day": "daylight",
                "sky_visible": True,
                "hard_shadows_visible": False,
                "artificial_lighting": False,
                "confidence": 0.90,
                "notes": "Default daylight synthetic reading.",
            })
            cache.put(
                sha256=sha256,
                task="scene",
                data=obs_data,
                model=model,
                prompt_version=PROMPT_VERSION,
            )
            print(f"  {c_name}/{p.name} -> cached under {sha256[:8]} ({obs_data['time_of_day']})")

    # Verify completeness
    complete, missing = cache.verify_demo_completeness([DEMO_DIR / "caseA", DEMO_DIR / "caseB"])
    if not complete:
        print(f"ERROR: Demo cache incomplete! Missing: {missing}", file=sys.stderr)
        return 1

    print(f"\nCache warmed successfully! Total entries in cache: {cache.count_entries()}")
    return 0


def main() -> None:
    code = asyncio.run(warm_cache())
    sys.exit(code)


if __name__ == "__main__":
    main()
