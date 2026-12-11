from __future__ import annotations

from dataclasses import dataclass

from app.services.config_loader import NetMeteringRules, TariffPlan, TariffSlab


@dataclass(frozen=True)
class SlabLineItem:
    slab_label: str
    units_kwh: float
    rate_inr_per_kwh: float
    charge_inr: float


@dataclass(frozen=True)
class MonthlyBillBreakdown:
    billed_units_kwh: float
    energy_charge_inr: float
    fixed_charge_inr: float
    electricity_duty_inr: float
    rebate_inr: float
    total_bill_inr: float
    slab_items: list[SlabLineItem]


def calculate_telescopic_energy_charge(
    units_kwh: float,
    slabs: list[TariffSlab],
) -> tuple[float, list[SlabLineItem]]:
    """Compute OERC telescopic slab energy charge deterministically."""
    remaining = max(0.0, float(units_kwh))
    total_charge = 0.0
    items: list[SlabLineItem] = []

    for slab in slabs:
        if remaining <= 0.0:
            break
        if slab.max_kwh is None:
            slab_units = remaining
            label = f">{int(slab.min_kwh)} kWh"
        else:
            width = max(0.0, slab.max_kwh - slab.min_kwh)
            slab_units = min(remaining, width)
            label = f"{int(slab.min_kwh)}-{int(slab.max_kwh)} kWh"

        charge = slab_units * slab.rate_inr_per_kwh
        total_charge += charge
        items.append(
            SlabLineItem(
                slab_label=label,
                units_kwh=round(slab_units, 3),
                rate_inr_per_kwh=slab.rate_inr_per_kwh,
                charge_inr=round(charge, 2),
            )
        )
        remaining -= slab_units

    return total_charge, items


def calculate_monthly_bill(
    billed_units_kwh: float,
    sanctioned_load_kw: float,
    tariff_plan: TariffPlan,
    apply_digital_rebate: bool = False,
    apply_ebill_rebate: bool = False,
) -> MonthlyBillBreakdown:
    """Deterministic OERC monthly bill calculation (no LLM involvement)."""
    units = max(0.0, float(billed_units_kwh))
    load_kw = max(0.0, float(sanctioned_load_kw))

    energy_charge, slab_items = calculate_telescopic_energy_charge(units, tariff_plan.slabs)
    fixed_charge = load_kw * tariff_plan.fixed_charge_per_kw_month_inr
    electricity_duty = energy_charge * tariff_plan.electricity_duty_rate

    rebate = 0.0
    if apply_digital_rebate:
        rebate += energy_charge * tariff_plan.digital_payment_rebate_rate
    if apply_ebill_rebate:
        rebate += tariff_plan.ebill_rebate_inr

    gross_total = energy_charge + fixed_charge + electricity_duty
    total_bill = max(0.0, gross_total - rebate)

    return MonthlyBillBreakdown(
        billed_units_kwh=round(units, 2),
        energy_charge_inr=round(energy_charge, 2),
        fixed_charge_inr=round(fixed_charge, 2),
        electricity_duty_inr=round(electricity_duty, 2),
        rebate_inr=round(rebate, 2),
        total_bill_inr=round(total_bill, 2),
        slab_items=slab_items,
    )


def invert_bill_to_monthly_kwh(
    target_bill_inr: float,
    sanctioned_load_kw: float,
    tariff_plan: TariffPlan,
    apply_digital_rebate: bool = False,
    apply_ebill_rebate: bool = False,
) -> float:
    """Invert a monthly ₹ electricity bill into exact kWh via monotonic binary search."""
    min_bill = calculate_monthly_bill(
        0.0, sanctioned_load_kw, tariff_plan, apply_digital_rebate, apply_ebill_rebate
    ).total_bill_inr
    if target_bill_inr <= min_bill:
        return 0.0

    low = 0.0
    high = 100000.0
    for _ in range(80):
        mid = 0.5 * (low + high)
        bill_mid = calculate_monthly_bill(
            mid, sanctioned_load_kw, tariff_plan, apply_digital_rebate, apply_ebill_rebate
        ).total_bill_inr
        if bill_mid < target_bill_inr:
            low = mid
        else:
            high = mid
    return round(0.5 * (low + high), 2)


