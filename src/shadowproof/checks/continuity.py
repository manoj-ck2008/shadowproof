"""Cross-document continuity check: slip serial dedup, plate normalization, and load reconciliation."""

from datetime import datetime
import re
from typing import Any

from shadowproof.checks.common import step_calc, step_input, step_result, step_rule
from shadowproof.checks.timezone import resolve_local_tz
from shadowproof.core.models import Case, CheckResult, Evidence, Status, Step

_PLATE_RE = re.compile(r"\b([A-Z]{2})[\s-]?([0-9OI]{1,2})[\s-]?([A-Z01]{0,3})[\s-]?([0-9OI]{4})\b")
_BH_PLATE_RE = re.compile(r"\b([0-9]{2})[\s-]?(BH)[\s-]?([0-9]{4})[\s-]?([A-HJ-NP-Z]{1,2})\b")


def _fix_digits(s: str) -> str:
    return s.replace("O", "0").replace("I", "1")


def _fix_letters(s: str) -> str:
    return s.replace("0", "O").replace("1", "I")


def normalize_indian_plate(raw: str | None) -> str | None:
    """Normalize Indian RTO & BH-series vehicle plates (e.g. 'KA 01 EA 4912' -> 'KA01EA4912')."""
    if not raw:
        return None
    cleaned = re.sub(r"\s+", " ", raw.strip().upper())
    bh = _BH_PLATE_RE.search(cleaned)
    if bh:
        yy, bh_tag, num, series = bh.groups()
        return f"{yy}{bh_tag}{num}{series}"
    m = _PLATE_RE.search(cleaned)
    if not m:
        return None
    state, rto_num, series, tail = m.groups()
    return f"{_fix_letters(state)}{_fix_digits(rto_num).zfill(2)}{_fix_letters(series)}{_fix_digits(tail)}"


def normalize_slip_no(raw: str | None) -> str | None:
    """Normalize weighbridge slip serial number for exact deduplication."""
    if not raw:
        return None
    norm = re.sub(r"[^A-Z0-9]", "", raw.strip().upper())
    return norm or None


def _parse_slip_dt(date_str: str | None, time_str: str | None) -> datetime | None:
    if not date_str:
        return None
    hhmm = time_str if time_str and re.match(r"^\d{2}:\d{2}", time_str) else "00:00"
    try:
        return datetime.strptime(f"{date_str} {hhmm[:5]}", "%Y-%m-%d %H:%M")
    except ValueError:
        return None


