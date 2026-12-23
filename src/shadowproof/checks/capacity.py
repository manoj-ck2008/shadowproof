"""Capacity check: Compares claimed monthly recycling volume against plant authorised capacity."""

from shadowproof.core.models import CheckResult, Status, Step
from shadowproof.core.config import CapacityThresholds
from shadowproof.checks.common import step_input, step_calc, step_rule, step_result


def check_capacity(
    claimed_monthly_t: float,
    capacity_t_per_month: float,
    thresholds: CapacityThresholds | None = None,
    screening_note: str | None = None,
) -> list[CheckResult]:
    """Verify that monthly recycling claims do not exceed authorised plant capacity."""
    t = thresholds or CapacityThresholds()

    if capacity_t_per_month <= 0 or claimed_monthly_t < 0:
        return [
            CheckResult(
                id="capacity",
                question="numbers",
                scope="case",
                evidence_ids=[],
                status="info",
                title="Plant capacity check skipped",
                summary="Authorised plant capacity not specified or claimed tonnage is negative.",
                derivation=[
                    step_input(
                        f"Capacity: {capacity_t_per_month}; monthly claim: {claimed_monthly_t}."
                    ),
                    step_result("Capacity ratio cannot be calculated from invalid or missing bounds."),
                ],
                data={"claimed_monthly_t": claimed_monthly_t, "capacity_t_per_month": capacity_t_per_month},
                source="deterministic",
                threshold_note=screening_note,
            )
        ]

    ratio = claimed_monthly_t / capacity_t_per_month
    pct = round(ratio * 100.0, 1)

    derivation: list[Step] = [
        step_input(f"Monthly claim: {claimed_monthly_t:,.1f} t; Authorised plant capacity: {capacity_t_per_month:,.1f} t/month."),
        step_calc(f"{claimed_monthly_t:,.1f} t claimed against {capacity_t_per_month:,.1f} t authorised = {pct}%."),
        step_rule(
            f"Capacity thresholds: < {int(t.pass_below * 100)}% pass; "
            f"{int(t.pass_below * 100)}%..{int(t.fail_above * 100)}% info (near limit); "
            f"> {int(t.fail_above * 100)}% fail (capacity exceeded)."
        ),
    ]

    data = {
        "claimed_monthly_t": claimed_monthly_t,
        "capacity_t_per_month": capacity_t_per_month,
        "ratio": round(ratio, 3),
        "percentage": pct,
    }

    status: Status
    if ratio < t.pass_below:
        status = "pass"
        title = "Claimed volume within plant capacity"
        summary = (
            f"Monthly claim ({claimed_monthly_t:,.1f} t) operates comfortably within "
            f"authorised capacity ({capacity_t_per_month:,.1f} t, {pct}% utilization)."
        )
        derivation.append(step_result("Operating well within plant processing limits."))
    elif ratio <= t.fail_above:
        status = "info"
        title = "Operating near authorised plant capacity"
        summary = (
            f"Monthly claim ({claimed_monthly_t:,.1f} t) represents {pct}% of "
            f"authorised capacity ({capacity_t_per_month:,.1f} t) - near authorised limit."
        )
        derivation.append(step_result("High plant utilization recorded; close to authorised capacity limit."))
    else:
        status = "fail"
        title = "Claimed volume exceeds authorised capacity"
        summary = (
            f"Monthly claim ({claimed_monthly_t:,.1f} t) exceeds authorised "
            f"capacity ({capacity_t_per_month:,.1f} t) by {pct - 100:.1f}% ({pct}% utilization)."
        )
        derivation.append(step_result("Volume exceeds statutory authorised processing capacity."))

    return [
        CheckResult(
            id="capacity",
            question="numbers",
            scope="case",
            evidence_ids=[],
            status=status,
            title=title,
            summary=summary,
            derivation=derivation,
            data=data,
            source="deterministic",
            threshold_note=screening_note,
        )
    ]
