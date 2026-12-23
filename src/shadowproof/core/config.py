"""Configuration loader and typed models for thresholds and weights."""

from pathlib import Path
from typing import Any
from pydantic import BaseModel
import yaml

from shadowproof.core.paths import get_package_dir, get_root_dir


class SunThresholds(BaseModel):
    day_min_elev_deg: float = -0.833
    twilight_min_elev_deg: float = -6.0
    ai_min_confidence: float = 0.7
    caliper_uncertainty_deg: float = 10.0


class GeoThresholds(BaseModel):
    plant_pass_m: float = 150.0
    plant_warn_m: float = 500.0
    speed_warn_kmh: float = 80.0
    speed_fail_kmh: float = 120.0
    min_leg_seconds: int = 60
    road_tortuosity_factor: float = 1.25


class DuplicateThresholds(BaseModel):
    same_max_bits: int = 6
    near_max_bits: int = 12
    gray_zone_max_bits: int = 14
    orb_min_inliers: int = 18
    orb_min_inlier_ratio: float = 0.25


class SlipThresholds(BaseModel):
    tolerance_kg: float = 20.0


class TonnageThresholds(BaseModel):
    pass_rel: float = 0.05
    warn_rel: float = 0.15


class CapacityThresholds(BaseModel):
    pass_below: float = 0.85
    fail_above: float = 1.0


class EditingThresholds(BaseModel):
    modified_gap_seconds: int = 60
    editor_keywords: list[str] = [
        "photoshop",
        "lightroom",
        "gimp",
        "snapseed",
        "canva",
        "picsart",
        "pixlr",
        "affinity",
        "paint.net",
    ]


class EnergyBounds(BaseModel):
    fail_below_kwh_per_t: float
    warn_below_kwh_per_t: float
    warn_above_kwh_per_t: float


def default_energy_bounds() -> dict[str, EnergyBounds]:
    """Single source of truth for default process-class electricity bounds (kWh/t)."""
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


def load_dotenv_safe(env_path: Path | None = None) -> bool:
    """Load .env variables once if python-dotenv is installed; never raises."""
    try:
        from dotenv import load_dotenv
    except ImportError:
        return False
    target = env_path or (get_root_dir() / ".env")
    if not target.exists():
        return False
    return bool(load_dotenv(target, override=False))


class BandThresholds(BaseModel):
    high_min_inconsistencies: int = 2
    review_min_warnings: int = 2


class AppThresholds(BaseModel):
    screening_note: str = "Screening threshold, not a legal or forensic standard."
    sun: SunThresholds = SunThresholds()
    geo: GeoThresholds = GeoThresholds()
    duplicate: DuplicateThresholds = DuplicateThresholds()
    slip: SlipThresholds = SlipThresholds()
    tonnage: TonnageThresholds = TonnageThresholds()
    capacity: CapacityThresholds = CapacityThresholds()
    editing: EditingThresholds = EditingThresholds()
    band: BandThresholds = BandThresholds()
    labels: dict[str, str] = {
        "LOW": "No material inconsistency detected",
        "REVIEW": "Review recommended",
        "HIGH": "Priority review",
    }


def load_thresholds(config_path: Path | None = None) -> AppThresholds:
    path = config_path or (get_package_dir() / "config" / "thresholds.yaml")
    if not path.exists():
        path = get_root_dir() / "config" / "thresholds.yaml"
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            raw = yaml.safe_load(f) or {}
            return AppThresholds.model_validate(raw)
    return AppThresholds()


def load_weights(weights_path: Path | None = None) -> dict[str, Any]:
    path = weights_path or (get_package_dir() / "config" / "weights.yaml")
    if not path.exists():
        path = get_root_dir() / "config" / "weights.yaml"
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            raw = yaml.safe_load(f) or {}
            return raw
    return {
        "note": "Review priority score. A triage ordering aid, not a probability.",
        "weights": {
            "sun_scene": 30,
            "duplicate": 25,
            "slip_math": 25,
            "geo": 20,
            "tonnage_match": 15,
            "capacity": 10,
            "energy_balance": 20,
            "continuity": 20,
            "provenance": 20,
            "metadata": 5,
            "editing": 5,
            "weather_scene": 10,
        },
    }
