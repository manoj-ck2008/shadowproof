"""Shared pytest fixtures for SHADOWPROOF tests."""

from pathlib import Path
import pytest

from app.core.store import CaseStore


@pytest.fixture
def tmp_store(tmp_path: Path) -> CaseStore:
    """Provide an isolated CaseStore backed by a temporary directory."""
    return CaseStore(data_dir=tmp_path)
