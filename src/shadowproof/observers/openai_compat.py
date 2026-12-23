"""OpenAI-compatible VLM observer (vLLM, LM Studio, Together, LocalAI)."""

import asyncio
import base64
import os
from pathlib import Path
import httpx

from shadowproof.core.models import Evidence, SlipFields
from shadowproof.observers.cache import DiskAICache, compute_file_sha256
from shadowproof.observers.fallback import analyze_scene_heuristic
from shadowproof.observers.ollama import is_allowed_offline_endpoint
from shadowproof.observers.prompts import PROMPT_VERSION, SCENE_PROMPT, SLIP_PROMPT
from shadowproof.observers.protocol import preprocess_image_bytes
from shadowproof.observers.schemas import SceneAnalysis, SceneRead, SlipRead


class OpenAICompatObserver:
    """OpenAI-compatible multimodal chat completions observer."""

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        offline_mode: bool | None = None,
        cache: DiskAICache | None = None,
        timeout_s: float = 45.0,
    ):
        self.base_url = (base_url or os.environ.get("OPENAI_BASE_URL", "http://127.0.0.1:8080/v1")).rstrip("/")
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY", "local-key")
        self.model = model or os.environ.get("OPENAI_MODEL", "Qwen/Qwen2.5-VL-7B-Instruct")
        env_off = os.environ.get("OFFLINE_MODE", "false").lower() in ("1", "true", "yes")
        self.offline_mode = offline_mode if offline_mode is not None else env_off
        self.cache = cache or DiskAICache()
        self.timeout_s = timeout_s

    def _is_loopback(self) -> bool:
        return is_allowed_offline_endpoint(self.base_url)

    async def read_scene(self, evidence: Evidence, path: Path) -> SceneRead:
        sha256 = evidence.sha256 or compute_file_sha256(path)
        cached_data, cached_model = self.cache.get(sha256=sha256, task="scene", prompt_version=PROMPT_VERSION, model=self.model)
        if cached_data is not None:
            return SceneRead(analysis=SceneAnalysis.model_validate(cached_data), source="ai_cached", model=cached_model)

        if self.offline_mode and not self._is_loopback():
            return SceneRead(analysis=await asyncio.to_thread(analyze_scene_heuristic, path), source="heuristic")

        try:
            jpeg_b64 = base64.b64encode(await asyncio.to_thread(preprocess_image_bytes, path)).decode("ascii")
            payload = {
                "model": self.model,
                "temperature": 0.0,
                "response_format": {"type": "json_object"},
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": f"{SCENE_PROMPT} Return strict JSON only."},
                            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{jpeg_b64}"}},
                        ],
                    }
                ],
            }
            headers = {"Authorization": f"Bearer {self.api_key}"}
            async with httpx.AsyncClient(timeout=self.timeout_s) as client:
                resp = await client.post(f"{self.base_url}/chat/completions", json=payload, headers=headers)
                resp.raise_for_status()
                content = resp.json()["choices"][0]["message"]["content"]
            analysis = SceneAnalysis.model_validate_json(content)
            self.cache.put(sha256=sha256, task="scene", data=analysis.model_dump(), model=self.model, prompt_version=PROMPT_VERSION)
            return SceneRead(analysis=analysis, source="ai_live", model=self.model)
        except Exception:
            return SceneRead(analysis=await asyncio.to_thread(analyze_scene_heuristic, path), source="heuristic")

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

        if self.offline_mode and not self._is_loopback():
            return SlipRead(fields=SlipFields(legible=False, confidence=0.0), source="offline_unavailable")

        try:
            jpeg_b64 = base64.b64encode(await asyncio.to_thread(preprocess_image_bytes, path)).decode("ascii")
            payload = {
                "model": self.model,
                "temperature": 0.0,
                "response_format": {"type": "json_object"},
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": f"{SLIP_PROMPT} Return strict JSON only."},
                            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{jpeg_b64}"}},
                        ],
                    }
                ],
            }
            headers = {"Authorization": f"Bearer {self.api_key}"}
            async with httpx.AsyncClient(timeout=self.timeout_s) as client:
                resp = await client.post(f"{self.base_url}/chat/completions", json=payload, headers=headers)
                resp.raise_for_status()
                content = resp.json()["choices"][0]["message"]["content"]
            fields = SlipFields.model_validate_json(content)
            self.cache.put(sha256=sha256, task="slip", data=fields.model_dump(), model=self.model, prompt_version=PROMPT_VERSION)
            return SlipRead(fields=fields, source="ai_live", model=self.model)
        except Exception:
            return SlipRead(fields=SlipFields(legible=False, confidence=0.0), source="offline_unavailable")