def simulate_annual_net_metering_bills(
    monthly_gross_consumption_kwh: list[float],
    monthly_import_kwh: list[float],
    monthly_export_kwh: list[float],
    sanctioned_load_kw: float,
    tariff_plan: TariffPlan,
    net_metering_rules: NetMeteringRules,
    apply_digital_rebate: bool = False,
    apply_ebill_rebate: bool = False,
) -> dict:
    """Simulate one settlement period of monthly bills before and after rooftop solar.

    Months must be passed in settlement order (OERC: April to March). Surplus carries forward
    month to month within the period; whatever is left at the end lapses as free energy unless
    a year-end compensation rate is configured.
    """
    credit_balance = 0.0
    monthly_rows: list[dict] = []

    for idx, (gross_kwh, imp_kwh, exp_kwh) in enumerate(
        zip(monthly_gross_consumption_kwh, monthly_import_kwh, monthly_export_kwh), start=1
    ):
        before_bill = calculate_monthly_bill(
            gross_kwh,
            sanctioned_load_kw,
            tariff_plan,
            apply_digital_rebate=apply_digital_rebate,
            apply_ebill_rebate=apply_ebill_rebate,
        )

        if net_metering_rules.surplus_carry_forward_within_year:
            net_position = imp_kwh - exp_kwh - credit_balance
            if net_position >= 0.0:
                net_billed_kwh = net_position
                credit_balance = 0.0
            else:
                net_billed_kwh = 0.0
                credit_balance = abs(net_position)
        else:
            net_billed_kwh = max(0.0, imp_kwh - exp_kwh)

        after_bill = calculate_monthly_bill(
            net_billed_kwh,
            sanctioned_load_kw,
            tariff_plan,
            apply_digital_rebate=apply_digital_rebate,
            apply_ebill_rebate=apply_ebill_rebate,
        )

        monthly_savings = before_bill.total_bill_inr - after_bill.total_bill_inr
        monthly_rows.append(
            {
                "month_index": idx,
                "bill_before_solar_inr": before_bill.total_bill_inr,
                "bill_after_solar_inr": after_bill.total_bill_inr,
                "monthly_savings_inr": round(monthly_savings, 2),
                "net_billed_units_kwh": round(net_billed_kwh, 2),
                "carried_credit_kwh": round(credit_balance, 2),
            }
        )

    year_end_surplus_kwh = credit_balance
    compensation_rate = float(net_metering_rules.year_end_surplus_compensation_inr_per_kwh)
    surplus_compensation_inr = year_end_surplus_kwh * compensation_rate
    lapsed_credit_kwh = (
        year_end_surplus_kwh
        if net_metering_rules.year_end_surplus_lapses and compensation_rate <= 0.0
        else 0.0
    )
    annual_before = sum(r["bill_before_solar_inr"] for r in monthly_rows)
    annual_after = sum(r["bill_after_solar_inr"] for r in monthly_rows)
    annual_savings = annual_before - annual_after + surplus_compensation_inr

    return {
        "monthly_bills": monthly_rows,
        "avg_monthly_bill_before_solar_inr": round(annual_before / len(monthly_rows), 2),
        "avg_monthly_bill_after_solar_inr": round(annual_after / len(monthly_rows), 2),
        "avg_monthly_savings_inr": round(annual_savings / len(monthly_rows), 2),
        "annual_bill_before_solar_inr": round(annual_before, 2),
        "annual_bill_after_solar_inr": round(annual_after, 2),
        "annual_savings_inr": round(annual_savings, 2),
        "year_end_lapsed_credit_kwh": round(lapsed_credit_kwh, 2),
        "year_end_surplus_kwh": round(year_end_surplus_kwh, 2),
        "year_end_surplus_compensation_inr": round(surplus_compensation_inr, 2),
    }
