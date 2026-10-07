"""Band calculation logic."""

from typing import Literal
from app.core.models import CheckId, CheckResult
from app.core.config import BandThresholds


def compute_bands(
    results: list[CheckResult],
    thresholds: BandThresholds,
    labels: dict[str, str] | None = None,
) -> tuple[int, list[CheckId], int, Literal["LOW", "REVIEW", "HIGH"], str]:
    """Compute material inconsistencies, warnings, and band label as a pure function."""
    failing: set[CheckId] = {r.id for r in results if r.status == "fail"}
    warning: set[CheckId] = {r.id for r in results if r.status == "warn"} - failing

    material_checks = sorted(list(failing))
    material = len(material_checks)
    warnings = len(warning)

    if material >= thresholds.high_min_inconsistencies:
        band: Literal["LOW", "REVIEW", "HIGH"] = "HIGH"
    elif material == 1 or warnings >= thresholds.review_min_warnings:
        band = "REVIEW"
    else:
        band = "LOW"

    default_labels = {
        "LOW": "No material inconsistency detected",
        "REVIEW": "Review recommended",
        "HIGH": "Priority review",
    }
    resolved_labels = labels or default_labels
    band_label = resolved_labels.get(band, default_labels[band])

    return material, material_checks, warnings, band, band_label
