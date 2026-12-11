from __future__ import annotations

from dataclasses import asdict
from typing import Any

from fastapi import APIRouter, HTTPException

from app.core.config import settings
from app.schemas.calculator import BillPreviewRequest, SolarCalculatorRequest
from app.services.config_loader import (
    load_assumptions_config,
    load_subsidy_config,
    load_tariff_config,
    physics_prior_kwh_per_kwp,
    resolve_tariff_plan,
    yield_source_label,
)
from app.services.discom_analytics import get_discom_overview
from app.services.solar_calculator import run_rooftop_solar_calculation
from app.services.tariff_engine import calculate_monthly_bill
from ml.predict import load_model_card

router = APIRouter(prefix="/api/v1/solar", tags=["Rooftop Solar Calculator"])


@router.get("/rules")
def get_verified_rules_and_assumptions() -> dict[str, Any]:
    """Return versioned OERC tariffs, PM Surya Ghar + Odisha subsidy rules, and documented assumptions."""
    tariff_cfg = load_tariff_config()
    subsidy_cfg = load_subsidy_config()
    assumptions_cfg = load_assumptions_config()
    return {
        "verified_rules": {
            "tariffs": tariff_cfg.model_dump(),
            "subsidy": subsidy_cfg.model_dump(),
        },
        "assumptions": assumptions_cfg.model_dump(),
        "supported_locations": sorted(assumptions_cfg.location_yield_multipliers.keys()),
        "yield_source": yield_source_label(),
    }


@router.get("/locations")
def get_location_potential() -> dict[str, Any]:
    """Per-city monthly and annual expected yield (kWh per kWp) with coordinates and DISCOM."""
    assumptions = load_assumptions_config()
    rows = []
    for key in sorted(assumptions.location_yield_multipliers):
        monthly = [round(physics_prior_kwh_per_kwp(key, m, assumptions), 1) for m in range(1, 13)]
        meta = assumptions.location_meta.get(key)
        rows.append(
            {
                "key": key,
                "label": meta.label if meta else key.title(),
                "discom": meta.discom if meta else None,
                "lat": meta.lat if meta else None,
                "lon": meta.lon if meta else None,
                "monthly_yield_kwh_per_kwp": monthly,
                "annual_yield_kwh_per_kwp": round(sum(monthly), 0),
            }
        )
    rows.sort(key=lambda r: r["annual_yield_kwh_per_kwp"], reverse=True)
    return {"yield_source": yield_source_label(), "locations": rows}


@router.get("/model-card")
def get_model_card() -> dict[str, Any]:
    """Return the trained model card (data provenance, chosen models, validation WAPE) if models exist."""
    models_dir = settings.resolve_path(settings.models_dir)
    card = load_model_card(models_dir)
    return {"available": card is not None, "model_card": card}


@router.get("/discom-overview")
def discom_overview() -> dict[str, Any]:
    """Return DISCOM solar adoption & grid export analytics (real data, labelled synthetic data, or demo)."""
    return get_discom_overview()


@router.post("/bill-preview")
def preview_oerc_bill(req: BillPreviewRequest) -> dict[str, Any]:
    """Deterministic OERC electricity bill calculator for any given kWh & load."""
    tariff_cfg = load_tariff_config()
    try:
        plan_key, plan = resolve_tariff_plan(req.consumer_category, req.tariff_code, tariff_cfg)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    breakdown = calculate_monthly_bill(
        billed_units_kwh=req.units_kwh,
        sanctioned_load_kw=req.sanctioned_load_kw,
        tariff_plan=plan,
        apply_digital_rebate=req.apply_digital_rebate,
        apply_ebill_rebate=req.apply_ebill_rebate,
    )
    return {
        "tariff_plan_key": plan_key,
        "tariff_display_name": plan.display_name,
        "tariff_version": tariff_cfg.version,
        "bill": asdict(breakdown),
    }


@router.post("/calculate")
def calculate_solar_adoption(req: SolarCalculatorRequest) -> dict[str, Any]:
    """Run the full 3-scenario energy, tariff, subsidy, financial and sizing analysis."""
    try:
        return run_rooftop_solar_calculation(
            location=req.location,
            consumer_category=req.consumer_category,
            sanctioned_load_kw=req.sanctioned_load_kw,
            phase=req.phase,
            proposed_capacity_kw=req.proposed_capacity_kw,
            monthly_consumption_kwh=req.monthly_consumption_kwh,
            monthly_bill_inr=req.monthly_bill_inr,
            tariff_code=req.tariff_code,
            available_roof_area_sqft=req.available_roof_area_sqft,
            apply_digital_rebate=req.apply_digital_rebate,
            apply_ebill_rebate=req.apply_ebill_rebate,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
