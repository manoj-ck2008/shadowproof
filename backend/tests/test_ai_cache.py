"""Unit tests for AI response cache with config drift protection."""

from pathlib import Path
import tempfile
import pytest

from app.ai.cache import DiskAICache
from app.ai.prompts import PROMPT_VERSION


def test_cache_exact_and_drift_lookup():
    with tempfile.TemporaryDirectory() as tmpdir:
        cache = DiskAICache(cache_dir=Path(tmpdir))

        sha256 = "1234567890abcdef"
        data = {"time_of_day": "daylight", "confidence": 0.95}
        model_a = "gemini-3.8-flash"

        # 1. Put entry with model A
        cache.put(sha256=sha256, task="scene", data=data, model=model_a, prompt_version=PROMPT_VERSION)

        # 2. Exact lookup with model A succeeds
        res_data, res_model = cache.get(sha256=sha256, task="scene", prompt_version=PROMPT_VERSION, model=model_a)
        assert res_data == data
        assert res_model == model_a

        # 3. Lookup with different model B succeeds via drift protection!
        model_b = "gemini-3.5-flash-lite"
        res_data_b, res_model_b = cache.get(sha256=sha256, task="scene", prompt_version=PROMPT_VERSION, model=model_b)
        assert res_data_b == data
        assert res_model_b == model_a  # Preserves model that produced the reading

        # 4. Lookup with different prompt version fails (invalidated)
        res_diff_v, _ = cache.get(sha256=sha256, task="scene", prompt_version="v99", model=model_a)
        assert res_diff_v is None

        # 5. Lookup with non-existent sha256 fails
        res_missing, _ = cache.get(sha256="nonexistent", task="scene", prompt_version=PROMPT_VERSION)
        assert res_missing is None
