# API Reference — SuryaSetu FastAPI Service

Base URL (local dev): `http://127.0.0.1:8000` (proxied via Vite at `http://127.0.0.1:5173`).  
Interactive OpenAPI docs: `http://127.0.0.1:8000/docs`.

---

## 1. `GET /health`
Verifies service readiness, active Python version, and presence of raw datasets or trained model artifacts.

**Response (`200 OK`):**
```json
{
  "status": "ok",
  "app_name": "Odisha Rooftop Solar Acceleration Platform",
  "environment": "development",
  "python_version": "3.12.16",
  "raw_data_dir": "...\\backend\\data\\raw",
  "raw_files_detected": [],
  "models_dir": "...\\backend\\models",
  "model_files_detected": []
}
```

---

## 2. `GET /api/v1/solar/rules`
Returns versioned OERC tariff configs, PM Surya Ghar CFA rules, Odisha locations, and separated modeling assumptions so the frontend stays config-driven.

**Response (`200 OK`):**
- `verified_rules.tariffs`: version `2025.26.1`, `domestic_lt` and `general_purpose_lt` slabs, fixed charges, 4% duty, and OERC net-metering caps.
- `verified_rules.subsidy`: version `2025.1`, PM Surya Ghar CFA slabs (`₹30,000/kW` up to `2 kW`, `₹18,000/kW` for `2–3 kW`, `₹78,000` cap, residential only).
- `assumptions`: version `1.0.0`, Odisha irradiance weights, location multipliers, turnkey capex tiers, and scenario parameters.
- `supported_locations`: sorted list of supported Odisha cities/circles.

---

## 3. `POST /api/v1/solar/bill-preview`
Deterministic OERC monthly bill breakdown for any given `units_kwh` and `sanctioned_load_kw`.

**Request Body:**
```json
{
  "units_kwh": 300,
  "sanctioned_load_kw": 3.0,
  "consumer_category": "Domestic",
  "apply_digital_rebate": false,
  "apply_ebill_rebate": false
}
```

**Response (`200 OK`):** Returns `energy_charge_inr` (`1420.0`), `fixed_charge_inr` (`60.0`), `electricity_duty_inr` (`56.8`), `rebate_inr` (`0.0`), `total_bill_inr` (`1536.8`), and `slab_items`.  
**Error (`422`):** Unsupported consumer category or invalid numeric bounds.

---

## 4. `POST /api/v1/solar/calculate`
Runs the full 3-scenario (`conservative`, `expected`, `optimistic`) solar generation, OERC net-metering billing, PM Surya Ghar subsidy, payback, and 10/25-year financial cashflow engine.

**Request Body:**
```json
{
  "location": "Bhubaneswar",
  "monthly_bill_inr": 1536.8,
  "consumer_category": "Domestic",
  "sanctioned_load_kw": 3.0,
  "phase": "1-Phase",
  "proposed_capacity_kw": 3.0,
  "available_roof_area_sqft": 350.0,
  "apply_digital_rebate": false,
  "apply_ebill_rebate": false
}
```
*(Provide either `monthly_consumption_kwh` or `monthly_bill_inr`; if both are omitted, returns HTTP `422`.)*

**Response (`200 OK`):**
- `inputs_resolved`: resolved tariff plan, inverted/direct kWh, recommended capacity, roof max capacity, `generation_source`.
- `subsidy`: `eligible`, `eligibility_reason`, `central_cfa_inr`, `state_subsidy_inr`, `total_subsidy_inr`.
- `scenarios.{conservative|expected|optimistic}`: `monthly_averages`, `annual_totals`, `financials` (`installation_cost_inr`, `net_investment_inr`, `payback_period_years`, `projection_10_year`, `projection_25_year`, `yearly_cashflows`), and 12-month `monthly_breakdown`.
- `warnings`: sanctioned-load, 1-phase (`>5 kW`), net-metering cap, or roof-area warnings.
- `shap_drivers`: local feature attributions when trained ML model is loaded.
- `verified_rules` & `assumptions`: explicitly separated source citations.

---

## 5. `GET /api/v1/solar/discom-overview`
Returns aggregated DISCOM planning analytics (total consumers, capacity kWp, MWh generation/export, division breakdown, and monthly exchange).
- Returns `mode: "live_dataset"` when `rooftop_solar_monthly` is present in `backend/data/raw/`.
- Returns `mode: "demo"` with an explicit `demo_notice` when the restricted dataset is absent.
