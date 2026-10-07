"""Integration tests executing the full pipeline against Case A and Case B demo fixtures."""

import asyncio
from app.core.store import CaseStore
from app.core.pipeline import analyze_case
from app.ai.client import GeminiObserver


def test_pipeline_case_a_four_contradictions():
    """Case A must yield exactly 4 material contradictions with band HIGH."""
    async def _run():
        store = CaseStore()
        case_id = store.create_case_from_demo("caseA")
        observer = GeminiObserver(offline_mode=True)

        events = []

        async def emit_collector(event_type: str, data: dict):
            events.append((event_type, data))

        report = await analyze_case(case_id, store, observer, emit=emit_collector)

        # 1. Headline band and material count
        assert report.material_inconsistencies == 4
        assert set(report.material_checks) == {"sun_scene", "duplicate", "slip_math", "geo"}
        assert report.band == "HIGH"
        assert report.band_label == "Priority review"

        # 2. Individual check validations
        sun_res = next(r for r in report.results if r.id == "sun_scene")
        assert sun_res.status == "fail"
        mandatory_phrase = "This does not prove manipulation. It shows that the supplied timestamp and the observed lighting cannot both be right."
        assert mandatory_phrase in sun_res.summary

        dup_res = next(r for r in report.results if r.id == "duplicate")
        assert dup_res.status == "fail"
        assert "A reused image needs an explanation" in dup_res.summary

        slip_res = next(r for r in report.results if r.id == "slip_math" and "S2" in r.evidence_ids)
        assert slip_res.status == "fail"
        assert slip_res.data["difference_kg"] == 880.0

        geo_res = next(r for r in report.results if r.id == "geo" and r.scope == "case")
        assert geo_res.status == "fail"

        tonnage_res = next(r for r in report.results if r.id == "tonnage_match")
        assert tonnage_res.status == "pass"

        capacity_res = next(r for r in report.results if r.id == "capacity")
        assert capacity_res.status == "info"

        # 3. Verify event stream emitted all stages
        event_names = [e[0] for e in events]
        assert "start" in event_names
        assert "check" in event_names
        assert "summary" in event_names
        assert "done" in event_names

    asyncio.run(_run())


def test_pipeline_case_b_clean_claim():
    """Case B must yield 0 material inconsistencies, 0 warnings, band LOW."""
    async def _run():
        store = CaseStore()
        case_id = store.create_case_from_demo("caseB")
        observer = GeminiObserver(offline_mode=True)

        report = await analyze_case(case_id, store, observer)

        assert report.material_inconsistencies == 0
        assert report.warnings == 0
        assert report.band == "LOW"
        assert report.band_label == "No material inconsistency detected"

        for r in report.results:
            assert r.status in ("pass", "info")

    asyncio.run(_run())
