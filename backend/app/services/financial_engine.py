from __future__ import annotations

from app.services.config_loader import ScenarioParams


def _compute_irr_pct(net_investment_inr: float, annual_cashflows: list[float]) -> float | None:
    """Compute exact 25-year Internal Rate of Return (%) deterministically via bisection."""
    if net_investment_inr <= 0.0 or not annual_cashflows:
        return None
    series = [-float(net_investment_inr)] + [float(cf) for cf in annual_cashflows]

    def npv(rate: float) -> float:
        return sum(cf / ((1.0 + rate) ** t) for t, cf in enumerate(series))

    low, high = -0.50, 5.00
    f_low = npv(low)
    f_high = npv(high)
    if f_low * f_high > 0:
        return None

    for _ in range(80):
        mid = 0.5 * (low + high)
        f_mid = npv(mid)
        if abs(f_mid) < 1e-6:
            return round(mid * 100.0, 2)
        if f_low * f_mid <= 0:
            high = mid
        else:
            low = mid
            f_low = f_mid
    return round(0.5 * (low + high) * 100.0, 2)


def build_financial_projections(
    year1_annual_savings_inr: float,
    year1_generation_kwh: float,
    proposed_capacity_kw: float,
    net_investment_inr: float,
    scenario: ScenarioParams,
    horizon_years: int = 25,
    discount_rate: float = 0.08,
    om_escalation_rate: float = 0.03,
) -> dict:
    """Project 10-year and 25-year solar cashflows, payback, ROI, IRR, and LCOE."""
    cashflows: list[dict] = []
    cumulative = -float(net_investment_inr)
    payback_years: float | None = None

    if net_investment_inr <= 0.0:
        payback_years = 0.0

    for year in range(1, horizon_years + 1):
        degrad_factor = (1.0 - scenario.annual_degradation_rate) ** (year - 1)
        esc_factor = (1.0 + scenario.annual_tariff_escalation_rate) ** (year - 1)

        gen_kwh = year1_generation_kwh * degrad_factor
        gross_savings = year1_annual_savings_inr * degrad_factor * esc_factor
        om_cost = proposed_capacity_kw * scenario.annual_om_per_kwp_inr * ((1.0 + om_escalation_rate) ** (year - 1))
        inv_cost = (
            proposed_capacity_kw * scenario.inverter_replacement_per_kwp_inr
            if year == scenario.inverter_replacement_year
            else 0.0
        )

        net_annual = gross_savings - om_cost - inv_cost
        prev_cum = cumulative
        cumulative += net_annual

        if payback_years is None and prev_cum < 0.0 and cumulative >= 0.0 and net_annual > 0.0:
            fraction = abs(prev_cum) / net_annual
            payback_years = round((year - 1) + fraction, 2)

        cashflows.append(
            {
                "year": year,
                "generation_kwh": round(gen_kwh, 2),
                "gross_bill_savings_inr": round(gross_savings, 2),
                "om_cost_inr": round(om_cost, 2),
                "inverter_replacement_inr": round(inv_cost, 2),
                "net_cashflow_inr": round(net_annual, 2),
                "cumulative_net_cashflow_inr": round(cumulative, 2),
            }
        )

    def _summarize_horizon(h: int) -> dict:
        subset = cashflows[:h]
        gross = sum(r["gross_bill_savings_inr"] for r in subset)
        costs = sum(r["om_cost_inr"] + r["inverter_replacement_inr"] for r in subset)
        net_profit = subset[-1]["cumulative_net_cashflow_inr"]
        roi_pct = (
            round((net_profit / net_investment_inr) * 100.0, 2)
            if net_investment_inr > 0.0
            else None
        )
        return {
            "horizon_years": h,
            "total_generation_kwh": round(sum(r["generation_kwh"] for r in subset), 2),
            "gross_bill_savings_inr": round(gross, 2),
            "total_om_and_replacement_inr": round(costs, 2),
            "cumulative_net_profit_inr": round(net_profit, 2),
            "roi_pct": roi_pct,
        }

    proj_25 = _summarize_horizon(25)
    total_25_gen = proj_25["total_generation_kwh"]
    lcoe_inr_per_kwh = (
        round((net_investment_inr + proj_25["total_om_and_replacement_inr"]) / total_25_gen, 2)
        if total_25_gen > 0.0
        else None
    )
    irr_pct = _compute_irr_pct(
        net_investment_inr=net_investment_inr,
        annual_cashflows=[r["net_cashflow_inr"] for r in cashflows],
    )

    npv_inr = -float(net_investment_inr) + sum(
        r["net_cashflow_inr"] / ((1.0 + discount_rate) ** r["year"]) for r in cashflows
    )

    return {
        "npv_inr": round(npv_inr, 2),
        "discount_rate": discount_rate,
        "payback_period_years": payback_years,
        "irr_pct": irr_pct,
        "lcoe_inr_per_kwh": lcoe_inr_per_kwh,
        "projection_10_year": _summarize_horizon(10),
        "projection_25_year": proj_25,
        "yearly_cashflows": cashflows,
    }
