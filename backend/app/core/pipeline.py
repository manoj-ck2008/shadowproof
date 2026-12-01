"""Forensic analysis execution pipeline with concurrent check dispatch and SSE streaming."""

import asyncio
from datetime import datetime, timezone
from pathlib import Path
import time
from typing import Any, Awaitable, Callable

from app.core.models import (
    CANON_ORDER,
    Case,
    CaseReport,
    CheckId,
    CheckResult,
    Evidence,
    Step,
)
from app.core.config import AppThresholds, load_thresholds
from app.core.bands import compute_bands
from app.core.store import CaseStore
from app.ai.client import Observer
from app.checks.metadata import check_metadata
from app.checks.editing import check_editing
from app.checks.sun_scene import check_sun_scene
from app.checks.duplicate import check_duplicates
from app.checks.geo import check_geo
from app.checks.slips import check_slip_math
from app.checks.tonnage_match import check_tonnage_match
from app.checks.capacity import check_capacity
from app.report.verify import compute_report_hash


async def run_safe_check(check_id: CheckId, coro_or_func: Any) -> list[CheckResult]:
    """Execute check with error boundary catching exceptions into an info result."""
    try:
        if asyncio.iscoroutine(coro_or_func):
            return await coro_or_func
        else:
            return await asyncio.to_thread(coro_or_func)
    except Exception as e:
        return [
            CheckResult(
                id=check_id,
                question="light" if check_id in ("metadata", "editing", "sun_scene") else (
                    "images" if check_id == "duplicate" else (
                        "places_times" if check_id == "geo" else "numbers"
                    )
                ),
                scope="case",
                evidence_ids=[],
                status="info",
                title=f"{check_id} check encountered an unexpected error",
                summary=f"could not run: {e}",
                derivation=[
                    Step(text=f"Execution error encountered: {e}", kind="calc", tag="[Computed]"),
                    Step(text="Check execution skipped due to internal error.", kind="result", tag="[Result]"),
                ],
                data={"error": str(e)},
                source="deterministic",
            )
        ]


async def hydrate_observations(
    case_id: str,
    evidence_list: list[Evidence],
    store: CaseStore,
    observer: Observer,
) -> dict[str, Any]:
    """Stage 1: Single-pass deduplicated observation hydration for photos and slips."""
    scene_reads: dict[str, Any] = {}
    seen_ids: set[str] = set()

    async def _read_photo(ev: Evidence) -> None:
        f_path = store.get_file_path(case_id, ev.id)
        if f_path:
            scene_reads[ev.id] = await observer.read_scene(ev, f_path)

    async def _read_slip(ev: Evidence) -> None:
        if not ev.slip or not ev.slip.legible:
            f_path = store.get_file_path(case_id, ev.id)
            if f_path:
                slip_read = await observer.read_slip(ev, f_path)
                ev.slip = slip_read.fields
                ev.slip_source = slip_read.source

    tasks = []
    for ev in evidence_list:
        if ev.id in seen_ids:
            continue
        seen_ids.add(ev.id)
        if ev.kind == "photo":
            tasks.append(_read_photo(ev))
        elif ev.kind == "slip":
            tasks.append(_read_slip(ev))

    if tasks:
        await asyncio.gather(*tasks)
    return scene_reads


