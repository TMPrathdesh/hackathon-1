from __future__ import annotations

from dataclasses import asdict
from typing import Any

from fastapi import APIRouter, HTTPException

from app.schemas.calculator import BillPreviewRequest, SolarCalculatorRequest
from app.services.config_loader import (
    load_assumptions_config,
    load_subsidy_config,
    load_tariff_config,
    resolve_tariff_plan,
)
from app.services.discom_analytics import get_discom_overview
from app.services.solar_calculator import run_rooftop_solar_calculation
from app.services.tariff_engine import calculate_monthly_bill

router = APIRouter(prefix="/api/v1/solar", tags=["Rooftop Solar Calculator"])


@router.get("/rules")
def get_verified_rules_and_assumptions() -> dict[str, Any]:
    """Return versioned OERC tariffs, PM Surya Ghar rules, and documented assumptions."""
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
    }


@router.get("/discom-overview")
def discom_overview() -> dict[str, Any]:
    """Return DISCOM solar adoption & grid export analytics (live dataset or labeled demo)."""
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
    """Run full 3-scenario Odisha rooftop solar energy, tariff, subsidy, and financial analysis."""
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
