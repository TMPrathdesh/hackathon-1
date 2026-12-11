from __future__ import annotations

import calendar
import logging
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.services.config_loader import (
    NetMeteringRules,
    PMSuryaGharConfig,
    SolarAssumptionsConfig,
    TariffPlan,
    load_assumptions_config,
    load_subsidy_config,
    load_tariff_config,
    normalize_location,
    physics_prior_kwh_per_kwp,
    resolve_tariff_plan,
    yield_source_label,
)
from app.services.financial_engine import build_financial_projections
from app.services.subsidy_engine import (
    SubsidyCalculation,
    calculate_pm_surya_ghar_subsidy,
    estimate_installation_cost_inr,
)
from app.services.tariff_engine import (
    invert_bill_to_monthly_kwh,
    simulate_annual_net_metering_bills,
)
from ml.predict import load_model_card, simulate_generation_batch

logger = logging.getLogger("app.services.solar_calculator")

SCENARIO_KEYS: tuple[str, ...] = ("conservative", "expected", "optimistic")
SIZING_STEP_KW = 0.5
MAX_SIZING_KW = 10.0


@dataclass(frozen=True)
class SettlementMonth:
    label: str  # YYYY-MM
    short: str  # Apr
    month_num: int


def settlement_months(start_month: int, today: date | None = None) -> list[SettlementMonth]:
    """The 12 months of the current OERC settlement period (financial year April to March)."""
    today = today or date.today()
    fy_start_year = today.year if today.month >= start_month else today.year - 1
    out: list[SettlementMonth] = []
    for i in range(12):
        m = (start_month - 1 + i) % 12 + 1
        y = fy_start_year + (start_month - 1 + i) // 12
        out.append(SettlementMonth(label=f"{y}-{m:02d}", short=calendar.month_abbr[m], month_num=m))
    return out


def settlement_period_label(months: list[SettlementMonth]) -> str:
    first, last = months[0], months[-1]
    return (
        f"FY {first.label[:4]}-{last.label[2:4]} "
        f"({first.short} {first.label[:4]} to {last.short} {last.label[:4]})"
    )


def monthly_consumption_curve(
    average_kwh: float,
    category: str,
    months: list[SettlementMonth],
    assumptions: SolarAssumptionsConfig,
) -> list[float]:
    """Spread an average monthly consumption across the year using the seasonal demand profile."""
    profile = assumptions.monthly_consumption_profile.get(category) or {}
    weights = [float(profile.get(str(m.month_num), 1.0)) for m in months]
    mean_w = sum(weights) / len(weights) if weights else 1.0
    return [average_kwh * w / mean_w for w in weights]


class _GenerationSource:
    """Per-capacity, per-scenario monthly generation and self-consumption ratio."""

    source_id: str
    label: str

    def curves(self, capacities: list[float]) -> dict[float, dict[str, tuple[list[float], list[float]]]]:
        raise NotImplementedError


class _BaselineGeneration(_GenerationSource):
    source_id = "public_irradiance_baseline_assumption"

    def __init__(
        self,
        location: str,
        category: str,
        months: list[SettlementMonth],
        assumptions: SolarAssumptionsConfig,
    ) -> None:
        self.label = yield_source_label()
        self.priors = [physics_prior_kwh_per_kwp(location, m.month_num, assumptions) for m in months]
        self.assumptions = assumptions
        self.base_sc = assumptions.default_self_consumption_ratio.get(category, 0.42)

    def curves(self, capacities: list[float]) -> dict[float, dict[str, tuple[list[float], list[float]]]]:
        out: dict[float, dict[str, tuple[list[float], list[float]]]] = {}
        for cap in capacities:
            per_sc: dict[str, tuple[list[float], list[float]]] = {}
            for key in SCENARIO_KEYS:
                sc = self.assumptions.scenarios[key]
                gen = [cap * p * sc.yield_multiplier for p in self.priors]
                ratio = min(0.95, max(0.10, self.base_sc * sc.self_consumption_multiplier))
                per_sc[key] = (gen, [ratio] * len(gen))
            out[cap] = per_sc
        return out


