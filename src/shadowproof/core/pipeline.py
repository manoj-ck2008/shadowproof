"""Forensic analysis execution pipeline with concurrent check dispatch and SSE streaming."""

import asyncio
from datetime import datetime, timezone
import os
import time
from typing import Any, Awaitable, Callable

from shadowproof.core.models import (
    CANON_ORDER,
    QUESTION_OF,
    Case,
    CaseReport,
    CheckResult,
    Evidence,
    Step,
)
from shadowproof.core.config import AppThresholds
from shadowproof.core.profiles import ForensicProfile, load_profile
from shadowproof.core.registry import CheckContext, FunctionCheckPlugin, PluginRegistry
from shadowproof.core.bands import compute_bands, compute_triage_score
from shadowproof.observers.protocol import Observer
from shadowproof.checks.metadata import check_metadata
from shadowproof.checks.editing import check_editing
from shadowproof.checks.sun_scene import check_sun_scene
from shadowproof.checks.weather_scene import check_weather_scene
from shadowproof.checks.duplicate import check_duplicates
from shadowproof.checks.geo import check_geo
from shadowproof.checks.slips import check_slip_math
from shadowproof.checks.tonnage_match import check_tonnage_match
from shadowproof.checks.capacity import check_capacity
from shadowproof.checks.energy_balance import check_energy_balance
from shadowproof.checks.continuity import check_continuity, normalize_indian_plate, normalize_slip_no
from shadowproof.checks.provenance import check_provenance, extract_c2pa_summary
from shadowproof.crypto.canonical import compute_canonical_hash


