"""Composable YAML domain profile loader for SHADOWPROOF."""

from pathlib import Path
from typing import Any
from pydantic import Field
import yaml

from shadowproof.core.config import AppThresholds, EnergyBounds, load_weights
from shadowproof.core.paths import get_package_dir, get_root_dir


def _default_energy_bounds() -> dict[str, EnergyBounds]:
    return {
        "manual_dismantling": EnergyBounds(
            fail_below_kwh_per_t=2.0, warn_below_kwh_per_t=5.0, warn_above_kwh_per_t=150.0
        ),
        "mechanical_shredding": EnergyBounds(
            fail_below_kwh_per_t=25.0, warn_below_kwh_per_t=55.0, warn_above_kwh_per_t=450.0
        ),
        "pcb_recovery": EnergyBounds(
            fail_below_kwh_per_t=60.0, warn_below_kwh_per_t=120.0, warn_above_kwh_per_t=900.0
        ),
        "plastic_extrusion": EnergyBounds(
            fail_below_kwh_per_t=120.0, warn_below_kwh_per_t=220.0, warn_above_kwh_per_t=1200.0
        ),
    }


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
            "duplicate",
            "geo",
            "slip_math",
            "tonnage_match",
            "capacity",
        ]
    )
    weights: dict[str, int] = Field(default_factory=lambda: load_weights().get("weights", {}))
    energy_bounds: dict[str, EnergyBounds] = Field(default_factory=_default_energy_bounds)
    weather_enabled: bool = False
    regulatory_notes: str = ""


def _profiles_dir(profiles_dir: Path | None = None) -> Path:
    if profiles_dir is not None:
        return profiles_dir
    root_profiles = get_root_dir() / "profiles"
    if root_profiles.exists():
        return root_profiles
    return get_package_dir() / "profiles"


def load_profile(profile_id: str = "ewaste_cpcb_in", profiles_dir: Path | None = None) -> ForensicProfile:
    """Load a YAML forensic profile by ID, falling back cleanly to defaults."""
    p_dir = _profiles_dir(profiles_dir)
    target = p_dir / f"{profile_id}.yaml"
    if not target.exists():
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
        except Exception:
            pass
    return out or [ForensicProfile()]
