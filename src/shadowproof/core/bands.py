"""Band calculation logic."""

from typing import Literal
from shadowproof.core.models import CheckResult
from shadowproof.core.config import BandThresholds


def compute_bands(
    results: list[CheckResult],
    thresholds: BandThresholds,
    labels: dict[str, str] | None = None,
) -> tuple[int, list[str], int, Literal["LOW", "REVIEW", "HIGH"], str]:
    """Compute material inconsistencies, warnings, and band label as a pure function."""
    failing: set[str] = {r.id for r in results if r.status == "fail"}
    warning: set[str] = {r.id for r in results if r.status == "warn"} - failing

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


def compute_triage_score(
    results: list[CheckResult],
    weights: dict[str, int] | None = None,
) -> int:
    """Compute a deterministic review priority score (triage ordering aid, not a probability).

    Each failing check contributes full weight once; each warning-only check contributes half weight once.
    """
    w = weights or {}
    failing = {r.id for r in results if r.status == "fail"}
    warning = {r.id for r in results if r.status == "warn"} - failing
    score = 0
    for cid in failing:
        score += int(w.get(cid, 10))
    for cid in warning:
        score += max(1, int(round(w.get(cid, 10) * 0.5)))
    return score