def build_default_registry() -> PluginRegistry:
    """Construct registry populated with all 12 built-in checks and discovered entry points."""
    reg = PluginRegistry()

    def _run_metadata(ctx: CheckContext) -> list[CheckResult]:
        res: list[CheckResult] = []
        for ev in ctx.evidence_list:
            if ev.kind == "photo":
                res.extend(check_metadata(ev))
        return res

    def _run_editing(ctx: CheckContext) -> list[CheckResult]:
        res: list[CheckResult] = []
        for ev in ctx.evidence_list:
            if ev.kind == "photo":
                res.extend(
                    check_editing(ev, thresholds=ctx.profile.editing, screening_note=ctx.profile.screening_note)
                )
        return res

    def _run_sun_scene(ctx: CheckContext) -> list[CheckResult]:
        res: list[CheckResult] = []
        for ev in ctx.evidence_list:
            if ev.kind == "photo":
                scene_read = ctx.scene_reads.get(ev.id)
                if not scene_read:
                    continue
                res.extend(
                    check_sun_scene(
                        evidence=ev,
                        scene_obs=scene_read.analysis,
                        scene_source=scene_read.source,
                        plant_lat=ctx.case.plant_lat,
                        plant_lon=ctx.case.plant_lon,
                        thresholds=ctx.profile.sun,
                        screening_note=ctx.profile.screening_note,
                        model_name=scene_read.model,
                        fallback_tz=ctx.case.timezone_iana or ctx.profile.default_timezone,
                    )
                )
        return res

    async def _run_weather_scene(ctx: CheckContext) -> list[CheckResult]:
        res: list[CheckResult] = []
        for ev in ctx.evidence_list:
            if ev.kind == "photo":
                scene_read = ctx.scene_reads.get(ev.id)
                obs = scene_read.analysis if scene_read else None
                res.extend(
                    await check_weather_scene(
                        evidence=ev,
                        scene_obs=obs,
                        plant_lat=ctx.case.plant_lat,
                        plant_lon=ctx.case.plant_lon,
                        offline_mode=ctx.offline_mode,
                        weather_enabled=ctx.profile.weather_enabled,
                        screening_note=ctx.profile.screening_note,
                    )
                )
        return res

    def _run_duplicate(ctx: CheckContext) -> list[CheckResult]:
        path_map = {}
        for ev in ctx.evidence_list:
            if ev.kind == "photo":
                fp = ctx.store.get_file_path(ctx.case.id, ev.id)
                if fp:
                    path_map[ev.id] = fp
        pool_path_map = (
            ctx.store.get_pool_path_map() if hasattr(ctx.store, "get_pool_path_map") else {}
        )
        return check_duplicates(
            case_id=ctx.case.id,
            evidence_list=ctx.evidence_list,
            pool_entries=ctx.pool_entries,
            thresholds=ctx.profile.duplicate,
            screening_note=ctx.profile.screening_note,
            path_map=path_map,
            pool_path_map=pool_path_map,
        )

    def _run_geo(ctx: CheckContext) -> list[CheckResult]:
        return check_geo(
            evidence_list=ctx.evidence_list,
            plant_lat=ctx.case.plant_lat,
            plant_lon=ctx.case.plant_lon,
            thresholds=ctx.profile.geo,
            screening_note=ctx.profile.screening_note,
            plant_polygon_geojson=ctx.case.plant_polygon_geojson,
        )

    def _run_slip_math(ctx: CheckContext) -> list[CheckResult]:
        res: list[CheckResult] = []
        for ev in ctx.evidence_list:
            if ev.kind == "slip":
                res.extend(
                    check_slip_math(
                        evidence=ev,
                        case_period=ctx.case.period,
                        thresholds=ctx.profile.slip,
                        screening_note=ctx.profile.screening_note,
                    )
                )
        return res

    def _run_tonnage_match(ctx: CheckContext) -> list[CheckResult]:
        return check_tonnage_match(
            evidence_list=ctx.evidence_list,
            claimed_bundle_t=ctx.case.claimed_bundle_t,
            thresholds=ctx.profile.tonnage,
            screening_note=ctx.profile.screening_note,
        )

    def _run_capacity(ctx: CheckContext) -> list[CheckResult]:
        return check_capacity(
            claimed_monthly_t=ctx.case.claimed_monthly_t,
            capacity_t_per_month=ctx.case.capacity_t_per_month,
            thresholds=ctx.profile.capacity,
            screening_note=ctx.profile.screening_note,
        )

    def _run_energy_balance(ctx: CheckContext) -> list[CheckResult]:
        return check_energy_balance(
            monthly_electricity_kwh=ctx.case.monthly_electricity_kwh,
            claimed_monthly_t=ctx.case.claimed_monthly_t,
            process_type=ctx.case.process_type,
            energy_bounds=ctx.profile.energy_bounds,
            screening_note=ctx.profile.screening_note,
        )

    def _run_continuity(ctx: CheckContext) -> list[CheckResult]:
        return check_continuity(
            case=ctx.case,
            evidence_list=ctx.evidence_list,
            scene_reads=ctx.scene_reads,
            store=ctx.store,
            screening_note=ctx.profile.screening_note,
        )

    def _run_provenance(ctx: CheckContext) -> list[CheckResult]:
        res: list[CheckResult] = []
        for ev in ctx.evidence_list:
            if ev.kind == "photo":
                fp = ctx.store.get_file_path(ctx.case.id, ev.id)
                res.extend(check_provenance(ev, fp, screening_note=ctx.profile.screening_note))
        return res

    reg.register(FunctionCheckPlugin("metadata", "light", "item", _run_metadata))
    reg.register(FunctionCheckPlugin("editing", "light", "item", _run_editing))
    reg.register(FunctionCheckPlugin("sun_scene", "light", "item", _run_sun_scene))
    reg.register(FunctionCheckPlugin("weather_scene", "light", "item", _run_weather_scene))
    reg.register(FunctionCheckPlugin("duplicate", "images", "case", _run_duplicate))
    reg.register(FunctionCheckPlugin("geo", "places_times", "case", _run_geo))
    reg.register(FunctionCheckPlugin("slip_math", "numbers", "item", _run_slip_math))
    reg.register(FunctionCheckPlugin("tonnage_match", "numbers", "case", _run_tonnage_match))
    reg.register(FunctionCheckPlugin("capacity", "numbers", "case", _run_capacity))
    reg.register(FunctionCheckPlugin("energy_balance", "numbers", "case", _run_energy_balance))
    reg.register(FunctionCheckPlugin("continuity", "numbers", "case", _run_continuity))
    reg.register(FunctionCheckPlugin("provenance", "provenance", "item", _run_provenance))
    reg.discover_entry_points()
    return reg


