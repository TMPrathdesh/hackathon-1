from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel

from app.core.config import settings


class TariffSlab(BaseModel):
    min_kwh: float
    max_kwh: float | None
    rate_inr_per_kwh: float


class TariffPlan(BaseModel):
    display_name: str
    consumer_category: str
    fixed_charge_per_kw_month_inr: float
    electricity_duty_rate: float
    digital_payment_rebate_rate: float
    ebill_rebate_inr: float
    slabs: list[TariffSlab]


class NetMeteringRules(BaseModel):
    max_capacity_kw: float
    capped_by_sanctioned_load: bool
    technical_feasibility_waiver_up_to_kw: float
    single_phase_typical_max_kw: float
    surplus_carry_forward_within_year: bool
    year_end_surplus_lapses: bool


class OdishaTariffConfig(BaseModel):
    version: str
    effective_from: str
    jurisdiction: str
    sources: list[str]
    net_metering_rules: NetMeteringRules
    tariffs: dict[str, TariffPlan]


class CFASlabs(BaseModel):
    tier1_max_kw: float
    tier1_rate_inr_per_kw: float
    tier2_max_kw: float
    tier2_rate_inr_per_kw: float
    max_subsidy_inr: float


class SizingGuideRule(BaseModel):
    min_kwh: float
    max_kwh: float | None
    recommended_range_kw: tuple[float, float]


class PMSuryaGharConfig(BaseModel):
    version: str
    scheme_name: str
    sources: list[str]
    eligible_consumer_categories: list[str]
    state_additional_subsidy_inr: float
    cfa_slabs: CFASlabs
    mnre_consumption_sizing_guide: list[SizingGuideRule]


class ScenarioParams(BaseModel):
    label: str
    yield_multiplier: float
    self_consumption_multiplier: float
    cost_multiplier: float
    annual_degradation_rate: float
    annual_tariff_escalation_rate: float
    annual_om_per_kwp_inr: float
    inverter_replacement_year: int
    inverter_replacement_per_kwp_inr: float


class SolarAssumptionsConfig(BaseModel):
    version: str
    note: str
    sources: list[str]
    roof_area_sqft_per_kwp: float
    baseline_annual_yield_kwh_per_kwp: float
    monthly_yield_weights: dict[str, float]
    location_yield_multipliers: dict[str, float]
    default_self_consumption_ratio: dict[str, float]
    turnkey_cost_per_kwp_inr: dict[str, float]
    scenarios: dict[str, ScenarioParams]


def _public_dir() -> Path:
    return settings.resolve_path(settings.public_data_dir)


@lru_cache(maxsize=1)
def load_tariff_config() -> OdishaTariffConfig:
    path = _public_dir() / "odisha_tariffs_v2025_26.json"
    return OdishaTariffConfig.model_validate(json.loads(path.read_text(encoding="utf-8")))


@lru_cache(maxsize=1)
def load_subsidy_config() -> PMSuryaGharConfig:
    path = _public_dir() / "pm_surya_ghar_v2025.json"
    return PMSuryaGharConfig.model_validate(json.loads(path.read_text(encoding="utf-8")))


@lru_cache(maxsize=1)
def load_assumptions_config() -> SolarAssumptionsConfig:
    path = _public_dir() / "solar_assumptions_v1.json"
    return SolarAssumptionsConfig.model_validate(json.loads(path.read_text(encoding="utf-8")))


def resolve_tariff_plan(
    consumer_category: str,
    tariff_code: str | None,
    tariff_cfg: OdishaTariffConfig,
) -> tuple[str, TariffPlan]:
    """Deterministically resolve consumer category + tariff selection to an OERC tariff plan."""
    candidates = [t.strip().lower() for t in (tariff_code, consumer_category) if t and t.strip()]

    alias_map = {
        "domestic": "domestic_lt",
        "domestic_lt": "domestic_lt",
        "lt_domestic": "domestic_lt",
        "residential": "domestic_lt",
        "household": "domestic_lt",
        "commercial": "general_purpose_lt",
        "general_purpose": "general_purpose_lt",
        "general_purpose_lt": "general_purpose_lt",
        "gp": "general_purpose_lt",
        "gp_lt": "general_purpose_lt",
        "non_domestic": "general_purpose_lt",
    }

    for cand in candidates:
        norm = cand.replace("-", "_").replace(" ", "_")
        if norm in tariff_cfg.tariffs:
            return norm, tariff_cfg.tariffs[norm]
        if norm in alias_map and alias_map[norm] in tariff_cfg.tariffs:
            key = alias_map[norm]
            return key, tariff_cfg.tariffs[key]

    supported = ", ".join(sorted(tariff_cfg.tariffs.keys()))
    raise ValueError(
        f"Unsupported consumer_category/tariff ({consumer_category!r}, {tariff_code!r}). "
        f"Supported plans: {supported}"
    )
