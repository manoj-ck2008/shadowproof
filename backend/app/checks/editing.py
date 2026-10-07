"""Editing check: inspection of software tags and modification timestamps."""

from app.core.models import CheckResult, Evidence, ExifInfo, Step
from app.core.config import EditingThresholds
from app.checks.common import step_input, step_calc, step_rule, step_result


def check_editing(
    evidence: Evidence,
    thresholds: EditingThresholds | None = None,
    screening_note: str | None = None,
) -> list[CheckResult]:
    """Check for editing software metadata or modification timestamp discrepancy.
    Never returns fail.
    """
    if evidence.kind != "photo":
        return []

    t = thresholds or EditingThresholds()
    exif = evidence.exif or ExifInfo()

    derivation: list[Step] = []
    derivation.append(step_input(f"Inspecting metadata headers for {evidence.id}."))

    software_str = (exif.software or "").lower()
    matched_keyword = None
    for kw in t.editor_keywords:
        if kw.lower() in software_str:
            matched_keyword = kw
            break

    time_gap_seconds = None
    if exif.taken_local and exif.modified:
        time_gap_seconds = abs((exif.modified - exif.taken_local).total_seconds())

    if matched_keyword:
        derivation.append(
            step_input(f"Software tag identified: '{exif.software}'.")
        )
        derivation.append(
            step_rule(
                f"Tag matches known editing software keyword '{matched_keyword}'."
            )
        )
        derivation.append(
            step_result(
                "Editing software tag recorded in metadata. Not proof of manipulation; signals image processing."
            )
        )
        return [
            CheckResult(
                id="editing",
                question="light",
                scope="item",
                evidence_ids=[evidence.id],
                status="warn",
                title=f"Metadata signal: editing software detected in {evidence.id}",
                summary=f"Metadata signal: editing software tag '{exif.software}' present.",
                derivation=derivation,
                data={
                    "software": exif.software,
                    "matched_keyword": matched_keyword,
                },
                source="deterministic",
                threshold_note=screening_note,
            )
        ]

    if time_gap_seconds is not None and time_gap_seconds > t.modified_gap_seconds:
        gap_min = round(time_gap_seconds / 60.0, 1)
        derivation.append(
            step_calc(
                f"Capture time: {exif.taken_local.strftime('%H:%M:%S')}; Modification time: {exif.modified.strftime('%H:%M:%S')}."
            )
        )
        derivation.append(
            step_calc(
                f"Timestamp difference is {gap_min} minutes (threshold {t.modified_gap_seconds}s)."
            )
        )
        derivation.append(
            step_result(
                "Image modification timestamp differs from original capture time."
            )
        )
        return [
            CheckResult(
                id="editing",
                question="light",
                scope="item",
                evidence_ids=[evidence.id],
                status="warn",
                title=f"Metadata signal: modification time gap in {evidence.id}",
                summary="Metadata signal: modification time differs from capture time.",
                derivation=derivation,
                data={
                    "gap_seconds": time_gap_seconds,
                    "threshold_seconds": t.modified_gap_seconds,
                },
                source="deterministic",
                threshold_note=screening_note,
            )
        ]

    derivation.append(
        step_calc(
            "No known editing software signatures or timestamp discrepancies identified in headers."
        )
    )
    derivation.append(step_result("Metadata headers show standard capture parameters."))

    return [
        CheckResult(
            id="editing",
            question="light",
            scope="item",
            evidence_ids=[evidence.id],
            status="pass",
            title=f"No editing indicators in {evidence.id}",
            summary=f"Photo {evidence.id} has no editing software tags or modified timestamp gaps.",
            derivation=derivation,
            data={},
            source="deterministic",
            threshold_note=screening_note,
        )
    ]
