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


def check_provenance(
    evidence: Evidence,
    image_path: Path | None,
    screening_note: str | None = None,
) -> list[CheckResult]:
    """Inspect embedded C2PA Content Credentials offline without failing unsigned photos."""
    if evidence.kind != "photo" or image_path is None or not image_path.exists():
        return []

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

    # Check legacy top-level validation_status list as well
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

    # Check AI disclosure in assertions
    ai_disclosed = False
    for assertion in active.get("assertions") or []:
        label = str(assertion.get("label", "")).lower()
        data_blob = json.dumps(assertion.get("data", {})).lower()
        if (
            "c2pa.ai-disclosure" in label
            or "trainedalgorithmicmedia" in data_blob
            or "compositewithtrainedalgorithmicmedia" in data_blob
        ):
            ai_disclosed = True
            break

    sig_validated = any("claimsignature.validated" in c.lower() for c in successes)
    untrusted_ca = any("signingcredential.untrusted" in c.lower() for c in failures)

    derivation: list[Step] = [
        step_input(f"Found embedded C2PA manifest in {evidence.id} (generator: {claim_gen or 'unspecified'})."),
        step_calc(f"Signer: {issuer}; validation successes={len(successes)}, failures={len(failures)}."),
    ]

    if has_integrity_mismatch:
        status = "fail"
        rule = "c2pa_integrity_mismatch"
        title = f"C2PA integrity mismatch in {evidence.id}"
        summary = "Embedded Content Credentials signature does not match current image bytes."
        derivation.append(step_rule("C2PA dataHash or claimSignature mismatch indicates post-signing modification."))
        derivation.append(step_result(summary))
    elif ai_disclosed:
        status = "fail"
        rule = "c2pa_ai_disclosed"
        title = f"C2PA discloses generative AI origin for {evidence.id}"
        summary = "Content Credentials explicitly declare generative AI origin for this asset."
        derivation.append(step_rule("Assertion declares trainedAlgorithmicMedia / AI origin."))
        derivation.append(step_result(summary))
    elif sig_validated and untrusted_ca:
        status = "info"
        rule = "c2pa_valid_untrusted_ca"
        title = f"C2PA intact (unrecognized signer) in {evidence.id}"
        summary = f"Manifest hash & signature intact, signed by an unrecognized/self-signed certificate ({issuer})."
        derivation.append(step_result(summary))
    elif sig_validated and not failures:
        status = "pass"
        rule = "c2pa_verified"
        title = f"C2PA Content Credentials verified for {evidence.id}"
        summary = f"Cryptographically signed capture verified ({claim_gen or 'hardware/C2PA'}, {issuer})."
        derivation.append(step_result(summary))
    else:
        status = "info"
        rule = "c2pa_unverified"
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
