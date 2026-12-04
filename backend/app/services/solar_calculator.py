from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.services.config_loader import (
    SolarAssumptionsConfig,
    load_assumptions_config,
    load_subsidy_config,
    load_tariff_config,
    resolve_tariff_plan,
)
from app.services.financial_engine import build_financial_projections
from app.services.subsidy_engine import (
    calculate_pm_surya_ghar_subsidy,
    estimate_installation_cost_inr,
)
from app.services.tariff_engine import (
    invert_bill_to_monthly_kwh,
    simulate_annual_net_metering_bills,
)
from ml.predict import simulate_prospective_solar

logger = logging.getLogger("app.services.solar_calculator")


def _recommend_capacity_kw(
    monthly_consumption_kwh: float,
    sanctioned_load_kw: float,
    available_roof_area_sqft: float | None,
    assumptions: SolarAssumptionsConfig,
) -> float:
    """Recommend a practical system size bounded by demand, sanctioned load, and roof area."""
    avg_monthly_yield_per_kwp = assumptions.baseline_annual_yield_kwh_per_kwp / 12.0
    demand_based_kw = monthly_consumption_kwh / max(avg_monthly_yield_per_kwp, 1.0)
    max_allowed = sanctioned_load_kw
    if available_roof_area_sqft is not None and available_roof_area_sqft > 0:
        max_allowed = min(max_allowed, available_roof_area_sqft / assumptions.roof_area_sqft_per_kwp)

    rec = min(demand_based_kw, max_allowed)
    # Round to nearest 0.5 kW with a 1.0 kW floor if max_allowed allows
    rec_step = round(rec * 2.0) / 2.0
    if max_allowed >= 1.0:
        rec_step = max(1.0, rec_step)
    return round(min(rec_step, max_allowed), 2)


def _baseline_monthly_energy_curve(
    location: str,
    consumer_category: str,
    monthly_consumption_kwh: float,
    proposed_capacity_kw: float,
    scenario_key: str,
    assumptions: SolarAssumptionsConfig,
) -> list[dict[str, float]]:
    """Fallback public-irradiance baseline energy curve when ML model is not trained yet."""
    sc = assumptions.scenarios[scenario_key]
    loc_mult = assumptions.location_yield_multipliers.get(location.strip().lower(), 1.0)
    base_annual = assumptions.baseline_annual_yield_kwh_per_kwp * loc_mult * sc.yield_multiplier

    base_sc_ratio = assumptions.default_self_consumption_ratio.get(consumer_category, 0.42)
    sc_ratio = min(0.95, max(0.10, base_sc_ratio * sc.self_consumption_multiplier))

    rows: list[dict[str, float]] = []
    for month_idx in range(1, 13):
        weight = assumptions.monthly_yield_weights[str(month_idx)]
        gen_kwh = proposed_capacity_kw * base_annual * weight
        self_cons = min(gen_kwh * sc_ratio, gen_kwh, monthly_consumption_kwh)
        export_kwh = max(0.0, gen_kwh - self_cons)
        import_kwh = max(0.0, monthly_consumption_kwh - self_cons)
        rows.append(
            {
                "bill_month": f"2026-{month_idx:02d}",
                "solar_generation_kwh": round(gen_kwh, 2),
                "gross_consumption_kwh": round(monthly_consumption_kwh, 2),
                "self_consumption_kwh": round(self_cons, 2),
                "import_units_kwh": round(import_kwh, 2),
                "export_units_kwh": round(export_kwh, 2),
            }
        )
    return rows


