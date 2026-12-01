"""Health and system diagnostics endpoints."""

import os
from fastapi import APIRouter

from shadowproof.core.config import load_thresholds, load_weights
from shadowproof.core.paths import get_root_dir
from shadowproof.observers.cache import DiskAICache
from shadowproof.observers.prompts import PROMPT_VERSION

router = APIRouter()


@router.get("/health")
async def health_check():
    """System health check and AI availability status."""
    root_dir = get_root_dir()
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    offline_mode = os.environ.get("OFFLINE_MODE", "false").lower() in ("1", "true", "yes")
    model = os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")
    fallback_model = os.environ.get("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash-lite")

    cache = DiskAICache()
    cache_entries = cache.count_entries()

    demo_dirs = [root_dir / "demo_data" / "caseA", root_dir / "demo_data" / "caseB"]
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


@router.get("/config")
async def get_config():
    """Expose active triage weights, screening thresholds, and version."""
    thresholds = load_thresholds()
    weights_cfg = load_weights()
    return {
        "version": "2.0.0-dev",
        "screening_note": thresholds.screening_note,
        "weights_note": weights_cfg.get("note", "Review priority score. A triage ordering aid, not a probability."),
        "weights": weights_cfg.get("weights", {}),
    }
