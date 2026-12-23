"""Tonnage match check: Reconciles sum of slip net weights against claimed bundle tonnage."""

from shadowproof.core.models import CheckResult, Evidence, Status, Step
from shadowproof.core.config import TonnageThresholds
from shadowproof.checks.common import step_input, step_calc, step_rule, step_result


def check_tonnage_match(
    evidence_list: list[Evidence],
    claimed_bundle_t: float,
    thresholds: TonnageThresholds | None = None,
    screening_note: str | None = None,
) -> list[CheckResult]:
    """Compare cumulative net tonnage from weighbridge slips against bundle claim."""
    t = thresholds or TonnageThresholds()
    all_slip_items = [e for e in evidence_list if e.kind == "slip"]
    slips = [
        e for e in all_slip_items
        if e.slip and e.slip.legible and e.slip.net_kg is not None
    ]
    illegible_count = len(all_slip_items) - len(slips)

    if not slips or claimed_bundle_t <= 0:
        return [
            CheckResult(
                id="tonnage_match",
                question="numbers",
                scope="case",
                evidence_ids=[e.id for e in evidence_list if e.kind == "slip"],
                status="info",
                title="Cumulative tonnage check not assessed",
                summary="No readable weighbridge slips with stated net weights found in claim bundle.",
                derivation=[
                    step_input("No readable net weights recorded across evidence slips."),
                    step_result("Cumulative bundle tonnage reconciliation skipped."),
                ],
                data={"sum_net_t": 0.0, "claimed_bundle_t": claimed_bundle_t},
                source="deterministic",
                threshold_note=screening_note,
            )
        ]

    sum_net_kg = sum(s.slip.net_kg for s in slips if s.slip and s.slip.net_kg is not None)
    sum_net_t = sum_net_kg / 1000.0

    rel = (sum_net_t - claimed_bundle_t) / claimed_bundle_t
    abs_rel = abs(rel)
    rel_pct = round(abs_rel * 100.0, 1)

    derivation: list[Step] = []
    slip_details = ", ".join(f"{s.id}: {s.slip.net_kg:,.0f} kg" for s in slips if s.slip and s.slip.net_kg is not None)
    derivation.append(step_input(f"Slip stated net weights: {slip_details}."))
    derivation.append(
        step_calc(f"Sum of slip net weights = {sum_net_kg:,.0f} kg ({sum_net_t:.2f} t); claimed bundle = {claimed_bundle_t:.2f} t.")
    )
    derivation.append(step_calc(f"Relative discrepancy: {rel_pct}%."))
    derivation.append(
        step_rule(
            f"Reconciliation thresholds: <= {int(t.pass_rel * 100)}% pass; "
            f"<= {int(t.warn_rel * 100)}% warn; > {int(t.warn_rel * 100)}% fail."
        )
    )

    if illegible_count > 0:
        derivation.append(
            step_calc(f"Excluded {illegible_count} illegible or incomplete slip(s) from cumulative net sum.")
        )

    data = {
        "sum_net_kg": sum_net_kg,
        "sum_net_t": round(sum_net_t, 3),
        "claimed_bundle_t": claimed_bundle_t,
        "relative_discrepancy": round(rel, 4),
        "discrepancy_pct": rel_pct,
        "excluded_illegible_slips": illegible_count,
        "slip_items": [
            {"id": s.id, "net_kg": s.slip.net_kg} for s in slips if s.slip and s.slip.net_kg is not None
        ],
    }

    status: Status
    if abs_rel <= t.pass_rel:
        status = "pass"
        title = "Cumulative bundle tonnage matches slips"
        summary = (
            f"Sum of weighbridge slips ({sum_net_t:.2f} t) reconciles with "
            f"claimed bundle tonnage ({claimed_bundle_t:.2f} t, discrepancy {rel_pct}%)."
        )
        derivation.append(step_result("Documented net tonnage matches claimed claim volume."))
    elif abs_rel <= t.warn_rel:
        status = "warn"
        title = "Tonnage discrepancy between slips and claim"
        summary = (
            f"Sum of slips ({sum_net_t:.2f} t) differs from claimed tonnage "
            f"({claimed_bundle_t:.2f} t) by {rel_pct}% (threshold {int(t.pass_rel * 100)}%)."
        )
        derivation.append(step_result("Discrepancy warrants manual document reconciliation."))
    else:
        status = "fail"
        title = "Significant tonnage mismatch with claim"
        summary = (
            f"Sum of slips ({sum_net_t:.2f} t) contradicts claimed tonnage "
            f"({claimed_bundle_t:.2f} t) by {rel_pct}% (exceeds {int(t.warn_rel * 100)}% tolerance)."
        )
        derivation.append(step_result("Material contradiction between documented slip tonnage and claimed volume."))

    return [
        CheckResult(
            id="tonnage_match",
            question="numbers",
            scope="case",
            evidence_ids=[s.id for s in slips],
            status=status,
            title=title,
            summary=summary,
            derivation=derivation,
            data=data,
            source="deterministic",
            threshold_note=screening_note,
        )
    ]