def check_continuity(
    case: Case,
    evidence_list: list[Evidence],
    scene_reads: dict[str, Any] | None = None,
    store: Any | None = None,
    screening_note: str | None = None,
) -> list[CheckResult]:
    """Cross-check slip serial uniqueness, vehicle plates, and truck load-state continuity."""
    slips = [e for e in evidence_list if e.kind == "slip" and e.slip and e.slip.legible]
    photos = [e for e in evidence_list if e.kind == "photo"]
    reads = scene_reads or {}

    if not slips:
        return [
            CheckResult(
                id="continuity",
                question="numbers",
                scope="case",
                evidence_ids=[],
                status="info",
                title="Cross-document continuity not assessed",
                summary="No legible weighbridge slips available for serial or vehicle continuity checks.",
                derivation=[
                    step_input("Zero legible slips present in claim bundle."),
                    step_result("Continuity verification skipped."),
                ],
                data={},
                source="deterministic",
                threshold_note=screening_note,
            )
        ]

    derivation: list[Step] = []
    evidence_ids: list[str] = [s.id for s in slips]
    fail_reasons: list[str] = []
    warn_reasons: list[str] = []

    # 1. Intra-case & cross-case slip serial deduplication
    seen_serials: dict[str, str] = {}
    slip_plates: set[str] = set()

    for s in slips:
        if s.slip is None:
            continue
        s_norm = normalize_slip_no(s.slip.slip_no)
        v_norm = normalize_indian_plate(s.slip.vehicle_no)
        if v_norm:
            slip_plates.add(v_norm)

        if s_norm:
            if s_norm in seen_serials:
                other_id = seen_serials[s_norm]
                fail_reasons.append(
                    f"Weighbridge slip serial {s.slip.slip_no} appears on both {other_id} and {s.id} within this claim."
                )
            else:
                seen_serials[s_norm] = s.id

            if store is not None and case.origin != "demo" and hasattr(store, "find_slip_conflicts"):
                conflicts = store.find_slip_conflicts(s_norm, exclude_case_id=case.id)
                if conflicts:
                    other_case = conflicts[0]["case_id"]
                    fail_reasons.append(
                        f"Weighbridge slip serial {s.slip.slip_no} also appears in earlier claim {other_case}."
                    )

    # 2. Extract plates and truck load states from photos
    photo_plates: list[tuple[str, str]] = []
    empty_truck_conflicts: list[str] = []

    for p in photos:
        sr = reads.get(p.id)
        analysis = getattr(sr, "analysis", None) if sr is not None else None
        if analysis is None:
            continue

        for txt in getattr(analysis, "visible_text", []) or []:
            pl = normalize_indian_plate(txt)
            if pl:
                photo_plates.append((p.id, pl))
                if p.id not in evidence_ids:
                    evidence_ids.append(p.id)

        if (
            p.role == "truck_in"
            and getattr(analysis, "truck_state", "unclear") == "empty"
            and getattr(analysis, "confidence", 0.0) >= 0.8
            and p.exif
            and p.exif.taken_local
        ):
            plant_tz, _, _ = resolve_local_tz(
                case.plant_lat, case.plant_lon, fallback_tz=case.timezone_iana or "Asia/Kolkata"
            )
            p_dt = p.exif.taken_local
            if p_dt.tzinfo and not (p.exif.tz_assumed and p.exif.tz_iana is None):
                p_local = p_dt.astimezone(plant_tz).replace(tzinfo=None)
            else:
                p_local = p_dt.replace(tzinfo=None)
            for s in slips:
                if s.slip is None:
                    continue
                if (s.slip.net_kg or 0.0) > 1000.0:
                    s_dt = _parse_slip_dt(s.slip.date, s.slip.time)
                    if s_dt is not None and abs((s_dt - p_local).total_seconds()) <= 900:
                        empty_truck_conflicts.append(
                            f"Photo {p.id} (truck_in) appears empty within 15 min of slip {s.id} claiming {s.slip.net_kg:,.0f} kg."
                        )
                        if p.id not in evidence_ids:
                            evidence_ids.append(p.id)

    warn_reasons.extend(empty_truck_conflicts)

    plate_matched = False
    if photo_plates and slip_plates:
        matched = [pid for pid, pl in photo_plates if pl in slip_plates]
        unmatched = [(pid, pl) for pid, pl in photo_plates if pl not in slip_plates]
        if matched:
            plate_matched = True
            derivation.append(
                step_calc(f"Photo registration plate(s) matched slip vehicle records ({', '.join(sorted(slip_plates))}).")
            )
        if unmatched and not matched:
            if len(slip_plates) == 1 and len({pl for _, pl in photo_plates}) == 1:
                p_id, p_plate = unmatched[0]
                s_plate = next(iter(slip_plates))
                warn_reasons.append(
                    f"Single-truck bundle plate mismatch: photo {p_id} shows {p_plate}, while slip records {s_plate}."
                )
            else:
                photo_list = ", ".join(sorted({pl for _, pl in unmatched}))
                slip_list = ", ".join(sorted(slip_plates))
                warn_reasons.append(
                    f"No photo registration plates ({photo_list}) matched recorded slip vehicles ({slip_list})."
                )

    derivation.insert(
        0,
        step_input(
            f"Evaluated {len(slips)} legible slip(s) ({len(seen_serials)} serials, {len(slip_plates)} vehicle plates) "
            f"and {len(photo_plates)} photo plate reading(s)."
        ),
    )
    derivation.append(
        step_rule("Duplicate slip serials across or within claims trigger fail; plate/load mismatches trigger warn.")
    )

    status: Status
    if fail_reasons:
        status = "fail"
        title = "Duplicate weighbridge slip serial detected"
        summary = " ".join(fail_reasons)
        derivation.append(step_result(summary))
    elif warn_reasons:
        status = "warn"
        title = "Cross-document vehicle or load continuity warning"
        summary = " ".join(warn_reasons)
        derivation.append(step_result(summary))
    elif seen_serials or plate_matched:
        status = "pass"
        title = "Cross-document slip and vehicle continuity consistent"
        summary = "Weighbridge slip serial numbers are unique and available vehicle records reconcile."
        derivation.append(step_result("No duplicate serials or conflicting vehicle continuity signals detected."))
    else:
        status = "info"
        title = "Cross-document continuity partially assessed"
        summary = "No slip serial numbers or visible photo registration plates available for continuity matching."
        derivation.append(step_result("Insufficient identifiers for cross-document continuity verification."))

    return [
        CheckResult(
            id="continuity",
            question="numbers",
            scope="case",
            evidence_ids=evidence_ids,
            status=status,
            title=title,
            summary=summary,
            derivation=derivation,
            data={
                "slip_serials": sorted(seen_serials.keys()),
                "slip_plates": sorted(slip_plates),
                "photo_plates": [{"evidence_id": pid, "plate": pl} for pid, pl in photo_plates],
            },
            source="deterministic",
            threshold_note=screening_note,
        )
    ]
