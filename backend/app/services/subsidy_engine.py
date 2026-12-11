from __future__ import annotations

from dataclasses import dataclass

from app.services.config_loader import (
    CFASlabs,
    PMSuryaGharConfig,
    ScenarioParams,
    SolarAssumptionsConfig,
)


@dataclass(frozen=True)
class SubsidyCalculation:
    eligible: bool
    scheme_name: str
    eligibility_reason: str
    central_cfa_inr: float
    state_subsidy_inr: float
    total_subsidy_inr: float
    breakdown: dict[str, float]
    state_programme_name: str = ""
    scheme_end_date: str = ""


def _tiered_amount(capacity_kw: float, slabs: CFASlabs) -> tuple[float, float, float]:
    """Return (tier1_inr, tier2_inr, capped_total_inr) for a two-tier per-kW subsidy."""
    cap = max(0.0, float(capacity_kw))
    tier1_kw = min(cap, slabs.tier1_max_kw)
    tier2_kw = max(0.0, min(cap, slabs.tier2_max_kw) - slabs.tier1_max_kw)
    tier1_inr = tier1_kw * slabs.tier1_rate_inr_per_kw
    tier2_inr = tier2_kw * slabs.tier2_rate_inr_per_kw
    return tier1_inr, tier2_inr, min(slabs.max_subsidy_inr, tier1_inr + tier2_inr)


def calculate_pm_surya_ghar_subsidy(
    resolved_consumer_category: str,
    proposed_capacity_kw: float,
    subsidy_cfg: PMSuryaGharConfig,
) -> SubsidyCalculation:
    """Central CFA (PM Surya Ghar) plus Odisha state top-up (OASBY), residential only."""
    cat = resolved_consumer_category.strip().lower()
    cap = max(0.0, float(proposed_capacity_kw))
    zero_breakdown = {
        "central_tier1_inr": 0.0,
        "central_tier2_inr": 0.0,
        "central_cap_inr": subsidy_cfg.cfa_slabs.max_subsidy_inr,
        "state_tier1_inr": 0.0,
        "state_tier2_inr": 0.0,
        "state_cap_inr": subsidy_cfg.state_slabs.max_subsidy_inr,
    }

    if cat not in {c.lower() for c in subsidy_cfg.eligible_consumer_categories}:
        return SubsidyCalculation(
            eligible=False,
            scheme_name=subsidy_cfg.scheme_name,
            eligibility_reason=(
                f"'{resolved_consumer_category}' connections are not eligible. {subsidy_cfg.scheme_name} "
                "and the Odisha state top-up cover residential (domestic) connections only."
            ),
            central_cfa_inr=0.0,
            state_subsidy_inr=0.0,
            total_subsidy_inr=0.0,
            breakdown=zero_breakdown,
            state_programme_name=subsidy_cfg.state_slabs.programme_name,
            scheme_end_date=subsidy_cfg.scheme_end_date,
        )

    if cap <= 0.0:
        return SubsidyCalculation(
            eligible=False,
            scheme_name=subsidy_cfg.scheme_name,
            eligibility_reason="Proposed capacity must be positive to qualify for subsidy.",
            central_cfa_inr=0.0,
            state_subsidy_inr=0.0,
            total_subsidy_inr=0.0,
            breakdown=zero_breakdown,
            state_programme_name=subsidy_cfg.state_slabs.programme_name,
            scheme_end_date=subsidy_cfg.scheme_end_date,
        )

    c1, c2, central = _tiered_amount(cap, subsidy_cfg.cfa_slabs)
    s1, s2, state = _tiered_amount(cap, subsidy_cfg.state_slabs)
    cfa = subsidy_cfg.cfa_slabs
    st = subsidy_cfg.state_slabs

    reason = (
        f"Eligible residential connection. Central: ₹{cfa.tier1_rate_inr_per_kw:,.0f}/kW up to "
        f"{cfa.tier1_max_kw:g} kW + ₹{cfa.tier2_rate_inr_per_kw:,.0f} for the next kW (max ₹{cfa.max_subsidy_inr:,.0f}). "
        f"Odisha: ₹{st.tier1_rate_inr_per_kw:,.0f}/kW up to {st.tier1_max_kw:g} kW + "
        f"₹{st.tier2_rate_inr_per_kw:,.0f} for the next kW (max ₹{st.max_subsidy_inr:,.0f})."
    )
    return SubsidyCalculation(
        eligible=True,
        scheme_name=subsidy_cfg.scheme_name,
        eligibility_reason=reason,
        central_cfa_inr=round(central, 2),
        state_subsidy_inr=round(state, 2),
        total_subsidy_inr=round(central + state, 2),
        breakdown={
            "central_tier1_inr": round(c1, 2),
            "central_tier2_inr": round(c2, 2),
            "central_cap_inr": round(cfa.max_subsidy_inr, 2),
            "state_tier1_inr": round(s1, 2),
            "state_tier2_inr": round(s2, 2),
            "state_cap_inr": round(st.max_subsidy_inr, 2),
        },
        state_programme_name=st.programme_name,
        scheme_end_date=subsidy_cfg.scheme_end_date,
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