async def analyze_case(
    case_id: str,
    store: CaseStore,
    observer: Observer,
    emit: Callable[[str, dict[str, Any]], Awaitable[None]] | None = None,
    thresholds: AppThresholds | None = None,
) -> CaseReport:
    """Run full forensic pre-audit pipeline on a claim."""
    start_time = time.perf_counter()
    cfg = thresholds or load_thresholds()

    case = store.get_case(case_id)
    if case is None:
        raise ValueError(f"Case {case_id} not found in store")

    evidence_list = store.get_evidence_list(case_id)
    pool_entries = store.get_pool()

    async def _emit(event: str, data: dict[str, Any]) -> None:
        if emit:
            await emit(event, data)

    await _emit("start", {"case_id": case_id, "total": 8})

    # Stage 1: Single-pass observation hydration (eliminates duplicate LLM/OCR calls & races)
    scene_reads = await hydrate_observations(case_id, evidence_list, store, observer)

    # Sub-routines for individual checks
    async def run_metadata() -> list[CheckResult]:
        res: list[CheckResult] = []
        for ev in evidence_list:
            if ev.kind == "photo":
                res.extend(check_metadata(ev))
        return res

    async def run_editing() -> list[CheckResult]:
        res: list[CheckResult] = []
        for ev in evidence_list:
            if ev.kind == "photo":
                res.extend(check_editing(ev, thresholds=cfg.editing, screening_note=cfg.screening_note))
        return res

    async def run_sun_scene() -> list[CheckResult]:
        res: list[CheckResult] = []
        for ev in evidence_list:
            if ev.kind == "photo":
                scene_read = scene_reads.get(ev.id)
                if not scene_read:
                    continue
                res.extend(
                    check_sun_scene(
                        evidence=ev,
                        scene_obs=scene_read.analysis,
                        scene_source=scene_read.source,
                        plant_lat=case.plant_lat,
                        plant_lon=case.plant_lon,
                        thresholds=cfg.sun,
                        screening_note=cfg.screening_note,
                        model_name=scene_read.model,
                    )
                )
        return res

    async def run_duplicate() -> list[CheckResult]:
        return check_duplicates(
            case_id=case.id,
            evidence_list=evidence_list,
            pool_entries=pool_entries,
            thresholds=cfg.duplicate,
            screening_note=cfg.screening_note,
        )

    async def run_geo() -> list[CheckResult]:
        return check_geo(
            evidence_list=evidence_list,
            plant_lat=case.plant_lat,
            plant_lon=case.plant_lon,
            thresholds=cfg.geo,
            screening_note=cfg.screening_note,
        )

    async def run_slip_math() -> list[CheckResult]:
        res: list[CheckResult] = []
        for ev in evidence_list:
            if ev.kind == "slip":
                res.extend(
                    check_slip_math(
                        evidence=ev,
                        case_period=case.period,
                        thresholds=cfg.slip,
                        screening_note=cfg.screening_note,
                    )
                )
        return res

    async def run_tonnage_match() -> list[CheckResult]:
        return check_tonnage_match(
            evidence_list=evidence_list,
            claimed_bundle_t=case.claimed_bundle_t,
            thresholds=cfg.tonnage,
            screening_note=cfg.screening_note,
        )

    async def run_capacity() -> list[CheckResult]:
        return check_capacity(
            claimed_monthly_t=case.claimed_monthly_t,
            capacity_t_per_month=case.capacity_t_per_month,
            thresholds=cfg.capacity,
            screening_note=cfg.screening_note,
        )

    # Launch all 8 check tasks concurrently
    task_map = {
        "metadata": asyncio.create_task(run_safe_check("metadata", run_metadata())),
        "editing": asyncio.create_task(run_safe_check("editing", run_editing())),
        "sun_scene": asyncio.create_task(run_safe_check("sun_scene", run_sun_scene())),
        "duplicate": asyncio.create_task(run_safe_check("duplicate", run_duplicate())),
        "geo": asyncio.create_task(run_safe_check("geo", run_geo())),
        "slip_math": asyncio.create_task(run_safe_check("slip_math", run_slip_math())),
        "tonnage_match": asyncio.create_task(run_safe_check("tonnage_match", run_tonnage_match())),
        "capacity": asyncio.create_task(run_safe_check("capacity", run_capacity())),
    }

    # Collect and emit in CANON_ORDER for deterministic UI stability
    all_results: list[CheckResult] = []
    for check_id in CANON_ORDER:
        check_res_list = await task_map[check_id]
        all_results.extend(check_res_list)
        await _emit(
            "check",
            {
                "id": check_id,
                "results": [r.model_dump(mode="json") for r in check_res_list],
            },
        )

    # Compute bands
    mat_count, mat_checks, warn_count, band, band_label = compute_bands(
        all_results, cfg.band, cfg.labels
    )
    await _emit(
        "summary",
        {
            "material_inconsistencies": mat_count,
            "material_checks": mat_checks,
            "warnings": warn_count,
            "band": band,
            "band_label": band_label,
        },
    )

    # Determine ai_status
    sources = [r.source for r in all_results]
    if "heuristic" in sources:
        ai_status = "heuristic"
    elif "ai_live" in sources:
        ai_status = "live"
    elif "ai_cached" in sources or "sidecar" in sources:
        ai_status = "cached"
    else:
        ai_status = "off"

    elapsed_ms = int((time.perf_counter() - start_time) * 1000)
    now_dt = datetime.now(timezone.utc)

    # Build report and calculate canonical hash
    draft_report = CaseReport(
        case=case,
        evidence=evidence_list,
        results=all_results,
        material_inconsistencies=mat_count,
        material_checks=mat_checks,
        warnings=warn_count,
        band=band,
        band_label=band_label,
        ai_status=ai_status,
        thresholds=cfg.model_dump(mode="json"),
        generated_at=now_dt,
        elapsed_ms=elapsed_ms,
        report_hash="",
    )

    report_dict = draft_report.model_dump(mode="json")
    rep_hash = compute_report_hash(report_dict)
    draft_report.report_hash = rep_hash
    report_dict["report_hash"] = rep_hash

    # Save report
    store.save_report(case_id, report_dict, rep_hash)

    # User cases append hashes to pool
    if case.origin == "user":
        new_pool_entries = []
        for ev in evidence_list:
            if ev.kind == "photo" and ev.phash:
                new_pool_entries.append(
                    {
                        "case_id": case.id,
                        "evidence_id": ev.id,
                        "phash": ev.phash,
                        "phash_mirror": ev.phash_mirror,
                        "origin": "user",
                        "taken_local": ev.exif.taken_local.isoformat() if ev.exif and ev.exif.taken_local else None,
                    }
                )
        if new_pool_entries:
            await store.append_to_pool(new_pool_entries)

    await _emit("done", report_dict)
    return draft_report
