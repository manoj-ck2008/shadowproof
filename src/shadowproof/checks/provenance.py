"""Offline C2PA Content Credentials verification check (provenance)."""

import json
from pathlib import Path
from typing import Any

from shadowproof.checks.common import step_calc, step_input, step_result, step_rule
from shadowproof.core.models import CheckResult, Evidence, Step


def _extract_c2pa_info(image_path: Path) -> tuple[bool, dict[str, Any] | None, str | None]:
    """Read embedded C2PA manifest store using c2pa-python.

    Returns (module_available, store_dict_or_none, error_message).
    """
    try:
        import c2pa
    except ImportError:
        return False, None, None

    try:
        with c2pa.Reader(str(image_path)) as reader:
            raw_json = reader.json()
        return True, json.loads(raw_json), None
    except Exception as e:
        msg = str(e)
        if "jumbf not found" in msg.lower() or "no claim" in msg.lower() or "manifestnotfound" in msg.lower():
            return True, None, None
        return True, None, msg


def _has_ai_disclosure(active_manifest: dict[str, Any]) -> bool:
    """Structurally inspect C2PA assertions for generative AI digitalSourceType disclosures."""
    ai_markers = ("trainedalgorithmicmedia", "compositewithtrainedalgorithmicmedia")
    for assertion in active_manifest.get("assertions") or []:
        if not isinstance(assertion, dict):
            continue
        label = str(assertion.get("label", "")).lower()
        if "c2pa.ai-disclosure" in label:
            return True
        data = assertion.get("data")
        if not isinstance(data, dict):
            continue
        for action in data.get("actions") or []:
            if not isinstance(action, dict):
                continue
            dst = str(action.get("digitalSourceType", "")).lower()
            if any(marker in dst for marker in ai_markers):
                return True
        # Also inspect top-level digitalSourceType if present on custom assertion
        top_dst = str(data.get("digitalSourceType", "")).lower()
        if any(marker in top_dst for marker in ai_markers):
            return True
    return False


def _summarize_c2pa_store(store: dict[str, Any]) -> dict[str, Any]:
    """Extract normalized C2PA metadata dictionary suitable for Evidence.c2pa persistence and UI."""
    active_id = store.get("active_manifest")
    manifests = store.get("manifests") or {}
    active = manifests.get(active_id, {}) if active_id else {}
    sig_info = active.get("signature_info") or {}
    issuer = sig_info.get("issuer") or sig_info.get("common_name") or "Unknown signer"
    cg_list = active.get("claim_generator_info") or []
    claim_gen = cg_list[0].get("name") if cg_list and isinstance(cg_list[0], dict) else active.get("claim_generator")

    val_results = store.get("validation_results") or {}
    active_val = val_results.get("activeManifest") or {}
    failures = [str(f.get("code", "")) for f in (active_val.get("failure") or []) if isinstance(f, dict)]
    successes = [str(s.get("code", "")) for s in (active_val.get("success") or []) if isinstance(s, dict)]

    for vs in store.get("validation_status") or []:
        if isinstance(vs, dict) and vs.get("code"):
            code = str(vs["code"])
            if "mismatch" in code.lower() or "invalid" in code.lower() or "untrusted" in code.lower():
                if code not in failures:
                    failures.append(code)

    has_integrity_mismatch = any(
        "datahash.mismatch" in c.lower() or "claimsignature.mismatch" in c.lower() or "invalid" in c.lower()
        for c in failures
    )
    ai_disclosed = _has_ai_disclosure(active)
    sig_validated = any("claimsignature.validated" in c.lower() for c in successes)
    untrusted_ca = any("signingcredential.untrusted" in c.lower() for c in failures)

    if has_integrity_mismatch:
        rule = "c2pa_integrity_mismatch"
    elif ai_disclosed:
        rule = "c2pa_ai_disclosed"
    elif sig_validated and untrusted_ca:
        rule = "c2pa_valid_untrusted_ca"
    elif sig_validated and not failures:
        rule = "c2pa_verified"
    else:
        rule = "c2pa_unverified"

    return {
        "present": True,
        "rule": rule,
        "active_manifest": active_id,
        "issuer": issuer,
        "claim_generator": claim_gen,
        "signed_time": sig_info.get("time"),
        "signature_validated": sig_validated,
        "integrity_mismatch": has_integrity_mismatch,
        "ai_disclosed": ai_disclosed,
        "untrusted_ca": untrusted_ca,
        "failures": failures,
        "successes": successes,
    }


def extract_c2pa_summary(image_path: Path | None) -> dict[str, Any] | None:
    """Best-effort offline C2PA metadata summary for ingestion & Evidence.c2pa persistence."""
    if image_path is None or not image_path.exists():
        return None
    mod_ok, store, _ = _extract_c2pa_info(image_path)
    if not mod_ok or store is None:
        return None
    return _summarize_c2pa_store(store)


