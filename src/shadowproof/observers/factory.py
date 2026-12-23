"""Factory building sovereign observer chains from environment configuration."""

import os
from typing import Any

from shadowproof.observers.cache import DiskAICache
from shadowproof.observers.gemini import GeminiObserver
from shadowproof.observers.human import HumanReviewObserver
from shadowproof.observers.ollama import OllamaObserver
from shadowproof.observers.openai_compat import OpenAICompatObserver
from shadowproof.observers.protocol import Observer
from shadowproof.observers.rapidocr_slip import RapidOCRSlipObserver
from shadowproof.observers.schemas import SceneRead, SlipRead


class ChainedObserver:
    """Combines a primary VLM observer with optional local RapidOCR slip fallback."""

    def __init__(self, primary: Observer, slip_ocr: RapidOCRSlipObserver | None = None):
        self.primary = primary
        self.slip_ocr = slip_ocr

    async def read_scene(self, evidence, path) -> SceneRead:
        return await self.primary.read_scene(evidence, path)

    async def read_slip(self, evidence, path) -> SlipRead:
        res = await self.primary.read_slip(evidence, path)
        if (res.source == "offline_unavailable" or not res.fields.legible) and self.slip_ocr is not None:
            ocr_res = await self.slip_ocr.read_slip(evidence, path)
            if ocr_res.source == "ocr_local":
                return ocr_res
        return res


class ObserverChainFactory:
    """Constructs the configured sovereign observer chain from env vars."""

    @staticmethod
    def from_env(
        store: Any | None = None,
        offline_mode: bool | None = None,
        cache: DiskAICache | None = None,
    ) -> Observer:
        provider = os.environ.get("SHADOWPROOF_AI_PROVIDER", "auto").strip().lower()
        env_off = os.environ.get("OFFLINE_MODE", "false").lower() in ("1", "true", "yes")
        off = offline_mode if offline_mode is not None else env_off
        disk_cache = cache or DiskAICache()

        primary: Observer
        if provider == "ollama":
            primary = OllamaObserver(offline_mode=off, cache=disk_cache)
        elif provider in ("openai", "openai_compat", "vllm"):
            primary = OpenAICompatObserver(offline_mode=off, cache=disk_cache)
        elif provider == "heuristic":
            primary = GeminiObserver(offline_mode=True, cache=disk_cache)
        else:
            # auto: prefer explicit local VLM env vars when no GEMINI_API_KEY is supplied
            if (os.environ.get("OLLAMA_MODEL") or os.environ.get("OLLAMA_BASE_URL")) and not os.environ.get("GEMINI_API_KEY"):
                primary = OllamaObserver(offline_mode=off, cache=disk_cache)
            elif (os.environ.get("OPENAI_BASE_URL") or os.environ.get("OPENAI_MODEL")) and not os.environ.get("GEMINI_API_KEY"):
                primary = OpenAICompatObserver(offline_mode=off, cache=disk_cache)
            else:
                primary = GeminiObserver(offline_mode=off, cache=disk_cache)

        enable_ocr = os.environ.get("SHADOWPROOF_LOCAL_OCR", "true").lower() in ("1", "true", "yes")
        slip_ocr = RapidOCRSlipObserver() if enable_ocr else None
        chained = ChainedObserver(primary=primary, slip_ocr=slip_ocr)
        return HumanReviewObserver(inner=chained, store=store)