async def run_safe_check(check_id: str, coro_or_func: Any) -> list[CheckResult]:
    """Execute check with error boundary catching exceptions into an info result."""
    try:
        if asyncio.iscoroutine(coro_or_func):
            res: list[CheckResult] = await coro_or_func
            return res
        res_sync: list[CheckResult] = await asyncio.to_thread(coro_or_func)
        return res_sync
    except Exception as e:
        return [
            CheckResult(
                id=check_id,
                question=QUESTION_OF.get(check_id, "numbers"),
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
    store: Any,
    observer: Observer,
    max_concurrency: int = 4,
) -> dict[str, Any]:
    """Stage 1: Single-pass bounded-concurrency observation hydration for photos and slips."""
    scene_reads: dict[str, Any] = {}
    seen_ids: set[str] = set()
    sem = asyncio.Semaphore(max(1, max_concurrency))

    async def _read_photo(ev: Evidence) -> None:
        async with sem:
            f_path = store.get_file_path(case_id, ev.id)
            if f_path:
                if ev.c2pa is None:
                    ev.c2pa = await asyncio.to_thread(extract_c2pa_summary, f_path)
                scene_reads[ev.id] = await observer.read_scene(ev, f_path)

    async def _read_slip(ev: Evidence) -> None:
        async with sem:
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
    store: Any,
    observer: Observer,
    emit: Callable[[str, dict[str, Any]], Awaitable[None]] | None = None,
    thresholds: AppThresholds | None = None,
    profile: ForensicProfile | None = None,
    registry: PluginRegistry | None = None,
    signer: Any = None,
) -> CaseReport:
    """Run full forensic pre-audit pipeline on a claim."""
    start_time = time.perf_counter()

    case: Case | None = store.get_case(case_id)
    if case is None:
        raise ValueError(f"Case {case_id} not found in store")

    resolved_profile: ForensicProfile
    if profile is not None:
        resolved_profile = profile
    elif isinstance(thresholds, ForensicProfile):
        resolved_profile = thresholds
    else:
        base = load_profile(case.profile_id)
        if thresholds is not None:
            merged = base.model_dump()
            merged.update(thresholds.model_dump())
            resolved_profile = ForensicProfile.model_validate(merged)
        else:
            # Profile YAML values take precedence over legacy thresholds.yaml defaults.
            resolved_profile = base

    reg = registry or build_default_registry()

    # Determine ordered check IDs: CANON_ORDER filtered by enabled + registered, then any custom plugins
    registered_ids = reg.all_ids()
    enabled_set = set(resolved_profile.enabled_checks)
    ordered_ids: list[str] = [cid for cid in CANON_ORDER if cid in enabled_set and cid in registered_ids]
    for cid in registered_ids:
        if cid not in ordered_ids and (cid in enabled_set or registry is not None):
            ordered_ids.append(cid)

    evidence_list: list[Evidence] = store.get_evidence_list(case_id)
    pool_entries = store.get_pool()

    async def _emit(event: str, data: dict[str, Any]) -> None:
        if emit:
            await emit(event, data)

    await _emit(
        "start",
        {"case_id": case_id, "total": len(ordered_ids), "profile": resolved_profile.profile_id},
    )

    scene_reads = await hydrate_observations(case_id, evidence_list, store, observer)
    offline_mode = os.environ.get("OFFLINE_MODE", "false").lower() in ("1", "true", "yes")

    ctx = CheckContext(
        case=case,
        evidence_list=evidence_list,
        profile=resolved_profile,
        store=store,
        scene_reads=scene_reads,
        pool_entries=pool_entries,
        offline_mode=offline_mode,
    )

    task_map = {
        cid: asyncio.create_task(run_safe_check(cid, reg.execute(cid, ctx)))
        for cid in ordered_ids
    }

    all_results: list[CheckResult] = []
    for check_id in ordered_ids:
        check_res_list = await task_map[check_id]
        all_results.extend(check_res_list)
        await _emit(
            "check",
            {
                "id": check_id,
                "results": [r.model_dump(mode="json") for r in check_res_list],
            },
        )

    mat_count, mat_checks, warn_count, band, band_label = compute_bands(
        all_results, resolved_profile.band, resolved_profile.labels
    )
    triage_score = compute_triage_score(all_results, resolved_profile.weights)
    await _emit(
        "summary",
        {
            "material_inconsistencies": mat_count,
            "material_checks": mat_checks,
            "warnings": warn_count,
            "triage_score": triage_score,
            "band": band,
            "band_label": band_label,
        },
    )

    from typing import Literal
    sources = {r.source for r in all_results}
    ai_status: Literal["live", "cached", "heuristic", "off"]
    if "ai_live" in sources:
        ai_status = "live"
    elif "ai_cached" in sources:
        ai_status = "cached"
    elif "heuristic" in sources:
        ai_status = "heuristic"
    elif "human_override" in sources or "ocr_local" in sources:
        ai_status = "cached"
    else:
        ai_status = "off"

    elapsed_ms = int((time.perf_counter() - start_time) * 1000)
    now_dt = datetime.now(timezone.utc)

    draft_report = CaseReport(
        case=case,
        evidence=evidence_list,
        results=all_results,
        material_inconsistencies=mat_count,
        material_checks=mat_checks,
        warnings=warn_count,
        triage_score=triage_score,
        band=band,
        band_label=band_label,
        ai_status=ai_status,
        thresholds=resolved_profile.model_dump(mode="json"),
        generated_at=now_dt,
        elapsed_ms=elapsed_ms,
        report_hash="",
        canon_version="jcs-rfc8785-v1",
    )

    report_dict = draft_report.model_dump(mode="json")
    rep_hash = compute_canonical_hash(report_dict)
    draft_report.report_hash = rep_hash
    report_dict["report_hash"] = rep_hash

    if signer is not None and hasattr(signer, "sign_hash"):
        sig = signer.sign_hash(rep_hash, canon_version=draft_report.canon_version or "jcs-rfc8785-v1")
        draft_report.signature = sig
        report_dict["signature"] = sig.model_dump(mode="json")

    if hasattr(store, "save_evidence_list"):
        store.save_evidence_list(case_id, evidence_list)
    try:
        store.save_report(case_id, report_dict, rep_hash, triage_score=triage_score)
    except TypeError:
        store.save_report(case_id, report_dict, rep_hash)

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
                        "dihedral_hashes": ev.dihedral_hashes,
                        "dhash": ev.dhash,
                        "origin": "user",
                        "taken_local": ev.exif.taken_local.isoformat() if ev.exif and ev.exif.taken_local else None,
                    }
                )
        if new_pool_entries:
            await store.append_to_pool(new_pool_entries)

        if hasattr(store, "register_slips"):
            slip_entries = []
            for ev in evidence_list:
                if ev.kind == "slip" and ev.slip and ev.slip.legible:
                    s_norm = normalize_slip_no(ev.slip.slip_no)
                    if s_norm:
                        slip_entries.append(
                            {
                                "evidence_id": ev.id,
                                "slip_no_norm": s_norm,
                                "vehicle_no_norm": normalize_indian_plate(ev.slip.vehicle_no),
                                "slip_date": ev.slip.date,
                                "gross_kg": ev.slip.gross_kg,
                                "tare_kg": ev.slip.tare_kg,
                                "net_kg": ev.slip.net_kg,
                            }
                        )
            if slip_entries:
                store.register_slips(case.id, case.origin, slip_entries)

    await _emit("done", report_dict)
    return draft_report
