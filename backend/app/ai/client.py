"""AI observer client with caching, graceful offline degradation, and fallback strategies."""

import asyncio
import io
import json
import os
from pathlib import Path
from typing import Protocol, runtime_checkable
from PIL import Image, ImageOps

from app.core.models import Evidence, SlipFields
from app.ai.schemas import SceneAnalysis, SceneRead, SlipRead
from app.ai.prompts import PROMPT_VERSION, SCENE_PROMPT, SLIP_PROMPT
from app.ai.cache import DiskAICache, compute_file_sha256
from app.ai.fallback import analyze_scene_heuristic


@runtime_checkable
class Observer(Protocol):
    """Protocol for AI / computer-vision observers."""

    async def read_scene(self, evidence: Evidence, path: Path) -> SceneRead:
        ...

    async def read_slip(self, evidence: Evidence, path: Path) -> SlipRead:
        ...


def preprocess_image_bytes(path: Path, max_side: int = 1280, quality: int = 85) -> bytes:
    """Preprocess image: transpose EXIF, downscale to max_side, save as JPEG without EXIF tags."""
    with Image.open(path) as img:
        img_trans = ImageOps.exif_transpose(img).convert("RGB")
        w, h = img_trans.size
        if max(w, h) > max_side:
            scale = max_side / float(max(w, h))
            new_size = (max(1, int(w * scale)), max(1, int(h * scale)))
            img_trans = img_trans.resize(new_size, Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        img_trans.save(buf, format="JPEG", quality=quality)
        return buf.getvalue()


class GeminiObserver:
    """Production observer implementing cache-first lookup, Gemini 3.8 Flash, and offline fallbacks."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        fallback_model: str | None = None,
        thinking_level: str | None = None,
        offline_mode: bool | None = None,
        cache: DiskAICache | None = None,
    ):
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY", "").strip()
        self.model = model or os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")
        self.fallback_model = fallback_model or os.environ.get("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash-lite")
        self.thinking_level = thinking_level or os.environ.get("GEMINI_THINKING_LEVEL", "low")
        env_offline = os.environ.get("OFFLINE_MODE", "false").lower() in ("1", "true", "yes")
        self.offline_mode = offline_mode if offline_mode is not None else env_offline
        self.cache = cache or DiskAICache()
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

        # 1. Cache lookup
        cached_data, cached_model = self.cache.get(
            sha256=sha256,
            task="scene",
            prompt_version=PROMPT_VERSION,
            model=self.model,
        )
        if cached_data is not None:
            analysis = SceneAnalysis.model_validate(cached_data)
            return SceneRead(analysis=analysis, source="ai_cached", model=cached_model)

        # 2. If offline or no API key, execute heuristic
        if self.offline_mode or not self.api_key:
            analysis = await asyncio.to_thread(analyze_scene_heuristic, path)
            return SceneRead(analysis=analysis, source="heuristic", model=None)

        # 3. Live Gemini call
        client = self._get_client()
        if client is None:
            analysis = await asyncio.to_thread(analyze_scene_heuristic, path)
            return SceneRead(analysis=analysis, source="heuristic", model=None)

        jpeg_bytes = await asyncio.to_thread(preprocess_image_bytes, path)

        from google.genai import types

        async with self.semaphore:
            # Try primary model
            for attempt in range(2):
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
                                thinking_config=types.ThinkingConfig(thinking_level=self.thinking_level),
                            ),
                        ),
                        timeout=20,
                    )
                    analysis = SceneAnalysis.model_validate_json(resp.text)
                    self.cache.put(
                        sha256=sha256,
                        task="scene",
                        data=analysis.model_dump(),
                        model=self.model,
                        prompt_version=PROMPT_VERSION,
                    )
                    return SceneRead(analysis=analysis, source="ai_live", model=self.model)
                except Exception as e:
                    if attempt == 0:
                        await asyncio.sleep(1.0)
                        continue

            # Fallback model without thinking config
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
                    timeout=20,
                )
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

        # Final fallback to OpenCV heuristic
        analysis = await asyncio.to_thread(analyze_scene_heuristic, path)
        return SceneRead(analysis=analysis, source="heuristic", model=None)

    async def read_slip(self, evidence: Evidence, path: Path) -> SlipRead:
        """Extract weighbridge slip values: check sidecar, then cache, then Gemini, then info."""
        # 1. Check sidecar JSON beside image (demo data)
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

        # 2. Cache lookup
        cached_data, cached_model = self.cache.get(
            sha256=sha256,
            task="slip",
            prompt_version=PROMPT_VERSION,
            model=self.model,
        )
        if cached_data is not None:
            fields = SlipFields.model_validate(cached_data)
            return SlipRead(fields=fields, source="ai_cached", model=cached_model)

        # 3. If offline or no key, return illegible slip
        if self.offline_mode or not self.api_key:
            return SlipRead(
                fields=SlipFields(legible=False, confidence=0.0),
                source="sidecar" if sidecar_path.exists() else "ai_cached",
                model=None,
            )

        # 4. Live Gemini call
        client = self._get_client()
        if client is None:
            return SlipRead(fields=SlipFields(legible=False, confidence=0.0), source="ai_cached", model=None)

        jpeg_bytes = await asyncio.to_thread(preprocess_image_bytes, path)
        from google.genai import types

        async with self.semaphore:
            for attempt in range(2):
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
                        timeout=20,
                    )
                    fields = SlipFields.model_validate_json(resp.text)
                    self.cache.put(
                        sha256=sha256,
                        task="slip",
                        data=fields.model_dump(),
                        model=self.model,
                        prompt_version=PROMPT_VERSION,
                    )
                    return SlipRead(fields=fields, source="ai_live", model=self.model)
                except Exception:
                    if attempt == 0:
                        await asyncio.sleep(1.0)
                        continue

            # Fallback model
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
                    timeout=20,
                )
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

        return SlipRead(fields=SlipFields(legible=False, confidence=0.0), source="ai_cached", model=None)
