"""Configuration loader and typed models for thresholds and weights."""

import os
from pathlib import Path
from typing import Any
from pydantic import BaseModel
import yaml

ROOT_DIR = Path(__file__).resolve().parent.parent.parent.parent


class SunThresholds(BaseModel):
    day_min_elev_deg: float = -0.833
    twilight_min_elev_deg: float = -6.0
    ai_min_confidence: float = 0.7


class GeoThresholds(BaseModel):
    plant_pass_m: float = 150.0
    plant_warn_m: float = 500.0
    speed_warn_kmh: float = 80.0
    speed_fail_kmh: float = 120.0
    min_leg_seconds: int = 60


class DuplicateThresholds(BaseModel):
    same_max_bits: int = 6
    near_max_bits: int = 12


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
    path = config_path or (ROOT_DIR / "config" / "thresholds.yaml")
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            raw = yaml.safe_load(f) or {}
            return AppThresholds.model_validate(raw)
    return AppThresholds()


def load_weights(weights_path: Path | None = None) -> dict[str, Any]:
    path = weights_path or (ROOT_DIR / "config" / "weights.yaml")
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
            "metadata": 5,
            "editing": 5,
        },
    }
