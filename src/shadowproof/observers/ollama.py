"""Ollama local VLM observer (air-gapped Qwen2.5-VL / LLaVA)."""

import asyncio
import base64
import os
from pathlib import Path
from urllib.parse import urlparse
import httpx

from shadowproof.core.models import Evidence, SlipFields
from shadowproof.observers.cache import DiskAICache, compute_file_sha256
from shadowproof.observers.fallback import analyze_scene_heuristic
from shadowproof.observers.prompts import PROMPT_VERSION, SCENE_PROMPT, SLIP_PROMPT
from shadowproof.observers.protocol import preprocess_image_bytes
from shadowproof.observers.schemas import SceneAnalysis, SceneRead, SlipRead


def is_allowed_offline_endpoint(base_url: str) -> bool:
    """Allow strict loopback hosts plus explicitly configured air-gapped hosts (e.g. Docker 'ollama')."""
    parsed = urlparse(base_url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return False
    host = parsed.hostname.lower()
    if host in ("127.0.0.1", "localhost", "::1"):
        return True
    raw_allow = os.environ.get("SHADOWPROOF_ALLOWED_AI_HOSTS", "")
    allowed = {h.strip().lower() for h in raw_allow.split(",") if h.strip()}
    return host in allowed


class OllamaObserver:
    """Air-gapped local VLM observer talking to Ollama /api/chat."""

    def __init__(
        self,
        base_url: str | None = None,
        model: str | None = None,
        offline_mode: bool | None = None,
        cache: DiskAICache | None = None,
        timeout_s: float = 45.0,
    ):
        self.base_url = (base_url or os.environ.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434")).rstrip("/")
        self.model = model or os.environ.get("OLLAMA_MODEL", "qwen2.5vl:7b")
        env_off = os.environ.get("OFFLINE_MODE", "false").lower() in ("1", "true", "yes")
        self.offline_mode = offline_mode if offline_mode is not None else env_off
        self.cache = cache or DiskAICache()
        self.timeout_s = timeout_s

    async def read_scene(self, evidence: Evidence, path: Path) -> SceneRead:
        sha256 = evidence.sha256 or compute_file_sha256(path)
        cached_data, cached_model = self.cache.get(sha256=sha256, task="scene", prompt_version=PROMPT_VERSION, model=self.model)
        if cached_data is not None:
            return SceneRead(analysis=SceneAnalysis.model_validate(cached_data), source="ai_cached", model=cached_model)

        if self.offline_mode and not is_allowed_offline_endpoint(self.base_url):
            analysis = await asyncio.to_thread(analyze_scene_heuristic, path)
            return SceneRead(analysis=analysis, source="heuristic", model=None)

        try:
            jpeg_b64 = base64.b64encode(await asyncio.to_thread(preprocess_image_bytes, path)).decode("ascii")
            payload = {
                "model": self.model,
                "stream": False,
                "format": SceneAnalysis.model_json_schema(),
                "messages": [{"role": "user", "content": SCENE_PROMPT, "images": [jpeg_b64]}],
            }
            async with httpx.AsyncClient(timeout=self.timeout_s) as client:
                resp = await client.post(f"{self.base_url}/api/chat", json=payload)
                resp.raise_for_status()
                content = resp.json()["message"]["content"]
            analysis = SceneAnalysis.model_validate_json(content)
            self.cache.put(sha256=sha256, task="scene", data=analysis.model_dump(), model=self.model, prompt_version=PROMPT_VERSION)
            return SceneRead(analysis=analysis, source="ai_live", model=self.model)
        except Exception:
            analysis = await asyncio.to_thread(analyze_scene_heuristic, path)
            return SceneRead(analysis=analysis, source="heuristic", model=None)

    async def read_slip(self, evidence: Evidence, path: Path) -> SlipRead:
        import json

        sidecar_path = path.with_suffix(".json")
        if sidecar_path.exists():
            try:
                return SlipRead(fields=SlipFields.model_validate(json.loads(sidecar_path.read_text("utf-8"))), source="sidecar")
            except Exception:
                pass

        sha256 = evidence.sha256 or compute_file_sha256(path)
        cached_data, cached_model = self.cache.get(sha256=sha256, task="slip", prompt_version=PROMPT_VERSION, model=self.model)
        if cached_data is not None:
            return SlipRead(fields=SlipFields.model_validate(cached_data), source="ai_cached", model=cached_model)

        if self.offline_mode and not is_allowed_offline_endpoint(self.base_url):
            return SlipRead(fields=SlipFields(legible=False, confidence=0.0), source="offline_unavailable")

        try:
            jpeg_b64 = base64.b64encode(await asyncio.to_thread(preprocess_image_bytes, path)).decode("ascii")
            payload = {
                "model": self.model,
                "stream": False,
                "format": SlipFields.model_json_schema(),
                "messages": [{"role": "user", "content": SLIP_PROMPT, "images": [jpeg_b64]}],
            }
            async with httpx.AsyncClient(timeout=self.timeout_s) as client:
                resp = await client.post(f"{self.base_url}/api/chat", json=payload)
                resp.raise_for_status()
                content = resp.json()["message"]["content"]
            fields = SlipFields.model_validate_json(content)
            self.cache.put(sha256=sha256, task="slip", data=fields.model_dump(), model=self.model, prompt_version=PROMPT_VERSION)
            return SlipRead(fields=fields, source="ai_live", model=self.model)
        except Exception:
            return SlipRead(fields=SlipFields(legible=False, confidence=0.0), source="offline_unavailable")
