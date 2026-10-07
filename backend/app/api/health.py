"""Health and system diagnostics endpoint."""

import os
from pathlib import Path
from fastapi import APIRouter
from app.ai.cache import DiskAICache
from app.ai.prompts import PROMPT_VERSION

ROOT_DIR = Path(__file__).resolve().parent.parent.parent.parent
router = APIRouter()


@router.get("/health")
async def health_check():
    """System health check and AI availability status."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    offline_mode = os.environ.get("OFFLINE_MODE", "false").lower() in ("1", "true", "yes")
    model = os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")
    fallback_model = os.environ.get("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash-lite")

    cache = DiskAICache()
    cache_entries = cache.count_entries()

    demo_dirs = [ROOT_DIR / "demo_data" / "caseA", ROOT_DIR / "demo_data" / "caseB"]
    cache_complete, missing_cache = cache.verify_demo_completeness(demo_dirs, prompt_version=PROMPT_VERSION)

    if offline_mode:
        ai_state = "offline"
    elif not api_key:
        ai_state = "no_key"
    else:
        ai_state = "ready"

    return {
        "ok": True,
        "ai": ai_state,
        "model": model,
        "fallback_model": fallback_model,
        "offline_mode": offline_mode,
        "cache_entries": cache_entries,
        "demo_cache_complete": cache_complete,
        "missing_demo_cache": missing_cache,
    }
