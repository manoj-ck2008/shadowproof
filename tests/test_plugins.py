"""Tests for composable YAML domain profiles and runtime check plugin registry."""

import asyncio

from shadowproof.checks.common import step_input, step_result
from shadowproof.core.models import CheckResult
from shadowproof.core.pipeline import analyze_case, build_default_registry
from shadowproof.core.profiles import list_profiles, load_profile
from shadowproof.core.registry import FunctionCheckPlugin
from shadowproof.core.store import CaseStore
from shadowproof.observers.gemini import GeminiObserver


def test_load_all_five_domain_profiles():
    profiles = list_profiles()
    ids = {p.profile_id for p in profiles}
    assert {
        "ewaste_cpcb_in",
        "plastic_epr_in",
        "battery_epr",
        "carbon_mrv",
        "generic_field_audit",
    }.issubset(ids)

    carbon = load_profile("carbon_mrv")
    assert carbon.weather_enabled is True
    assert carbon.default_timezone == "UTC"


def test_custom_plugin_streams_and_updates_band(tmp_path):
    store = CaseStore(data_dir=tmp_path)
    case_id = store.create_case_from_demo("caseB")
    observer = GeminiObserver(offline_mode=True)

    reg = build_default_registry()

    def custom_check(ctx):
        return [
            CheckResult(
                id="custom_audit_rule",
                question="numbers",
                scope="case",
                evidence_ids=[],
                status="fail",
                title="Custom plugin detected discrepancy",
                summary="Synthetic custom rule identified an operational discrepancy.",
                derivation=[
                    step_input("Custom plugin inspected claim metadata."),
                    step_result("Custom screening threshold exceeded."),
                ],
                source="deterministic",
            )
        ]

    reg.register(FunctionCheckPlugin("custom_audit_rule", "numbers", "case", custom_check))

    emitted_events = []

    async def _emit(ev, data):
        emitted_events.append((ev, data))

    report = asyncio.run(analyze_case(case_id, store, observer, emit=_emit, registry=reg))
    assert any(r.id == "custom_audit_rule" for r in report.results)
    assert report.material_inconsistencies == 1
    assert report.band == "REVIEW"
    assert any(ev == "check" and data.get("id") == "custom_audit_rule" for ev, data in emitted_events)
