"""Slip math check: Weighbridge slip weight arithmetic and date consistency."""

from app.core.models import CheckResult, Evidence, SlipFields, Step
from app.core.config import SlipThresholds
from app.checks.common import step_input, step_calc, step_rule, step_result, tag_for_source


def check_slip_math(
    evidence: Evidence,
    case_period: str,
    thresholds: SlipThresholds | None = None,
    screening_note: str | None = None,
) -> list[CheckResult]:
    """Verify weighbridge arithmetic: gross - tare = net."""
    if evidence.kind != "slip":
        return []

    t = thresholds or SlipThresholds()
    slip = evidence.slip or SlipFields()
    source = evidence.slip_source or "deterministic"
    source_tag = tag_for_source(source)

    if not slip.legible or slip.gross_kg is None or slip.tare_kg is None or slip.net_kg is None:
        ai_offline = source in ("deterministic", "offline_unavailable")
        reason = "could not read slip (AI offline)" if ai_offline else "slip not legible or fields missing"
        return [
            CheckResult(
                id="slip_math",
                question="numbers",
                scope="item",
                evidence_ids=[evidence.id],
                status="info",
                title=f"Slip math not assessed for {evidence.id}",
                summary=f"Weighbridge slip {evidence.id}: {reason}.",
                derivation=[
                    step_input(f"Slip {evidence.id} readings incomplete or illegible."),
                    step_result(f"Weighbridge arithmetic evaluation skipped: {reason}."),
                ],
                data={
                    "gross_kg": slip.gross_kg,
                    "tare_kg": slip.tare_kg,
                    "net_kg": slip.net_kg,
                    "date": slip.date,
                    "time": slip.time,
                },
                source=source,
                threshold_note=screening_note,
            )
        ]

    gross = slip.gross_kg
    tare = slip.tare_kg
    net = slip.net_kg
    expected_net = gross - tare
    diff = expected_net - net
    abs_diff = abs(diff)

    derivation: list[Step] = [
        step_input(
            f"Slip {evidence.id} stated values: Gross {gross:,.0f} kg, Tare {tare:,.0f} kg, Net {net:,.0f} kg."
        ),
        step_calc(
            f"Gross {gross:,.0f} - Tare {tare:,.0f} = {expected_net:,.0f} kg; slip states {net:,.0f} kg; difference {abs_diff:,.0f} kg."
        ),
        step_rule(
            f"Tolerance threshold is {t.tolerance_kg:,.0f} kg ({screening_note or 'Screening threshold'})."
        ),
    ]

    data = {
        "gross_kg": gross,
        "tare_kg": tare,
        "net_kg": net,
        "expected_net_kg": expected_net,
        "difference_kg": abs_diff,
        "date": slip.date,
        "time": slip.time,
        "vehicle_no": slip.vehicle_no,
    }

    if abs_diff > t.tolerance_kg:
        status = "fail"
        title = f"Arithmetic contradiction on slip {evidence.id}"
        summary = (
            f"Gross ({gross:,.0f} kg) minus Tare ({tare:,.0f} kg) is {expected_net:,.0f} kg, "
            f"but slip states {net:,.0f} kg (discrepancy of {abs_diff:,.0f} kg)."
        )
        derivation.append(
            step_result(
                f"Document arithmetic discrepancy ({abs_diff:,.0f} kg) exceeds acceptable tolerance."
            )
        )
    else:
        # Check date against case period (e.g. "2026-09")
        date_str = slip.date or ""
        date_outside = False
        if case_period and date_str and not date_str.startswith(case_period):
            date_outside = True

        if date_outside:
            status = "warn"
            title = f"Slip date outside period for {evidence.id}"
            summary = (
                f"Slip arithmetic reconciles (|diff| <= {t.tolerance_kg:,.0f} kg), "
                f"but recorded date ({date_str}) is outside claim period ({case_period})."
            )
            derivation.append(
                step_result(
                    f"Arithmetic consistent, but transaction date {date_str} falls outside claim month {case_period}."
                )
            )
        else:
            status = "pass"
            title = f"Slip arithmetic reconciled for {evidence.id}"
            summary = (
                f"Weighbridge arithmetic reconciles exactly (Gross - Tare = Net, "
                f"diff {abs_diff:,.0f} kg <= {t.tolerance_kg:,.0f} kg)."
            )
            derivation.append(step_result("Document weights reconcile within tolerance."))

    return [
        CheckResult(
            id="slip_math",
            question="numbers",
            scope="item",
            evidence_ids=[evidence.id],
            status=status,
            title=title,
            summary=summary,
            derivation=derivation,
            data=data,
            source=source,
            threshold_note=screening_note,
        )
    ]
