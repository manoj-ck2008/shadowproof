"""Composable YAML domain profile loader for SHADOWPROOF."""

import logging
from pathlib import Path
from typing import Any
from pydantic import Field
import yaml

from shadowproof.core.config import AppThresholds, EnergyBounds, default_energy_bounds, load_weights
from shadowproof.core.paths import get_package_dir, get_root_dir

logger = logging.getLogger("shadowproof.profiles")


class ForensicProfile(AppThresholds):
    """Domain-profiled configuration extending AppThresholds."""

    profile_id: str = "ewaste_cpcb_in"
    display_name: str = "India E-Waste EPR (CPCB)"
    jurisdiction: str = "India (E-Waste Management Rules, 2022 / CPCB)"
    default_timezone: str = "Asia/Kolkata"
    enabled_checks: list[str] = Field(
        default_factory=lambda: [
            "metadata",
            "editing",
            "sun_scene",
            "weather_scene",
            "duplicate",
            "geo",
            "slip_math",
            "tonnage_match",
            "capacity",
            "energy_balance",
            "continuity",
            "provenance",
        ]
    )
    weights: dict[str, int] = Field(default_factory=lambda: load_weights().get("weights", {}))
    energy_bounds: dict[str, EnergyBounds] = Field(default_factory=default_energy_bounds)
    weather_enabled: bool = False
    regulatory_notes: str = ""


def _profiles_dir(profiles_dir: Path | None = None) -> Path:
    if profiles_dir is not None:
        return profiles_dir
    pkg_profiles = get_package_dir() / "profiles"
    if pkg_profiles.exists():
        return pkg_profiles
    return get_root_dir() / "profiles"


def load_profile(
    profile_id: str = "ewaste_cpcb_in",
    profiles_dir: Path | None = None,
    strict: bool = False,
) -> ForensicProfile:
    """Load a YAML forensic profile by ID.

    When strict=True, raises ValueError for unknown profile IDs.
    Otherwise logs a warning and returns default ForensicProfile.
    """
    p_dir = _profiles_dir(profiles_dir)
    if not profile_id or any(sep in profile_id for sep in ("/", "\\", "..")):
        raise ValueError(f"Invalid profile_id: {profile_id!r}")
    target = p_dir / f"{profile_id}.yaml"
    if not target.exists():
        if strict:
            available = sorted(p.stem for p in p_dir.glob("*.yaml")) if p_dir.exists() else []
            raise ValueError(f"Unknown profile '{profile_id}'. Available: {', '.join(available)}")
        logger.warning("Profile '%s' not found in %s; falling back to default profile", profile_id, p_dir)
        return ForensicProfile(profile_id=profile_id)
    with open(target, "r", encoding="utf-8") as f:
        raw: dict[str, Any] = yaml.safe_load(f) or {}
    return ForensicProfile.model_validate(raw)


def list_profiles(profiles_dir: Path | None = None) -> list[ForensicProfile]:
    """List all available YAML profiles in the profiles directory."""
    p_dir = _profiles_dir(profiles_dir)
    if not p_dir.exists():
        return [ForensicProfile()]
    out: list[ForensicProfile] = []
    for p in sorted(p_dir.glob("*.yaml")):
        try:
            with open(p, "r", encoding="utf-8") as f:
                raw = yaml.safe_load(f) or {}
            out.append(ForensicProfile.model_validate(raw))
        except Exception as exc:
            logger.warning("Failed to load profile %s: %s", p, exc)
    return out or [ForensicProfile()]
