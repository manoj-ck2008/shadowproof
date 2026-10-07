"""Resilient AI response disk caching with dual-lookup and config drift protection."""

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Any

from app.ai.prompts import PROMPT_VERSION

ROOT_DIR = Path(__file__).resolve().parent.parent.parent.parent
DEFAULT_CACHE_DIR = ROOT_DIR / "demo_data" / "cache"


def compute_file_sha256(path: Path) -> str:
    """Compute SHA-256 hash of original file bytes."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


class DiskAICache:
    """Dual-lookup disk cache for Gemini observations."""

    def __init__(self, cache_dir: Path | None = None):
        self.cache_dir = cache_dir or DEFAULT_CACHE_DIR
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _sanitize_model(self, model: str) -> str:
        return model.replace("/", "_").replace(":", "_")

    def get(
        self,
        sha256: str,
        task: str,
        prompt_version: str = PROMPT_VERSION,
        model: str | None = None,
    ) -> tuple[dict[str, Any] | None, str | None]:
        """Lookup cached observation.
        
        Lookup order:
        (a) exact key: sha256 + task + PROMPT_VERSION + model
        (b) any entry matching sha256 + task + PROMPT_VERSION (regardless of model)
        """
        # (a) Exact match
        if model:
            safe_model = self._sanitize_model(model)
            exact_path = self.cache_dir / f"{sha256}.{task}.{prompt_version}.{safe_model}.json"
            if exact_path.exists():
                try:
                    with open(exact_path, "r", encoding="utf-8") as f:
                        entry = json.load(f)
                        return entry.get("data"), entry.get("model", model)
                except Exception:
                    pass

        # (b) Config-drift fallback: any entry with same sha256, task, and prompt_version
        pattern = f"{sha256}.{task}.{prompt_version}.*.json"
        candidates = list(self.cache_dir.glob(pattern))
        if candidates:
            try:
                with open(candidates[0], "r", encoding="utf-8") as f:
                    entry = json.load(f)
                    return entry.get("data"), entry.get("model")
            except Exception:
                pass

        # (c) Backwards compatibility: check {sha256}.{task}.json
        legacy_path = self.cache_dir / f"{sha256}.{task}.json"
        if legacy_path.exists():
            try:
                with open(legacy_path, "r", encoding="utf-8") as f:
                    entry = json.load(f)
                    if entry.get("prompt_version") == prompt_version:
                        return entry.get("data"), entry.get("model")
            except Exception:
                pass

        return None, None

    def put(
        self,
        sha256: str,
        task: str,
        data: dict[str, Any],
        model: str,
        prompt_version: str = PROMPT_VERSION,
    ) -> Path:
        """Write observation to disk cache."""
        safe_model = self._sanitize_model(model)
        filename = f"{sha256}.{task}.{prompt_version}.{safe_model}.json"
        target_path = self.cache_dir / filename
        entry = {
            "sha256": sha256,
            "task": task,
            "prompt_version": prompt_version,
            "model": model,
            "data": data,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        with open(target_path, "w", encoding="utf-8") as f:
            json.dump(entry, f, indent=2)
        return target_path

    def count_entries(self) -> int:
        """Return total number of cached entries on disk."""
        return len(list(self.cache_dir.glob("*.json")))

    def verify_demo_completeness(
        self,
        demo_dirs: list[Path],
        prompt_version: str = PROMPT_VERSION,
    ) -> tuple[bool, list[str]]:
        """Verify that every photo file in demo cases has a valid cache entry."""
        missing: list[str] = []
        for d in demo_dirs:
            if not d.exists():
                continue
            for img_path in list(d.glob("*.jpg")) + list(d.glob("*.jpeg")) + list(d.glob("*.png")):
                # Determine task: photos require 'scene'
                if img_path.name.startswith("P") or img_path.name.startswith("A") or img_path.name.startswith("B"):
                    sha256 = compute_file_sha256(img_path)
                    data, _ = self.get(sha256, task="scene", prompt_version=prompt_version)
                    if data is None:
                        missing.append(f"{img_path.name} (sha: {sha256[:8]})")
        return len(missing) == 0, missing
