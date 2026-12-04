from __future__ import annotations

from dataclasses import dataclass

from app.services.config_loader import PMSuryaGharConfig, ScenarioParams, SolarAssumptionsConfig


@dataclass(frozen=True)
class SubsidyCalculation:
    eligible: bool
    scheme_name: str
    eligibility_reason: str
    central_cfa_inr: float
    state_subsidy_inr: float
    total_subsidy_inr: float
    breakdown: dict[str, float]


def calculate_pm_surya_ghar_subsidy(
    resolved_consumer_category: str,
    proposed_capacity_kw: float,
    subsidy_cfg: PMSuryaGharConfig,
) -> SubsidyCalculation:
    """Compute exact PM Surya Ghar CFA subsidy without inventing eligibility."""
    cat = resolved_consumer_category.strip().lower()
    cap = max(0.0, float(proposed_capacity_kw))

    if cat not in {c.lower() for c in subsidy_cfg.eligible_consumer_categories}:
        return SubsidyCalculation(
            eligible=False,
            scheme_name=subsidy_cfg.scheme_name,
            eligibility_reason=(
                f"Consumer category '{resolved_consumer_category}' is ineligible under "
                f"{subsidy_cfg.scheme_name} (residential/domestic connections only)."
            ),
            central_cfa_inr=0.0,
            state_subsidy_inr=0.0,
            total_subsidy_inr=0.0,
            breakdown={"tier1_inr": 0.0, "tier2_inr": 0.0, "cap_inr": 0.0},
        )

    if cap <= 0.0:
        return SubsidyCalculation(
            eligible=False,
            scheme_name=subsidy_cfg.scheme_name,
            eligibility_reason="Proposed capacity must be positive to qualify for CFA.",
            central_cfa_inr=0.0,
            state_subsidy_inr=0.0,
            total_subsidy_inr=0.0,
            breakdown={"tier1_inr": 0.0, "tier2_inr": 0.0, "cap_inr": subsidy_cfg.cfa_slabs.max_subsidy_inr},
        )

    slabs = subsidy_cfg.cfa_slabs
    tier1_kw = min(cap, slabs.tier1_max_kw)
    tier2_kw = max(0.0, min(cap, slabs.tier2_max_kw) - slabs.tier1_max_kw)

    tier1_inr = tier1_kw * slabs.tier1_rate_inr_per_kw
    tier2_inr = tier2_kw * slabs.tier2_rate_inr_per_kw
    central_cfa = min(slabs.max_subsidy_inr, tier1_inr + tier2_inr)
    state_sub = subsidy_cfg.state_additional_subsidy_inr
    total_sub = central_cfa + state_sub

    reason = (
        f"Eligible residential connection: ₹{slabs.tier1_rate_inr_per_kw:,.0f}/kW up to {slabs.tier1_max_kw:g} kW "
        f"+ ₹{slabs.tier2_rate_inr_per_kw:,.0f}/kW up to {slabs.tier2_max_kw:g} kW, "
        f"capped at ₹{slabs.max_subsidy_inr:,.0f}."
    )
    return SubsidyCalculation(
        eligible=True,
        scheme_name=subsidy_cfg.scheme_name,
        eligibility_reason=reason,
        central_cfa_inr=round(central_cfa, 2),
        state_subsidy_inr=round(state_sub, 2),
        total_subsidy_inr=round(total_sub, 2),
        breakdown={
            "tier1_inr": round(tier1_inr, 2),
            "tier2_inr": round(tier2_inr, 2),
            "cap_inr": round(slabs.max_subsidy_inr, 2),
        },
    )


def estimate_installation_cost_inr(
    proposed_capacity_kw: float,
    scenario: ScenarioParams,
    assumptions: SolarAssumptionsConfig,
) -> tuple[float, float]:
    """Estimate pre-subsidy turnkey installation cost (INR) and cost/kWp assumption."""
    cap = max(0.0, float(proposed_capacity_kw))
    rates = assumptions.turnkey_cost_per_kwp_inr

    if cap <= 2.0:
        base_rate = rates["up_to_2kw"]
    elif cap <= 3.0:
        base_rate = rates["2_to_3kw"]
    elif cap <= 5.0:
        base_rate = rates["3_to_5kw"]
    else:
        base_rate = rates["above_5kw"]

    adjusted_rate = base_rate * scenario.cost_multiplier
    return round(cap * adjusted_rate, 2), round(adjusted_rate, 2)
