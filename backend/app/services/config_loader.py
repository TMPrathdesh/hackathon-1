from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, Field

from app.core.config import settings

TARIFF_FILE = "odisha_tariffs_v2026_27.json"
SUBSIDY_FILE = "pm_surya_ghar_v2026.json"
ASSUMPTIONS_FILE = "solar_assumptions_v2.json"
PVGIS_FILE = "pvgis_monthly_yield.json"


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
    min_capacity_kw: float = 1.0
    capped_by_sanctioned_load: bool
    technical_feasibility_waiver_up_to_kw: float
    single_phase_typical_max_kw: float
    settlement_period_start_month: int = 4
    surplus_carry_forward_within_year: bool
    year_end_surplus_lapses: bool
    year_end_surplus_compensation_inr_per_kwh: float = 0.0
    annual_generation_cap_pct_of_consumption: float = 0.9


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


class StateSlabs(CFASlabs):
    programme_name: str


class ULAOption(BaseModel):
    name: str
    capacity_kw: float
    consumer_upfront_inr: float
    eligible_max_sanctioned_load_kw: float
    note: str


class SizingGuideRule(BaseModel):
    min_kwh: float
    max_kwh: float | None
    recommended_range_kw: tuple[float, float]


class PMSuryaGharConfig(BaseModel):
    version: str
    scheme_name: str
    scheme_end_date: str
    scheme_end_note: str
    sources: list[str]
    eligible_consumer_categories: list[str]
    cfa_slabs: CFASlabs
    state_slabs: StateSlabs
    ula_option: ULAOption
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


class LocationMeta(BaseModel):
    label: str
    discom: str
    lat: float
    lon: float


class FinanceAssumptions(BaseModel):
    discount_rate: float = 0.08
    om_cost_escalation_rate: float = 0.03
    grid_emission_factor_kg_per_kwh: float = 0.71
    grid_emission_factor_source: str = ""


class SolarAssumptionsConfig(BaseModel):
    version: str
    note: str
    sources: list[str]
    roof_area_sqft_per_kwp: float
    baseline_annual_yield_kwh_per_kwp: float
    monthly_yield_weights: dict[str, float]
    location_yield_multipliers: dict[str, float]
    location_meta: dict[str, LocationMeta] = Field(default_factory=dict)
    monthly_consumption_profile: dict[str, dict[str, float]] = Field(default_factory=dict)
    default_self_consumption_ratio: dict[str, float]
    turnkey_cost_per_kwp_inr: dict[str, float]
    finance: FinanceAssumptions = Field(default_factory=FinanceAssumptions)
    scenarios: dict[str, ScenarioParams]


class PVGISYields(BaseModel):
    source: str
    fetched_at: str
    system_loss_pct: float
    tilt_deg: float
    locations: dict[str, dict[str, float]]


def _public_dir() -> Path:
    return settings.resolve_path(settings.public_data_dir)


@lru_cache(maxsize=1)
def load_tariff_config() -> OdishaTariffConfig:
    path = _public_dir() / TARIFF_FILE
    return OdishaTariffConfig.model_validate(json.loads(path.read_text(encoding="utf-8")))


@lru_cache(maxsize=1)
def load_subsidy_config() -> PMSuryaGharConfig:
    path = _public_dir() / SUBSIDY_FILE
    return PMSuryaGharConfig.model_validate(json.loads(path.read_text(encoding="utf-8")))


@lru_cache(maxsize=1)
def load_assumptions_config() -> SolarAssumptionsConfig:
    path = _public_dir() / ASSUMPTIONS_FILE
    return SolarAssumptionsConfig.model_validate(json.loads(path.read_text(encoding="utf-8")))


@lru_cache(maxsize=1)
def load_pvgis_yields() -> PVGISYields | None:
    """Optional site-specific PVGIS monthly yields (written by scripts/fetch_pvgis_yields.py)."""
    path = _public_dir() / PVGIS_FILE
    if not path.exists():
        return None
    return PVGISYields.model_validate(json.loads(path.read_text(encoding="utf-8")))


def normalize_location(location: str) -> str:
    return " ".join(str(location).strip().lower().split())


def physics_prior_kwh_per_kwp(location: str, month_num: int, assumptions: SolarAssumptionsConfig) -> float:
    """Expected monthly yield (kWh/kWp) for a location and calendar month.

    Uses PVGIS site data when it has been fetched, otherwise the documented state baseline,
    monthly weights and city multiplier.
    """
    loc = normalize_location(location)
    pvgis = load_pvgis_yields()
    if pvgis is not None and loc in pvgis.locations:
        val = pvgis.locations[loc].get(str(int(month_num)))
        if val is not None:
            return float(val)
    mult = assumptions.location_yield_multipliers.get(loc, 1.0)
    weight = assumptions.monthly_yield_weights[str(int(month_num))]
    return assumptions.baseline_annual_yield_kwh_per_kwp * mult * weight


def yield_source_label() -> str:
    pvgis = load_pvgis_yields()
    if pvgis is not None:
        return f"PVGIS monthly yields ({pvgis.source}, fetched {pvgis.fetched_at})"
    return "Public baseline: 1,440 kWh/kWp/yr x monthly weights x city multiplier"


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
        "lt_general_purpose": "general_purpose_lt",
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