def _ml_monthly_energy_curve(
    ml_sim: dict[str, Any],
    scenario_key: str,
    assumptions: SolarAssumptionsConfig,
) -> list[dict[str, float]]:
    """Adapt trained Pipeline B simulation outputs into conservative/expected/optimistic curves."""
    sc = assumptions.scenarios[scenario_key]
    rows: list[dict[str, float]] = []
    for m in ml_sim["monthly"]:
        if scenario_key == "conservative":
            gen_kwh = float(m["solar_generation_p10_kwh"])
        elif scenario_key == "optimistic":
            gen_kwh = float(m["solar_generation_p90_kwh"])
        else:
            gen_kwh = float(m["solar_generation_kwh"])

        gross_kwh = float(m["gross_consumption_kwh"])
        base_ratio = float(m["self_consumption_ratio"])
        adj_ratio = min(0.95, max(0.05, base_ratio * sc.self_consumption_multiplier))
        self_cons = min(gen_kwh * adj_ratio, gen_kwh, gross_kwh)
        export_kwh = max(0.0, gen_kwh - self_cons)
        import_kwh = max(0.0, gross_kwh - self_cons)
        rows.append(
            {
                "bill_month": m["bill_month"],
                "solar_generation_kwh": round(gen_kwh, 2),
                "gross_consumption_kwh": round(gross_kwh, 2),
                "self_consumption_kwh": round(self_cons, 2),
                "import_units_kwh": round(import_kwh, 2),
                "export_units_kwh": round(export_kwh, 2),
            }
        )
    return rows


