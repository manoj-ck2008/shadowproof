"""Workspace and package data path resolution for SHADOWPROOF."""

import os
from pathlib import Path


def get_root_dir() -> Path:
    """Resolve the SHADOWPROOF workspace root containing demo_data/ and config/."""
    env_root = os.environ.get("SHADOWPROOF_ROOT", "").strip()
    if env_root:
        p = Path(env_root).resolve()
        if p.exists():
            return p

    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "pyproject.toml").exists() or (parent / "demo_data").exists():
            return parent

    return Path.cwd().resolve()


def get_package_dir() -> Path:
    """Return the installed shadowproof package directory."""
    return Path(__file__).resolve().parent.parent
