"""Resilient AI response disk caching with dual-lookup, atomic writes, and demo fallback."""

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
from typing import Any
import uuid

from shadowproof.core.paths import get_root_dir
from shadowproof.observers.prompts import PROMPT_VERSION


def compute_file_sha256(path: Path) -> str:
    """Compute SHA-256 hash of original file bytes."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


class DiskAICache:
    """Dual-lookup disk cache for VLM and OCR observations.

    Writes live entries to data/cache/ (keeping tracked demo_data/cache/ immutable),
    while reading from both cache_dir and demo_data/cache/ for bundled offline fixtures.
    """

    def __init__(self, cache_dir: Path | None = None, readonly_dirs: list[Path] | None = None):
        root = get_root_dir()
        if cache_dir is not None:
            self.cache_dir = cache_dir
            self.readonly_dirs = readonly_dirs if readonly_dirs is not None else []
        else:
            data_dir = Path(os.environ.get("SHADOWPROOF_DATA_DIR") or os.environ.get("DATA_DIR") or (root / "data"))
            self.cache_dir = data_dir / "cache"
            demo_cache = root / "demo_data" / "cache"
            self.readonly_dirs = [demo_cache] if demo_cache.exists() else []
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _sanitize_model(self, model: str) -> str:
        return model.replace("/", "_").replace(":", "_")

    def _search_dirs(self) -> list[Path]:
        dirs = [self.cache_dir]
        for d in self.readonly_dirs:
            if d.exists() and d != self.cache_dir:
                dirs.append(d)
        return dirs

    def get(
        self,
        sha256: str,
        task: str,
        prompt_version: str = PROMPT_VERSION,
        model: str | None = None,
    ) -> tuple[dict[str, Any] | None, str | None]:
        """Lookup cached observation across writable cache and read-only fixture caches."""
        for base in self._search_dirs():
            if model:
                safe_model = self._sanitize_model(model)
                exact_path = base / f"{sha256}.{task}.{prompt_version}.{safe_model}.json"
                if exact_path.exists():
                    try:
                        with open(exact_path, "r", encoding="utf-8") as f:
                            entry = json.load(f)
                            return entry.get("data"), entry.get("model", model)
                    except (OSError, ValueError):
                        pass

            pattern = f"{sha256}.{task}.{prompt_version}.*.json"
            candidates = sorted(base.glob(pattern))
            if candidates:
                try:
                    with open(candidates[0], "r", encoding="utf-8") as f:
                        entry = json.load(f)
                        return entry.get("data"), entry.get("model")
                except (OSError, ValueError):
                    pass

            legacy_path = base / f"{sha256}.{task}.json"
            if legacy_path.exists():
                try:
                    with open(legacy_path, "r", encoding="utf-8") as f:
                        entry = json.load(f)
                        if entry.get("prompt_version") == prompt_version:
                            return entry.get("data"), entry.get("model")
                except (OSError, ValueError):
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
        """Atomically write observation to disk cache."""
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
        tmp_path = target_path.with_name(f"{target_path.name}.{uuid.uuid4().hex}.tmp")
        with open(tmp_path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(entry, f, indent=2)
        tmp_path.replace(target_path)
        return target_path

    def count_entries(self) -> int:
        """Return total number of unique cached entry filenames across search dirs."""
        seen: set[str] = set()
        for base in self._search_dirs():
            for p in base.glob("*.json"):
                seen.add(p.name)
        return len(seen)

    def verify_demo_completeness(
        self,
        demo_dirs: list[Path],
        prompt_version: str = PROMPT_VERSION,
    ) -> tuple[bool, list[str]]:
        """Verify that every demo photo (caseA..caseD) has a valid cache entry."""
        missing: list[str] = []
        for d in demo_dirs:
            if not d.exists():
                continue
            for img_path in sorted(
                list(d.glob("*.jpg")) + list(d.glob("*.jpeg")) + list(d.glob("*.png"))
            ):
                if img_path.stem.upper().startswith(("P", "A", "B", "C", "D")):
                    sha256 = compute_file_sha256(img_path)
                    data, _ = self.get(sha256, task="scene", prompt_version=prompt_version)
                    if data is None:
                        missing.append(f"{d.name}/{img_path.name} (sha: {sha256[:8]})")
        return len(missing) == 0, missing
