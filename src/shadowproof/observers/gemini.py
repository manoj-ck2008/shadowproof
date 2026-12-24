"""Gemini VLM observer client with caching, jittered retry, and offline fallbacks."""

import asyncio
import os
from pathlib import Path
import random

from shadowproof.core.models import Evidence, SlipFields
from shadowproof.observers.cache import DiskAICache, compute_file_sha256
from shadowproof.observers.fallback import analyze_scene_heuristic
from shadowproof.observers.prompts import PROMPT_VERSION, SCENE_PROMPT, SLIP_PROMPT
from shadowproof.observers.protocol import Observer, preprocess_image_bytes
from shadowproof.observers.schemas import SceneAnalysis, SceneRead, SlipRead


def _is_non_retryable(exc: Exception) -> bool:
    if isinstance(exc, ImportError):
        return True
    msg = str(exc).lower()
    return any(tok in msg for tok in ("401", "403", "404", "invalid api key", "api_key_invalid", "not found"))


class GeminiObserver:
    """Production observer implementing cache-first lookup, Gemini Flash, and offline fallbacks."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        fallback_model: str | None = None,
        thinking_level: str | None = None,
        offline_mode: bool | None = None,
        cache: DiskAICache | None = None,
        timeout_s: float = 35.0,
    ):
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY", "").strip()
        self.model = model or os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")
        self.fallback_model = fallback_model or os.environ.get("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash-lite")
        self.thinking_level = thinking_level or os.environ.get("GEMINI_THINKING_LEVEL", "low")
        env_offline = os.environ.get("OFFLINE_MODE", "false").lower() in ("1", "true", "yes")
        self.offline_mode = offline_mode if offline_mode is not None else env_offline
        self.cache = cache or DiskAICache()
        self.timeout_s = float(os.environ.get("GEMINI_TIMEOUT_S", str(timeout_s)))
        self.semaphore = asyncio.Semaphore(4)
        self._client = None

    def _get_client(self):
        if self._client is None and not self.offline_mode and self.api_key:
            from google import genai
            self._client = genai.Client(api_key=self.api_key)
        return self._client

    async def read_scene(self, evidence: Evidence, path: Path) -> SceneRead:
        """Analyze photo scene: check cache, then live Gemini, then OpenCV heuristic."""
        sha256 = evidence.sha256 or compute_file_sha256(path)

        cached_data, cached_model = self.cache.get(
            sha256=sha256,
            task="scene",
            prompt_version=PROMPT_VERSION,
            model=self.model,
        )
        if cached_data is not None:
            analysis = SceneAnalysis.model_validate(cached_data)
            return SceneRead(analysis=analysis, source="ai_cached", model=cached_model)

        if self.offline_mode or not self.api_key:
            analysis = await asyncio.to_thread(analyze_scene_heuristic, path)
            return SceneRead(analysis=analysis, source="heuristic", model=None)

        client = self._get_client()
        if client is None:
            analysis = await asyncio.to_thread(analyze_scene_heuristic, path)
            return SceneRead(analysis=analysis, source="heuristic", model=None)

        jpeg_bytes = await asyncio.to_thread(preprocess_image_bytes, path)
        from google.genai import types

        async with self.semaphore:
            for attempt in range(3):
                try:
                    resp = await asyncio.wait_for(
                        client.aio.models.generate_content(
                            model=self.model,
                            contents=[
                                types.Part.from_bytes(data=jpeg_bytes, mime_type="image/jpeg"),
                                SCENE_PROMPT,
                            ],
                            config=types.GenerateContentConfig(
                                response_mime_type="application/json",
                                response_schema=SceneAnalysis,
                                thinking_config=types.ThinkingConfig(thinking_level=self.thinking_level),  # type: ignore[arg-type]
                            ),
                        ),
                        timeout=self.timeout_s,
                    )
                    if not resp.text:
                        raise ValueError("Empty response text from Gemini API")
                    analysis = SceneAnalysis.model_validate_json(resp.text)
                    self.cache.put(
                        sha256=sha256,
                        task="scene",
                        data=analysis.model_dump(),
                        model=self.model,
                        prompt_version=PROMPT_VERSION,
                    )
                    return SceneRead(analysis=analysis, source="ai_live", model=self.model)
                except Exception as exc:
                    if _is_non_retryable(exc):
                        break
                    if attempt < 2:
                        await asyncio.sleep((2 ** attempt) * 0.5 + random.uniform(0.0, 0.3))
                        continue

            try:
                resp = await asyncio.wait_for(
                    client.aio.models.generate_content(
                        model=self.fallback_model,
                        contents=[
                            types.Part.from_bytes(data=jpeg_bytes, mime_type="image/jpeg"),
                            SCENE_PROMPT,
                        ],
                        config=types.GenerateContentConfig(
                            response_mime_type="application/json",
                            response_schema=SceneAnalysis,
                        ),
                    ),
                    timeout=self.timeout_s,
                )
                if not resp.text:
                    raise ValueError("Empty fallback response text from Gemini API")
                analysis = SceneAnalysis.model_validate_json(resp.text)
                self.cache.put(
                    sha256=sha256,
                    task="scene",
                    data=analysis.model_dump(),
                    model=self.fallback_model,
                    prompt_version=PROMPT_VERSION,
                )
                return SceneRead(analysis=analysis, source="ai_live", model=self.fallback_model)
            except Exception:
                pass

        analysis = await asyncio.to_thread(analyze_scene_heuristic, path)
        return SceneRead(analysis=analysis, source="heuristic", model=None)

    async def read_slip(self, evidence: Evidence, path: Path) -> SlipRead:
        """Extract weighbridge slip values: check sidecar, then cache, then Gemini, then offline."""
        import json

        sidecar_path = path.with_suffix(".json")
        if sidecar_path.exists():
            try:
                with open(sidecar_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    fields = SlipFields.model_validate(data)
                    return SlipRead(fields=fields, source="sidecar", model=None)
            except Exception:
                pass

        sha256 = evidence.sha256 or compute_file_sha256(path)

        cached_data, cached_model = self.cache.get(
            sha256=sha256,
            task="slip",
            prompt_version=PROMPT_VERSION,
            model=self.model,
        )
        if cached_data is not None:
            fields = SlipFields.model_validate(cached_data)
            return SlipRead(fields=fields, source="ai_cached", model=cached_model)

        if self.offline_mode or not self.api_key:
            return SlipRead(
                fields=SlipFields(legible=False, confidence=0.0),
                source="offline_unavailable",
                model=None,
            )

        client = self._get_client()
        if client is None:
            return SlipRead(fields=SlipFields(legible=False, confidence=0.0), source="offline_unavailable", model=None)

        jpeg_bytes = await asyncio.to_thread(preprocess_image_bytes, path)
        from google.genai import types

        async with self.semaphore:
            for attempt in range(3):
                try:
                    resp = await asyncio.wait_for(
                        client.aio.models.generate_content(
                            model=self.model,
                            contents=[
                                types.Part.from_bytes(data=jpeg_bytes, mime_type="image/jpeg"),
                                SLIP_PROMPT,
                            ],
                            config=types.GenerateContentConfig(
                                response_mime_type="application/json",
                                response_schema=SlipFields,
                            ),
                        ),
                        timeout=self.timeout_s,
                    )
                    if not resp.text:
                        raise ValueError("Empty slip response text from Gemini API")
                    fields = SlipFields.model_validate_json(resp.text)
                    self.cache.put(
                        sha256=sha256,
                        task="slip",
                        data=fields.model_dump(),
                        model=self.model,
                        prompt_version=PROMPT_VERSION,
                    )
                    return SlipRead(fields=fields, source="ai_live", model=self.model)
                except Exception as exc:
                    if _is_non_retryable(exc):
                        break
                    if attempt < 2:
                        await asyncio.sleep((2 ** attempt) * 0.5 + random.uniform(0.0, 0.3))
                        continue

            try:
                resp = await asyncio.wait_for(
                    client.aio.models.generate_content(
                        model=self.fallback_model,
                        contents=[
                            types.Part.from_bytes(data=jpeg_bytes, mime_type="image/jpeg"),
                            SLIP_PROMPT,
                        ],
                        config=types.GenerateContentConfig(
                            response_mime_type="application/json",
                            response_schema=SlipFields,
                        ),
                    ),
                    timeout=self.timeout_s,
                )
                if not resp.text:
                    raise ValueError("Empty fallback slip response text from Gemini API")
                fields = SlipFields.model_validate_json(resp.text)
                self.cache.put(
                    sha256=sha256,
                    task="slip",
                    data=fields.model_dump(),
                    model=self.fallback_model,
                    prompt_version=PROMPT_VERSION,
                )
                return SlipRead(fields=fields, source="ai_live", model=self.fallback_model)
            except Exception:
                pass

        return SlipRead(fields=SlipFields(legible=False, confidence=0.0), source="offline_unavailable", model=None)


__all__ = ["GeminiObserver", "Observer", "preprocess_image_bytes"]
