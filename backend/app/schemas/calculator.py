from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator


class SolarCalculatorRequest(BaseModel):
    location: str = Field(..., min_length=2, description="Odisha city/circle/division")
    monthly_consumption_kwh: float | None = Field(
        default=None,
        gt=0,
        description="Average monthly electricity consumption in kWh (provide this or monthly_bill_inr)",
    )
    monthly_bill_inr: float | None = Field(
        default=None,
        gt=0,
        description="Average monthly electricity bill in INR (inverted via OERC tariff if kWh not supplied)",
    )
    consumer_category: str = Field(
        default="Domestic",
        description="Consumer category (e.g. Domestic or Commercial)",
    )
    tariff_code: str | None = Field(
        default=None,
        description="Optional explicit OERC tariff plan key (e.g. domestic_lt, general_purpose_lt)",
    )
    sanctioned_load_kw: float = Field(..., gt=0, description="Sanctioned load in kW")
    phase: Literal["1-Phase", "3-Phase"] = Field(
        default="1-Phase",
        description="Supply phase (1-Phase or 3-Phase)",
    )
    proposed_capacity_kw: float | None = Field(
        default=None,
        gt=0,
        description="Proposed rooftop solar capacity in kWp. Leave empty to evaluate the recommended size.",
    )
    available_roof_area_sqft: float | None = Field(
        default=None,
        gt=0,
        description="Optional available shadow-free roof area in sq ft",
    )
    apply_digital_rebate: bool = Field(
        default=False,
        description="Apply OERC 4% digital payment rebate on energy charges",
    )
    apply_ebill_rebate: bool = Field(
        default=False,
        description="Apply OERC INR 10/month e-bill rebate",
    )

    @model_validator(mode="after")
    def check_consumption_or_bill(self) -> SolarCalculatorRequest:
        if self.monthly_consumption_kwh is None and self.monthly_bill_inr is None:
            raise ValueError("Either monthly_consumption_kwh or monthly_bill_inr must be provided.")
        return self


class BillPreviewRequest(BaseModel):
    units_kwh: float = Field(..., ge=0, description="Net billed units in kWh")
    sanctioned_load_kw: float = Field(..., gt=0, description="Sanctioned load in kW")
    consumer_category: str = Field(default="Domestic")
    tariff_code: str | None = Field(default=None)
    apply_digital_rebate: bool = Field(default=False)
    apply_ebill_rebate: bool = Field(default=False)