def run_rooftop_solar_calculation(
    location: str,
    consumer_category: str,
    sanctioned_load_kw: float,
    phase: str,
    proposed_capacity_kw: float,
    monthly_consumption_kwh: float | None = None,
    monthly_bill_inr: float | None = None,
    tariff_code: str | None = None,
    available_roof_area_sqft: float | None = None,
    apply_digital_rebate: bool = False,
    apply_ebill_rebate: bool = False,
    models_dir: Path | None = None,
) -> dict[str, Any]:
    """Execute complete deterministic OERC + PM Surya Ghar rooftop solar evaluation."""
    if monthly_consumption_kwh is None and monthly_bill_inr is None:
        raise ValueError("Provide either monthly_consumption_kwh or monthly_bill_inr.")

    tariff_cfg = load_tariff_config()
    subsidy_cfg = load_subsidy_config()
    assumptions = load_assumptions_config()

    resolved_tariff_key, tariff_plan = resolve_tariff_plan(
        consumer_category=consumer_category,
        tariff_code=tariff_code,
        tariff_cfg=tariff_cfg,
    )

    if monthly_consumption_kwh is not None:
        resolved_kwh = float(monthly_consumption_kwh)
        consumption_input_mode = "direct_kwh"
    else:
        assert monthly_bill_inr is not None
        resolved_kwh = invert_bill_to_monthly_kwh(
            target_bill_inr=float(monthly_bill_inr),
            sanctioned_load_kw=sanctioned_load_kw,
            tariff_plan=tariff_plan,
            apply_digital_rebate=apply_digital_rebate,
            apply_ebill_rebate=apply_ebill_rebate,
        )
        consumption_input_mode = "inverted_from_oerc_bill"

    # Regulatory & physical checks
    warnings: list[str] = []
    nm_rules = tariff_cfg.net_metering_rules
    if proposed_capacity_kw > nm_rules.max_capacity_kw:
        warnings.append(
            f"Proposed capacity ({proposed_capacity_kw} kW) exceeds OERC {nm_rules.max_capacity_kw} kW net-metering limit."
        )
    if nm_rules.capped_by_sanctioned_load and proposed_capacity_kw > sanctioned_load_kw:
        warnings.append(
            f"Proposed capacity ({proposed_capacity_kw} kW) exceeds sanctioned load ({sanctioned_load_kw} kW). "
            "OERC net-metering rules require sanctioned load enhancement before/with solar approval."
        )
    if phase.strip().lower().startswith("1") and proposed_capacity_kw > nm_rules.single_phase_typical_max_kw:
        warnings.append(
            f"Proposed capacity ({proposed_capacity_kw} kW) exceeds typical Odisha 1-Phase limit "
            f"({nm_rules.single_phase_typical_max_kw} kW); 3-Phase upgrade may be required."
        )

    roof_max_kw = None
    if available_roof_area_sqft is not None and available_roof_area_sqft > 0:
        roof_max_kw = round(available_roof_area_sqft / assumptions.roof_area_sqft_per_kwp, 2)
        if proposed_capacity_kw > roof_max_kw:
            warnings.append(
                f"Proposed capacity ({proposed_capacity_kw} kW) exceeds estimated roof limit "
                f"({roof_max_kw} kW at ~{assumptions.roof_area_sqft_per_kwp:.0f} sq ft/kWp)."
            )

    recommended_kw = _recommend_capacity_kw(
        monthly_consumption_kwh=resolved_kwh,
        sanctioned_load_kw=sanctioned_load_kw,
        available_roof_area_sqft=available_roof_area_sqft,
        assumptions=assumptions,
    )

    # Check if trained ML Pipeline B is available
    resolved_models_dir = models_dir or settings.resolve_path(settings.models_dir)
    sim_artifact = resolved_models_dir / "simulation_pipeline.joblib"
    ml_sim: dict[str, Any] | None = None
    shap_drivers: list[dict[str, Any]] = []
    if sim_artifact.exists():
        ml_sim = simulate_prospective_solar(
            location=location,
            tariff=tariff_plan.display_name,
            phase=phase,
            sanctioned_load_kw=sanctioned_load_kw,
            pre_solar_monthly_kwh=resolved_kwh,
            proposed_capacity_kw=proposed_capacity_kw,
            models_dir=resolved_models_dir,
            include_explanations=True,
        )
        generation_source = "trained_ml_simulation_pipeline"
        shap_drivers = ml_sim["monthly"][0].get("generation_drivers", [])
    else:
        generation_source = "public_irradiance_baseline_assumption"
        logger.info("Trained ML simulation artifact not found at %s; using public baseline.", sim_artifact)

    # Deterministic PM Surya Ghar subsidy (independent of cost scenario)
    subsidy = calculate_pm_surya_ghar_subsidy(
        resolved_consumer_category=tariff_plan.consumer_category,
        proposed_capacity_kw=proposed_capacity_kw,
        subsidy_cfg=subsidy_cfg,
    )

    scenarios_out: dict[str, Any] = {}
    for scenario_key in ("conservative", "expected", "optimistic"):
        sc_params = assumptions.scenarios[scenario_key]
        monthly_energy = (
            _ml_monthly_energy_curve(ml_sim, scenario_key, assumptions)
            if ml_sim is not None
            else _baseline_monthly_energy_curve(
                location=location,
                consumer_category=tariff_plan.consumer_category,
                monthly_consumption_kwh=resolved_kwh,
                proposed_capacity_kw=proposed_capacity_kw,
                scenario_key=scenario_key,
                assumptions=assumptions,
            )
        )

        billing = simulate_annual_net_metering_bills(
            monthly_gross_consumption_kwh=[r["gross_consumption_kwh"] for r in monthly_energy],
            monthly_import_kwh=[r["import_units_kwh"] for r in monthly_energy],
            monthly_export_kwh=[r["export_units_kwh"] for r in monthly_energy],
            sanctioned_load_kw=sanctioned_load_kw,
            tariff_plan=tariff_plan,
            net_metering_rules=nm_rules,
            apply_digital_rebate=apply_digital_rebate,
            apply_ebill_rebate=apply_ebill_rebate,
        )

        install_cost_inr, cost_per_kwp_inr = estimate_installation_cost_inr(
            proposed_capacity_kw=proposed_capacity_kw,
            scenario=sc_params,
            assumptions=assumptions,
        )
        net_investment_inr = max(0.0, round(install_cost_inr - subsidy.total_subsidy_inr, 2))
        annual_gen_kwh = sum(r["solar_generation_kwh"] for r in monthly_energy)
        annual_self_cons_kwh = sum(r["self_consumption_kwh"] for r in monthly_energy)
        annual_import_kwh = sum(r["import_units_kwh"] for r in monthly_energy)
        annual_export_kwh = sum(r["export_units_kwh"] for r in monthly_energy)

        projections = build_financial_projections(
            year1_annual_savings_inr=billing["annual_savings_inr"],
            year1_generation_kwh=annual_gen_kwh,
            proposed_capacity_kw=proposed_capacity_kw,
            net_investment_inr=net_investment_inr,
            scenario=sc_params,
        )

        monthly_combined = []
        for e_row, b_row in zip(monthly_energy, billing["monthly_bills"]):
            monthly_combined.append({**e_row, **b_row})

        scenarios_out[scenario_key] = {
            "label": sc_params.label,
            "monthly_averages": {
                "solar_generation_kwh": round(annual_gen_kwh / 12.0, 2),
                "self_consumption_kwh": round(annual_self_cons_kwh / 12.0, 2),
                "grid_import_kwh": round(annual_import_kwh / 12.0, 2),
                "grid_export_kwh": round(annual_export_kwh / 12.0, 2),
                "bill_before_solar_inr": billing["avg_monthly_bill_before_solar_inr"],
                "bill_after_solar_inr": billing["avg_monthly_bill_after_solar_inr"],
                "monthly_savings_inr": billing["avg_monthly_savings_inr"],
            },
            "annual_totals": {
                "solar_generation_kwh": round(annual_gen_kwh, 2),
                "self_consumption_kwh": round(annual_self_cons_kwh, 2),
                "grid_import_kwh": round(annual_import_kwh, 2),
                "grid_export_kwh": round(annual_export_kwh, 2),
                "bill_before_solar_inr": billing["annual_bill_before_solar_inr"],
                "bill_after_solar_inr": billing["annual_bill_after_solar_inr"],
                "annual_savings_inr": billing["annual_savings_inr"],
                "year_end_lapsed_credit_kwh": billing["year_end_lapsed_credit_kwh"],
            },
            "financials": {
                "installation_cost_inr": install_cost_inr,
                "assumed_cost_per_kwp_inr": cost_per_kwp_inr,
                "eligible_subsidy_inr": subsidy.total_subsidy_inr,
                "net_investment_inr": net_investment_inr,
                "payback_period_years": projections["payback_period_years"],
                "irr_pct": projections["irr_pct"],
                "lcoe_inr_per_kwh": projections["lcoe_inr_per_kwh"],
                "projection_10_year": projections["projection_10_year"],
                "projection_25_year": projections["projection_25_year"],
                "yearly_cashflows": projections["yearly_cashflows"],
            },
            "monthly_breakdown": monthly_combined,
            "scenario_assumptions": sc_params.model_dump(),
        }

    return {
        "inputs_resolved": {
            "location": location,
            "consumer_category": tariff_plan.consumer_category,
            "tariff_plan_key": resolved_tariff_key,
            "tariff_display_name": tariff_plan.display_name,
            "sanctioned_load_kw": sanctioned_load_kw,
            "phase": phase,
            "proposed_capacity_kw": proposed_capacity_kw,
            "available_roof_area_sqft": available_roof_area_sqft,
            "roof_area_max_capacity_kw": roof_max_kw,
            "recommended_capacity_kw": recommended_kw,
            "monthly_consumption_kwh": round(resolved_kwh, 2),
            "consumption_input_mode": consumption_input_mode,
            "generation_source": generation_source,
        },
        "subsidy": {
            "eligible": subsidy.eligible,
            "scheme_name": subsidy.scheme_name,
            "eligibility_reason": subsidy.eligibility_reason,
            "central_cfa_inr": subsidy.central_cfa_inr,
            "state_subsidy_inr": subsidy.state_subsidy_inr,
            "total_subsidy_inr": subsidy.total_subsidy_inr,
            "breakdown": subsidy.breakdown,
        },
        "scenarios": scenarios_out,
        "warnings": warnings,
        "shap_drivers": shap_drivers,
        "verified_rules": {
            "tariff_config_version": tariff_cfg.version,
            "tariff_effective_from": tariff_cfg.effective_from,
            "tariff_sources": tariff_cfg.sources,
            "subsidy_config_version": subsidy_cfg.version,
            "subsidy_sources": subsidy_cfg.sources,
            "technical_feasibility_study_waived": proposed_capacity_kw <= nm_rules.technical_feasibility_waiver_up_to_kw,
        },
        "assumptions": {
            "assumptions_config_version": assumptions.version,
            "note": assumptions.note,
            "sources": assumptions.sources,
            "roof_area_sqft_per_kwp": assumptions.roof_area_sqft_per_kwp,
            "generation_source": generation_source,
        },
    }