def check_provenance(
    evidence: Evidence,
    image_path: Path | None,
    screening_note: str | None = None,
) -> list[CheckResult]:
    """Inspect embedded C2PA Content Credentials offline without failing unsigned photos."""
    if evidence.kind != "photo":
        return []
    if image_path is None or not image_path.exists():
        return [
            CheckResult(
                id="provenance",
                question="provenance",
                scope="item",
                evidence_ids=[evidence.id],
                status="info",
                title=f"Provenance check skipped for {evidence.id}",
                summary="Image file unavailable on disk; Content Credentials were not inspected.",
                derivation=[
                    step_input(f"Photo {evidence.id} file path missing."),
                    step_result("C2PA provenance check skipped."),
                ],
                data={"rule": "c2pa_file_missing"},
                source="deterministic",
                threshold_note=screening_note,
            )
        ]

    mod_ok, store, err_msg = _extract_c2pa_info(image_path)

    if not mod_ok:
        return [
            CheckResult(
                id="provenance",
                question="provenance",
                scope="item",
                evidence_ids=[evidence.id],
                status="info",
                title=f"C2PA module absent for {evidence.id}",
                summary="Optional C2PA module not installed; standard physical checks applied.",
                derivation=[
                    step_input(f"Photo {evidence.id} submitted for provenance check."),
                    step_result("c2pa-python not installed; Content Credentials skipped."),
                ],
                data={"rule": "c2pa_module_absent"},
                source="deterministic",
                threshold_note=screening_note,
            )
        ]

    if store is None:
        return [
            CheckResult(
                id="provenance",
                question="provenance",
                scope="item",
                evidence_ids=[evidence.id],
                status="info",
                title=f"No Content Credentials in {evidence.id}",
                summary="No Content Credentials present; physical & arithmetic screening applied.",
                derivation=[
                    step_input(f"Inspected JUMBF boxes in {evidence.id}."),
                    step_result(
                        err_msg
                        or "No embedded C2PA manifest found. Absence of C2PA is normal for standard cameras."
                    ),
                ],
                data={"rule": "c2pa_unsigned"},
                source="deterministic",
                threshold_note=screening_note,
            )
        ]

    info = _summarize_c2pa_store(store)
    issuer = info["issuer"]
    claim_gen = info["claim_generator"]
    failures = info["failures"]
    successes = info["successes"]
    rule = info["rule"]

    derivation: list[Step] = [
        step_input(f"Found embedded C2PA manifest in {evidence.id} (generator: {claim_gen or 'unspecified'})."),
        step_calc(f"Signer: {issuer}; validation successes={len(successes)}, failures={len(failures)}."),
    ]

    if rule == "c2pa_integrity_mismatch":
        status = "fail"
        title = f"C2PA integrity mismatch in {evidence.id}"
        summary = "Embedded Content Credentials signature does not match current image bytes."
        derivation.append(step_rule("C2PA dataHash or claimSignature mismatch indicates post-signing modification."))
        derivation.append(step_result(summary))
    elif rule == "c2pa_ai_disclosed":
        status = "fail"
        title = f"C2PA discloses generative AI origin for {evidence.id}"
        summary = "Content Credentials explicitly declare generative AI origin for this asset."
        derivation.append(step_rule("Assertion declares trainedAlgorithmicMedia / AI origin."))
        derivation.append(step_result(summary))
    elif rule == "c2pa_valid_untrusted_ca":
        status = "info"
        title = f"C2PA intact (unrecognized signer) in {evidence.id}"
        summary = f"Manifest hash & signature intact, signed by an unrecognized/self-signed certificate ({issuer})."
        derivation.append(step_result(summary))
    elif rule == "c2pa_verified":
        status = "pass"
        title = f"C2PA Content Credentials verified for {evidence.id}"
        summary = f"Cryptographically signed capture verified ({claim_gen or 'hardware/C2PA'}, {issuer})."
        derivation.append(step_result(summary))
    else:
        status = "info"
        title = f"C2PA manifest unverified for {evidence.id}"
        summary = f"Embedded C2PA manifest present from {issuer}, but trust status could not be confirmed."
        derivation.append(step_result(summary))

    return [
        CheckResult(
            id="provenance",
            question="provenance",
            scope="item",
            evidence_ids=[evidence.id],
            status=status,  # type: ignore[arg-type]
            title=title,
            summary=summary,
            derivation=derivation,
            data={
                "rule": rule,
                "issuer": issuer,
                "claim_generator": claim_gen,
                "failures": failures,
                "successes": successes,
            },
            source="deterministic",
            threshold_note=screening_note,
        )
    ]