class _MLGeneration(_GenerationSource):
    source_id = "trained_ml_simulation_pipeline"

    def __init__(
        self,
        location: str,
        tariff: str,
        phase: str,
        sanctioned_load_kw: float,
        consumption: list[float],
        months: list[SettlementMonth],
        assumptions: SolarAssumptionsConfig,
        models_dir: Path,
        explain_capacity: float,
    ) -> None:
        self.location = location
        self.tariff = tariff
        self.phase = phase
        self.load = sanctioned_load_kw
        self.consumption = consumption
        self.months = months
        self.assumptions = assumptions
        self.models_dir = models_dir
        self.explain_capacity = explain_capacity
        self.drivers: list[dict[str, Any]] = []
        self.drivers_target: str | None = None
        self.data_source = "unknown"
        self.model_names: dict[str, str] = {}
        self.label = "Trained Pipeline B (physics-informed gradient boosting, P10/P50/P90)"

    def curves(self, capacities: list[float]) -> dict[float, dict[str, tuple[list[float], list[float]]]]:
        res = simulate_generation_batch(
            location=self.location,
            tariff=self.tariff,
            phase=self.phase,
            sanctioned_load_kw=self.load,
            monthly_consumption_kwh=self.consumption,
            bill_months=[m.label for m in self.months],
            capacities_kw=capacities,
            models_dir=self.models_dir,
            explain_capacity_kw=self.explain_capacity if self.explain_capacity in capacities else None,
        )
        self.drivers = res["drivers"] or self.drivers
        self.drivers_target = res.get("drivers_target") or self.drivers_target
        self.data_source = res["data_source"]
        self.model_names = res["model_names"]
        sy_model = self.model_names.get("specific_yield", "")
        if sy_model == "baseline":
            self.label = (
                "Trained Pipeline B: city-and-month yields learned from the training bills (this beat every "
                "gradient-boosting model on unseen consumers), with P10/P90 ranges from LightGBM quantile models"
            )
        else:
            self.label = f"Trained Pipeline B: {sy_model} on a physics prior, with P10/P90 ranges from LightGBM quantile models"
        out: dict[float, dict[str, tuple[list[float], list[float]]]] = {}
        quantile_for = {"conservative": "p10", "expected": "p50", "optimistic": "p90"}
        for cap in capacities:
            arrays = res["by_capacity"][float(cap)]
            per_sc: dict[str, tuple[list[float], list[float]]] = {}
            for key in SCENARIO_KEYS:
                sc = self.assumptions.scenarios[key]
                gen = [float(v) for v in arrays[quantile_for[key]]]
                ratio = [
                    min(0.95, max(0.05, float(r) * sc.self_consumption_multiplier))
                    for r in arrays["self_consumption_ratio"]
                ]
                per_sc[key] = (gen, ratio)
            out[cap] = per_sc
        return out


