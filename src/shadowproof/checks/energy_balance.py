"""CPCB Electricity & Energy-Balance check (thermodynamic operating floor)."""

from shadowproof.core.config import EnergyBounds
from shadowproof.core.models import CheckResult, Status, Step
from shadowproof.checks.common import step_assumption, step_calc, step_input, step_result, step_rule

DEFAULT_ENERGY_BOUNDS: dict[str, EnergyBounds] = {
    "manual_dismantling": EnergyBounds(
        fail_below_kwh_per_t=2.0, warn_below_kwh_per_t=5.0, warn_above_kwh_per_t=150.0
    ),
    "mechanical_shredding": EnergyBounds(
        fail_below_kwh_per_t=25.0, warn_below_kwh_per_t=55.0, warn_above_kwh_per_t=450.0
    ),
    "pcb_recovery": EnergyBounds(
        fail_below_kwh_per_t=60.0, warn_below_kwh_per_t=120.0, warn_above_kwh_per_t=900.0
    ),
    "plastic_extrusion": EnergyBounds(
        fail_below_kwh_per_t=120.0, warn_below_kwh_per_t=220.0, warn_above_kwh_per_t=1200.0
    ),
}


def check_energy_balance(
    monthly_electricity_kwh: float | None,
    claimed_monthly_t: float,
    process_type: str = "unspecified",
    energy_bounds: dict[str, EnergyBounds] | None = None,
    screening_note: str | None = None,
) -> list[CheckResult]:
    """Compare facility electricity usage against thermodynamic minimum per tonne processed."""
    bounds_map = energy_bounds or DEFAULT_ENERGY_BOUNDS

    if (
        monthly_electricity_kwh is None
        or process_type == "unspecified"
        or claimed_monthly_t <= 0
        or process_type not in bounds_map
    ):
        return [
            CheckResult(
                id="energy_balance",
                question="numbers",
                scope="case",
                evidence_ids=[],
                status="info",
                title="Facility electricity balance not assessed",
                summary="Electricity balance not assessed; utility consumption or process class not supplied.",
                derivation=[
                    step_input(
                        f"Utility consumption: {monthly_electricity_kwh if monthly_electricity_kwh is not None else 'not provided'}; "
                        f"process class: {process_type}."
                    ),
                    step_result("Electricity intensity check skipped due to missing utility or process inputs."),
                ],
                data={
                    "monthly_electricity_kwh": monthly_electricity_kwh,
                    "claimed_monthly_t": claimed_monthly_t,
                    "process_type": process_type,
                },
                source="deterministic",
                threshold_note=screening_note,
            )
        ]

    b = bounds_map[process_type]
    e_spec = monthly_electricity_kwh / claimed_monthly_t

    derivation: list[Step] = [
        step_input(
            f"Monthly utility electricity: {monthly_electricity_kwh:,.1f} kWh; "
            f"claimed monthly output: {claimed_monthly_t:,.1f} t ({process_type})."
        ),
        step_calc(f"Implied specific electricity intensity: {e_spec:.1f} kWh/t."),
        step_rule(
            f"Operating bounds for {process_type}: fail < {b.fail_below_kwh_per_t:.1f} kWh/t; "
            f"warn < {b.warn_below_kwh_per_t:.1f} or > {b.warn_above_kwh_per_t:.1f} kWh/t."
        ),
    ]

    data = {
        "monthly_electricity_kwh": monthly_electricity_kwh,
        "claimed_monthly_t": claimed_monthly_t,
        "process_type": process_type,
        "specific_kwh_per_t": round(e_spec, 2),
        "bounds": b.model_dump(),
    }

    status: Status
    if e_spec < b.fail_below_kwh_per_t:
        status = "fail"
        title = "Implied electricity intensity below operating minimum"
        summary = (
            f"Implied electricity intensity ({e_spec:.1f} kWh/t) falls below physical operating minimum "
            f"({b.fail_below_kwh_per_t:.1f} kWh/t) for {process_type}; assumes grid-metered power without "
            "unrecorded captive DG generation."
        )
        derivation.append(
            step_assumption("Assumes grid-metered electricity without unrecorded captive DG/solar generation.")
        )
        derivation.append(
            step_result(
                f"Grid electricity draw ({e_spec:.1f} kWh/t) does not reconcile with claimed {process_type} tonnage."
            )
        )
    elif e_spec < b.warn_below_kwh_per_t:
        status = "warn"
        title = "Low implied electricity intensity for process"
        summary = (
            f"Implied electricity intensity ({e_spec:.1f} kWh/t) is below expected range "
            f"({b.warn_below_kwh_per_t:.1f} kWh/t) for {process_type}."
        )
        derivation.append(
            step_assumption("Assumes grid-metered electricity without unrecorded captive DG/solar generation.")
        )
        derivation.append(step_result("Low grid electricity draw per tonne warrants utility bill and DG log review."))
    elif e_spec > b.warn_above_kwh_per_t:
        status = "warn"
        title = "Unusually high electricity intensity for claimed tonnage"
        summary = (
            f"Implied electricity intensity ({e_spec:.1f} kWh/t) exceeds upper bound "
            f"({b.warn_above_kwh_per_t:.1f} kWh/t) for {process_type}."
        )
        derivation.append(step_result("Elevated electricity draw per tonne; review co-located loads or meter scope."))
    else:
        status = "pass"
        title = "Facility electricity intensity consistent with process"
        summary = (
            f"Implied electricity intensity ({e_spec:.1f} kWh/t) falls within expected operating bounds "
            f"for {process_type}."
        )
        derivation.append(step_result("Utility power consumption reconciles with claimed recycling output."))

    return [
        CheckResult(
            id="energy_balance",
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
