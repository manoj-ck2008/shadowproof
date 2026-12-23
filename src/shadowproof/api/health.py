"""Health, configuration, and operator public key endpoints."""

import os
from fastapi import APIRouter, Response

from shadowproof import __version__
from shadowproof.api.state import get_operator_signer
from shadowproof.core.config import load_thresholds, load_weights
from shadowproof.core.paths import get_root_dir
from shadowproof.core.profiles import list_profiles
from shadowproof.observers.cache import DiskAICache
from shadowproof.observers.ollama import is_allowed_offline_endpoint
from shadowproof.observers.prompts import PROMPT_VERSION

router = APIRouter()
well_known_router = APIRouter()


@router.get("/health")
async def health_check():
    """System health check and AI availability status."""
    root_dir = get_root_dir()
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    offline_mode = os.environ.get("OFFLINE_MODE", "false").lower() in ("1", "true", "yes")
    provider = os.environ.get("SHADOWPROOF_AI_PROVIDER", "auto").strip().lower()
    if provider == "ollama":
        model = os.environ.get("OLLAMA_MODEL", "qwen2.5vl:7b")
        local_url = os.environ.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    elif provider in ("openai", "openai_compat", "vllm"):
        model = os.environ.get("OPENAI_MODEL", "Qwen/Qwen2.5-VL-7B-Instruct")
        local_url = os.environ.get("OPENAI_BASE_URL", "http://127.0.0.1:8080/v1")
    elif provider == "heuristic":
        model = "hsv-heuristic"
        local_url = ""
    else:
        model = os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")
        local_url = ""
    fallback_model = os.environ.get("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash-lite")

    cache = DiskAICache()
    cache_entries = cache.count_entries()

    demo_dirs = [root_dir / "demo_data" / k for k in ("caseA", "caseB", "caseC", "caseD")]
    cache_complete, missing_cache = cache.verify_demo_completeness(demo_dirs, prompt_version=PROMPT_VERSION)

    if provider in ("ollama", "openai", "openai_compat", "vllm") and (not offline_mode or is_allowed_offline_endpoint(local_url)):
        ai_state = "ready"
    elif offline_mode or provider == "heuristic":
        ai_state = "offline"
    elif not api_key:
        ai_state = "no_key"
    else:
        ai_state = "ready"

    return {
        "ok": True,
        "ai": ai_state,
        "provider": provider,
        "model": model,
        "fallback_model": fallback_model,
        "offline_mode": offline_mode,
        "cache_entries": cache_entries,
        "demo_cache_complete": cache_complete,
        "missing_demo_cache": missing_cache,
    }


@router.get("/config")
async def get_config():
    """Expose active domain profiles, triage weights, screening thresholds, and version."""
    thresholds = load_thresholds()
    weights_cfg = load_weights()
    profiles = [
        {
            "profile_id": p.profile_id,
            "display_name": p.display_name,
            "jurisdiction": p.jurisdiction,
            "default_timezone": p.default_timezone,
            "weather_enabled": p.weather_enabled,
            "enabled_checks": p.enabled_checks,
        }
        for p in list_profiles()
    ]
    return {
        "version": __version__,
        "screening_note": thresholds.screening_note,
        "weights_note": weights_cfg.get("note", "Review priority score. A triage ordering aid, not a probability."),
        "weights": weights_cfg.get("weights", {}),
        "profiles": profiles,
    }


@well_known_router.get("/.well-known/shadowproof-pubkey.pem")
async def well_known_pubkey():
    """Expose operator Ed25519 public key PEM for offline bundle verification."""
    _, pub_pem = get_operator_signer()
    return Response(content=pub_pem, media_type="application/x-pem-file")