def _energy_rows(
    months: list[SettlementMonth],
    generation: list[float],
    consumption: list[float],
    sc_ratio: list[float],
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for m, gen, cons, ratio in zip(months, generation, consumption, sc_ratio):
        self_cons = min(gen * ratio, gen, cons)
        rows.append(
            {
                "bill_month": m.label,
                "month_label": m.short,
                "solar_generation_kwh": round(gen, 2),
                "gross_consumption_kwh": round(cons, 2),
                "self_consumption_kwh": round(self_cons, 2),
                "import_units_kwh": round(max(0.0, cons - self_cons), 2),
                "export_units_kwh": round(max(0.0, gen - self_cons), 2),
            }
        )
    return rows


def _evaluate(
    capacity_kw: float,
    scenario_key: str,
    energy: list[dict[str, Any]],
    sanctioned_load_kw: float,
    tariff_plan: TariffPlan,
    nm_rules: NetMeteringRules,
    subsidy: SubsidyCalculation,
    assumptions: SolarAssumptionsConfig,
    apply_digital_rebate: bool,
    apply_ebill_rebate: bool,
    upfront_override_inr: float | None = None,
) -> dict[str, Any]:
    sc_params = assumptions.scenarios[scenario_key]
    billing = simulate_annual_net_metering_bills(
        monthly_gross_consumption_kwh=[r["gross_consumption_kwh"] for r in energy],
        monthly_import_kwh=[r["import_units_kwh"] for r in energy],
        monthly_export_kwh=[r["export_units_kwh"] for r in energy],
        sanctioned_load_kw=sanctioned_load_kw,
        tariff_plan=tariff_plan,
        net_metering_rules=nm_rules,
        apply_digital_rebate=apply_digital_rebate,
        apply_ebill_rebate=apply_ebill_rebate,
    )
    install_cost, cost_per_kwp = estimate_installation_cost_inr(capacity_kw, sc_params, assumptions)
    if upfront_override_inr is not None:
        net_investment = float(upfront_override_inr)
    else:
        net_investment = max(0.0, round(install_cost - subsidy.total_subsidy_inr, 2))

    annual_gen = sum(r["solar_generation_kwh"] for r in energy)
    annual_cons = sum(r["gross_consumption_kwh"] for r in energy)
    annual_self = sum(r["self_consumption_kwh"] for r in energy)
    annual_imp = sum(r["import_units_kwh"] for r in energy)
    annual_exp = sum(r["export_units_kwh"] for r in energy)

    proj = build_financial_projections(
        year1_annual_savings_inr=billing["annual_savings_inr"],
        year1_generation_kwh=annual_gen,
        proposed_capacity_kw=capacity_kw,
        net_investment_inr=net_investment,
        scenario=sc_params,
        discount_rate=assumptions.finance.discount_rate,
        om_escalation_rate=assumptions.finance.om_cost_escalation_rate,
    )
    ef = assumptions.finance.grid_emission_factor_kg_per_kwh
    gen_25 = proj["projection_25_year"]["total_generation_kwh"]

    return {
        "billing": billing,
        "install_cost_inr": install_cost,
        "cost_per_kwp_inr": cost_per_kwp,
        "net_investment_inr": net_investment,
        "annual": {
            "generation": annual_gen,
            "consumption": annual_cons,
            "self_consumption": annual_self,
            "import": annual_imp,
            "export": annual_exp,
        },
        "projections": proj,
        "environment": {
            "co2_avoided_tonnes_year1": round(annual_gen * ef / 1000.0, 2),
            "co2_avoided_tonnes_25y": round(gen_25 * ef / 1000.0, 1),
            "emission_factor_kg_per_kwh": ef,
        },
    }


def _scenario_payload(
    scenario_key: str,
    energy: list[dict[str, Any]],
    ev: dict[str, Any],
    subsidy: SubsidyCalculation,
    assumptions: SolarAssumptionsConfig,
) -> dict[str, Any]:
    sc_params = assumptions.scenarios[scenario_key]
    billing = ev["billing"]
    proj = ev["projections"]
    a = ev["annual"]
    monthly_combined = [{**e, **b} for e, b in zip(energy, billing["monthly_bills"])]
    return {
        "label": sc_params.label,
        "monthly_averages": {
            "solar_generation_kwh": round(a["generation"] / 12.0, 2),
            "self_consumption_kwh": round(a["self_consumption"] / 12.0, 2),
            "grid_import_kwh": round(a["import"] / 12.0, 2),
            "grid_export_kwh": round(a["export"] / 12.0, 2),
            "bill_before_solar_inr": billing["avg_monthly_bill_before_solar_inr"],
            "bill_after_solar_inr": billing["avg_monthly_bill_after_solar_inr"],
            "monthly_savings_inr": billing["avg_monthly_savings_inr"],
        },
        "annual_totals": {
            "solar_generation_kwh": round(a["generation"], 2),
            "gross_consumption_kwh": round(a["consumption"], 2),
            "self_consumption_kwh": round(a["self_consumption"], 2),
            "grid_import_kwh": round(a["import"], 2),
            "grid_export_kwh": round(a["export"], 2),
            "bill_before_solar_inr": billing["annual_bill_before_solar_inr"],
            "bill_after_solar_inr": billing["annual_bill_after_solar_inr"],
            "annual_savings_inr": billing["annual_savings_inr"],
            "year_end_lapsed_credit_kwh": billing["year_end_lapsed_credit_kwh"],
            "year_end_surplus_kwh": billing["year_end_surplus_kwh"],
            "year_end_surplus_compensation_inr": billing["year_end_surplus_compensation_inr"],
            "generation_to_consumption_pct": round(100.0 * a["generation"] / a["consumption"], 1)
            if a["consumption"] > 0
            else None,
        },
        "financials": {
            "installation_cost_inr": ev["install_cost_inr"],
            "assumed_cost_per_kwp_inr": ev["cost_per_kwp_inr"],
            "eligible_subsidy_inr": subsidy.total_subsidy_inr,
            "net_investment_inr": ev["net_investment_inr"],
            "payback_period_years": proj["payback_period_years"],
            "irr_pct": proj["irr_pct"],
            "npv_inr": proj["npv_inr"],
            "discount_rate": proj["discount_rate"],
            "lcoe_inr_per_kwh": proj["lcoe_inr_per_kwh"],
            "projection_10_year": proj["projection_10_year"],
            "projection_25_year": proj["projection_25_year"],
            "yearly_cashflows": proj["yearly_cashflows"],
        },
        "environment": ev["environment"],
        "monthly_breakdown": monthly_combined,
        "scenario_assumptions": sc_params.model_dump(),
    }


def _candidate_sizes(max_allowed_kw: float, proposed_kw: float) -> list[float]:
    upper = max(1.0, min(max_allowed_kw, MAX_SIZING_KW))
    sizes: list[float] = []
    cap = 1.0
    while cap <= upper + 1e-9:
        sizes.append(round(cap, 2))
        cap += SIZING_STEP_KW
    if round(proposed_kw, 2) not in sizes:
        sizes.append(round(proposed_kw, 2))
    return sorted(set(sizes))


def _recommend(
    options: list[dict[str, Any]],
    cap_pct: float,
    sanctioned_load_kw: float,
    max_allowed_kw: float,
    limit_reason: str,
) -> tuple[float, str, str]:
    """Pick the size with the highest 25-year NPV that respects the OERC 90% generation cap."""
    pool = [o for o in options if o["capacity_kw"] <= max_allowed_kw + 1e-9] or options
    compliant = [o for o in pool if o["generation_to_consumption_pct"] <= cap_pct * 100.0 + 0.5]
    candidates = compliant or [min(pool, key=lambda o: o["capacity_kw"])]
    best = max(candidates, key=lambda o: (o["npv_inr"], -o["capacity_kw"]))
    cap = best["capacity_kw"]

    larger = [o for o in pool if o["capacity_kw"] > cap]
    if not larger:
        binding = limit_reason
    else:
        nxt = min(larger, key=lambda o: o["capacity_kw"])
        binding = "oerc_90pct_cap" if (nxt not in compliant and nxt["npv_inr"] > best["npv_inr"]) else "npv_optimum"

    reasons = {
        "npv_optimum": (
            f"{cap:g} kW gives the highest 25-year net benefit. A bigger system would make more surplus "
            "than you can use, and OERC lets unused credit lapse on 31 March."
        ),
        "oerc_90pct_cap": (
            f"{cap:g} kW is the largest size whose yearly generation stays within 90% of your consumption. "
            "Under OERC's net-metering order, generation above 90% of consumption is treated as free energy "
            "at the end of the financial year."
        ),
        "sanctioned_load": (
            f"{cap:g} kW is limited by your sanctioned load of {sanctioned_load_kw:g} kW. Net metering "
            "cannot exceed sanctioned load, so you would need a load enhancement to go bigger."
        ),
        "roof_area": f"{cap:g} kW is the most your shadow-free roof area can hold (about 100 sq ft per kW).",
        "single_phase": (
            f"{cap:g} kW is the usual ceiling for a single-phase connection in Odisha. "
            "A 3-phase connection would allow a larger system."
        ),
        "size_ceiling": f"{cap:g} kW is the largest size this calculator evaluates for a home.",
    }
    return cap, binding, reasons.get(binding, reasons["npv_optimum"])


def _ula_option(
    subsidy_cfg: PMSuryaGharConfig,
    category: str,
    sanctioned_load_kw: float,
    months: list[SettlementMonth],
    gen_source: _GenerationSource,
    consumption: list[float],
    tariff_plan: TariffPlan,
    nm_rules: NetMeteringRules,
    subsidy_1kw: SubsidyCalculation,
    assumptions: SolarAssumptionsConfig,
    apply_digital_rebate: bool,
    apply_ebill_rebate: bool,
    curves_1kw: dict[str, tuple[list[float], list[float]]] | None,
) -> dict[str, Any]:
    ula = subsidy_cfg.ula_option
    eligible = category == "domestic" and sanctioned_load_kw <= ula.eligible_max_sanctioned_load_kw + 1e-9
    base = {
        "name": ula.name,
        "eligible": eligible,
        "capacity_kw": ula.capacity_kw,
        "consumer_upfront_inr": ula.consumer_upfront_inr,
        "note": ula.note,
    }
    if not eligible or curves_1kw is None:
        base["reason"] = (
            f"Only for domestic connections with sanctioned load up to {ula.eligible_max_sanctioned_load_kw:g} kW."
            if not eligible
            else "Not evaluated."
        )
        return base
    gen, ratio = curves_1kw["expected"]
    energy = _energy_rows(months, gen, consumption, ratio)
    ev = _evaluate(
        ula.capacity_kw,
        "expected",
        energy,
        sanctioned_load_kw,
        tariff_plan,
        nm_rules,
        subsidy_1kw,
        assumptions,
        apply_digital_rebate,
        apply_ebill_rebate,
        upfront_override_inr=ula.consumer_upfront_inr,
    )
    base.update(
        {
            "annual_savings_inr": ev["billing"]["annual_savings_inr"],
            "payback_period_years": ev["projections"]["payback_period_years"],
            "npv_inr": ev["projections"]["npv_inr"],
            "reason": "Your connection qualifies for the DISCOM's ₹5,000 one-kilowatt scheme.",
        }
    )
    return base


def run_rooftop_solar_calculation(
    location: str,
    consumer_category: str,
    sanctioned_load_kw: float,
    phase: str,
    proposed_capacity_kw: float | None = None,
    monthly_consumption_kwh: float | None = None,
    monthly_bill_inr: float | None = None,
    tariff_code: str | None = None,
    available_roof_area_sqft: float | None = None,
    apply_digital_rebate: bool = False,
    apply_ebill_rebate: bool = False,
    models_dir: Path | None = None,
    today: date | None = None,
) -> dict[str, Any]:
    """Full OERC + PM Surya Ghar + Odisha top-up rooftop solar evaluation with size optimisation."""
    if monthly_consumption_kwh is None and monthly_bill_inr is None:
        raise ValueError("Provide either monthly_consumption_kwh or monthly_bill_inr.")

    tariff_cfg = load_tariff_config()
    subsidy_cfg = load_subsidy_config()
    assumptions = load_assumptions_config()
    nm_rules = tariff_cfg.net_metering_rules

    resolved_tariff_key, tariff_plan = resolve_tariff_plan(
        consumer_category=consumer_category,
        tariff_code=tariff_code,
        tariff_cfg=tariff_cfg,
    )
    category = tariff_plan.consumer_category
    loc_key = normalize_location(location)
    loc_meta = assumptions.location_meta.get(loc_key)

    if monthly_consumption_kwh is not None:
        avg_kwh = float(monthly_consumption_kwh)
        consumption_input_mode = "direct_kwh"
    else:
        assert monthly_bill_inr is not None
        avg_kwh = invert_bill_to_monthly_kwh(
            target_bill_inr=float(monthly_bill_inr),
            sanctioned_load_kw=sanctioned_load_kw,
            tariff_plan=tariff_plan,
            apply_digital_rebate=apply_digital_rebate,
            apply_ebill_rebate=apply_ebill_rebate,
        )
        consumption_input_mode = "inverted_from_oerc_bill"

    months = settlement_months(nm_rules.settlement_period_start_month, today=today)
    consumption = monthly_consumption_curve(avg_kwh, category, months, assumptions)

    roof_max_kw: float | None = None
    if available_roof_area_sqft is not None and available_roof_area_sqft > 0:
        roof_max_kw = round(available_roof_area_sqft / assumptions.roof_area_sqft_per_kwp, 2)

    limits: dict[str, float] = {
        "sanctioned_load": sanctioned_load_kw if nm_rules.capped_by_sanctioned_load else nm_rules.max_capacity_kw,
        "size_ceiling": MAX_SIZING_KW,
    }
    if roof_max_kw is not None:
        limits["roof_area"] = roof_max_kw
    if phase.strip().lower().startswith("1"):
        limits["single_phase"] = nm_rules.single_phase_typical_max_kw
    limit_reason = min(limits, key=lambda k: limits[k])
    max_allowed = max(limits[limit_reason], nm_rules.min_capacity_kw)
    candidates = _candidate_sizes(max_allowed, proposed_capacity_kw or nm_rules.min_capacity_kw)

    # Generation source: trained Pipeline B when available, else public baseline
    resolved_models_dir = models_dir or settings.resolve_path(settings.models_dir)
    gen_source: _GenerationSource
    ml_used = (resolved_models_dir / "simulation_pipeline.joblib").exists()
    if ml_used:
        gen_source = _MLGeneration(
            location=location,
            tariff=category,
            phase=phase,
            sanctioned_load_kw=sanctioned_load_kw,
            consumption=consumption,
            months=months,
            assumptions=assumptions,
            models_dir=resolved_models_dir,
            explain_capacity=round(proposed_capacity_kw, 2) if proposed_capacity_kw else -1.0,
        )
    else:
        gen_source = _BaselineGeneration(location, category, months, assumptions)

    all_caps = sorted(set(candidates) | {1.0})
    curves = gen_source.curves(all_caps)

    subsidy_cache: dict[float, SubsidyCalculation] = {}

    def subsidy_for(cap: float) -> SubsidyCalculation:
        if cap not in subsidy_cache:
            subsidy_cache[cap] = calculate_pm_surya_ghar_subsidy(category, cap, subsidy_cfg)
        return subsidy_cache[cap]

    # Sizing curve (expected scenario)
    sizing_options: list[dict[str, Any]] = []
    for cap in candidates:
        gen, ratio = curves[cap]["expected"]
        energy = _energy_rows(months, gen, consumption, ratio)
        ev = _evaluate(
            cap, "expected", energy, sanctioned_load_kw, tariff_plan, nm_rules, subsidy_for(cap),
            assumptions, apply_digital_rebate, apply_ebill_rebate,
        )
        a = ev["annual"]
        sizing_options.append(
            {
                "capacity_kw": cap,
                "installation_cost_inr": ev["install_cost_inr"],
                "subsidy_inr": subsidy_for(cap).total_subsidy_inr,
                "net_investment_inr": ev["net_investment_inr"],
                "annual_generation_kwh": round(a["generation"], 1),
                "generation_to_consumption_pct": round(100.0 * a["generation"] / a["consumption"], 1)
                if a["consumption"] > 0
                else 0.0,
                "annual_savings_inr": ev["billing"]["annual_savings_inr"],
                "avg_bill_after_inr": ev["billing"]["avg_monthly_bill_after_solar_inr"],
                "lapsed_credit_kwh": ev["billing"]["year_end_lapsed_credit_kwh"],
                "payback_period_years": ev["projections"]["payback_period_years"],
                "irr_pct": ev["projections"]["irr_pct"],
                "npv_inr": ev["projections"]["npv_inr"],
                "within_sanctioned_load": cap <= sanctioned_load_kw + 1e-9,
                "within_roof": roof_max_kw is None or cap <= roof_max_kw + 1e-9,
            }
        )

    recommended_kw, binding, rec_reason = _recommend(
        sizing_options,
        nm_rules.annual_generation_cap_pct_of_consumption,
        sanctioned_load_kw,
        max_allowed,
        limit_reason,
    )
    proposed = round(proposed_capacity_kw, 2) if proposed_capacity_kw else recommended_kw
    proposed_was_given = proposed_capacity_kw is not None
    for opt in sizing_options:
        opt["is_recommended"] = opt["capacity_kw"] == recommended_kw
        opt["is_proposed"] = opt["capacity_kw"] == proposed

    if isinstance(gen_source, _MLGeneration) and not gen_source.drivers:
        gen_source.explain_capacity = proposed
        gen_source.curves([proposed])

    # Regulatory and physical checks on the evaluated size (hard warnings)
    warnings: list[str] = []
    if proposed > nm_rules.max_capacity_kw:
        warnings.append(
            f"Proposed capacity ({proposed:g} kW) exceeds the OERC {nm_rules.max_capacity_kw:g} kW net-metering limit."
        )
    if nm_rules.capped_by_sanctioned_load and proposed > sanctioned_load_kw:
        warnings.append(
            f"Proposed capacity ({proposed:g} kW) exceeds your sanctioned load ({sanctioned_load_kw:g} kW). "
            "Net metering needs a load enhancement first."
        )
    if phase.strip().lower().startswith("1") and proposed > nm_rules.single_phase_typical_max_kw:
        warnings.append(
            f"Proposed capacity ({proposed:g} kW) is above the usual single-phase limit "
            f"({nm_rules.single_phase_typical_max_kw:g} kW); a 3-phase connection may be required."
        )
    if roof_max_kw is not None and proposed > roof_max_kw:
        warnings.append(
            f"Proposed capacity ({proposed:g} kW) needs more roof than you have "
            f"(about {roof_max_kw:g} kW fits at ~{assumptions.roof_area_sqft_per_kwp:.0f} sq ft/kW)."
        )

    # Full three-scenario evaluation at the proposed (or recommended) size
    subsidy = subsidy_for(proposed)
    scenarios_out: dict[str, Any] = {}
    for key in SCENARIO_KEYS:
        gen, ratio = curves[proposed][key]
        energy = _energy_rows(months, gen, consumption, ratio)
        ev = _evaluate(
            proposed, key, energy, sanctioned_load_kw, tariff_plan, nm_rules, subsidy,
            assumptions, apply_digital_rebate, apply_ebill_rebate,
        )
        scenarios_out[key] = _scenario_payload(key, energy, ev, subsidy, assumptions)

    notices: list[str] = []
    exp_tot = scenarios_out["expected"]["annual_totals"]
    cap_pct = nm_rules.annual_generation_cap_pct_of_consumption * 100.0
    if exp_tot["generation_to_consumption_pct"] and exp_tot["generation_to_consumption_pct"] > cap_pct + 0.5:
        notices.append(
            f"At {proposed:g} kW you would generate about {exp_tot['generation_to_consumption_pct']:.0f}% of your yearly "
            f"use. OERC treats generation above {cap_pct:.0f}% of consumption as free energy at year end."
        )
    if exp_tot["year_end_lapsed_credit_kwh"] > 1.0:
        notices.append(
            f"About {exp_tot['year_end_lapsed_credit_kwh']:,.0f} kWh of credit would lapse unpaid on 31 March."
        )
    if subsidy.eligible:
        end = date.fromisoformat(subsidy_cfg.scheme_end_date)
        notices.append(
            f"Subsidies apply only to systems installed under {subsidy_cfg.scheme_name} by "
            f"{end.day} {calendar.month_name[end.month]} {end.year}, the end of the current scheme period. "
            "An extension has been discussed but not notified."
        )

    ula = _ula_option(
        subsidy_cfg, category, sanctioned_load_kw, months, gen_source, consumption, tariff_plan,
        nm_rules, subsidy_for(1.0), assumptions, apply_digital_rebate, apply_ebill_rebate,
        curves.get(1.0),
    )

    model_card = load_model_card(resolved_models_dir) if ml_used else None
    shap_drivers = getattr(gen_source, "drivers", []) if ml_used else []
    data_provenance = None
    if ml_used:
        data_provenance = (model_card or {}).get("data_source") or getattr(gen_source, "data_source", "unknown")

    rec_opt = next(o for o in sizing_options if o["capacity_kw"] == recommended_kw)
    exp_m = scenarios_out["expected"]["monthly_averages"]
    exp_f = scenarios_out["expected"]["financials"]

    return {
        "inputs_resolved": {
            "location": location,
            "location_key": loc_key,
            "location_label": loc_meta.label if loc_meta else location,
            "discom": loc_meta.discom if loc_meta else None,
            "consumer_category": category,
            "tariff_plan_key": resolved_tariff_key,
            "tariff_display_name": tariff_plan.display_name,
            "sanctioned_load_kw": sanctioned_load_kw,
            "phase": phase,
            "proposed_capacity_kw": proposed,
            "proposed_capacity_given": proposed_was_given,
            "available_roof_area_sqft": available_roof_area_sqft,
            "roof_area_max_capacity_kw": roof_max_kw,
            "max_allowed_capacity_kw": round(max_allowed, 2),
            "recommended_capacity_kw": recommended_kw,
            "monthly_consumption_kwh": round(avg_kwh, 2),
            "consumption_input_mode": consumption_input_mode,
            "generation_source": gen_source.source_id,
            "settlement_period": settlement_period_label(months),
        },
        "recommendation": {
            "capacity_kw": recommended_kw,
            "binding_constraint": binding,
            "reason": rec_reason,
            "objective": f"Highest 25-year NPV at {assumptions.finance.discount_rate * 100:.0f}% discount rate, "
            f"subject to the OERC {cap_pct:.0f}% generation cap, sanctioned load and roof area",
            "expected": {
                "net_investment_inr": rec_opt["net_investment_inr"],
                "annual_savings_inr": rec_opt["annual_savings_inr"],
                "payback_period_years": rec_opt["payback_period_years"],
                "npv_inr": rec_opt["npv_inr"],
                "generation_to_consumption_pct": rec_opt["generation_to_consumption_pct"],
            },
        },
        "sizing_options": sizing_options,
        "headline": {
            "capacity_kw": proposed,
            "bill_before_inr": exp_m["bill_before_solar_inr"],
            "bill_after_inr": exp_m["bill_after_solar_inr"],
            "monthly_savings_inr": exp_m["monthly_savings_inr"],
            "net_investment_inr": exp_f["net_investment_inr"],
            "payback_period_years": exp_f["payback_period_years"],
            "npv_inr": exp_f["npv_inr"],
            "profit_25y_inr": exp_f["projection_25_year"]["cumulative_net_profit_inr"],
            "co2_avoided_tonnes_25y": scenarios_out["expected"]["environment"]["co2_avoided_tonnes_25y"],
        },
        "subsidy": {
            "eligible": subsidy.eligible,
            "scheme_name": subsidy.scheme_name,
            "eligibility_reason": subsidy.eligibility_reason,
            "central_cfa_inr": subsidy.central_cfa_inr,
            "state_subsidy_inr": subsidy.state_subsidy_inr,
            "state_programme_name": subsidy.state_programme_name,
            "total_subsidy_inr": subsidy.total_subsidy_inr,
            "scheme_end_date": subsidy.scheme_end_date,
            "breakdown": subsidy.breakdown,
        },
        "ula_option": ula,
        "scenarios": scenarios_out,
        "warnings": warnings,
        "notices": notices,
        "shap_drivers": shap_drivers,
        "model_info": {
            "generation_source": gen_source.source_id,
            "generation_source_label": gen_source.label,
            "ml_model_used": ml_used,
            "training_data_source": data_provenance,
            "is_synthetic_training_data": data_provenance == "synthetic",
            "model_names": getattr(gen_source, "model_names", {}),
            "shap_target": getattr(gen_source, "drivers_target", None),
            "model_card": model_card,
        },
        "verified_rules": {
            "tariff_config_version": tariff_cfg.version,
            "tariff_effective_from": tariff_cfg.effective_from,
            "tariff_sources": tariff_cfg.sources,
            "subsidy_config_version": subsidy_cfg.version,
            "subsidy_sources": subsidy_cfg.sources,
            "technical_feasibility_study_waived": proposed <= nm_rules.technical_feasibility_waiver_up_to_kw,
            "settlement_period_start_month": nm_rules.settlement_period_start_month,
            "annual_generation_cap_pct": cap_pct,
            "year_end_surplus_compensation_inr_per_kwh": nm_rules.year_end_surplus_compensation_inr_per_kwh,
        },
        "assumptions": {
            "assumptions_config_version": assumptions.version,
            "note": assumptions.note,
            "sources": assumptions.sources,
            "roof_area_sqft_per_kwp": assumptions.roof_area_sqft_per_kwp,
            "generation_source": gen_source.source_id,
            "yield_source": yield_source_label(),
            "discount_rate": assumptions.finance.discount_rate,
            "grid_emission_factor_kg_per_kwh": assumptions.finance.grid_emission_factor_kg_per_kwh,
        },
    }
