# API reference

Base URL in development: `http://127.0.0.1:8000`. Interactive docs: `/docs`.

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Service status, data and model files detected |
| GET | `/api/v1/solar/rules` | Tariff, net-metering, subsidy rules and assumptions, plus `yield_source` |
| GET | `/api/v1/solar/locations` | Monthly and annual kWh per kW, DISCOM and coordinates for each city |
| GET | `/api/v1/solar/model-card` | `{available, model_card}`: data source, split, chosen models, WAPE |
| GET | `/api/v1/solar/discom-overview` | Division analytics. `mode` is `live_dataset`, `synthetic_dataset` or `demo` |
| POST | `/api/v1/solar/bill-preview` | OERC bill for given units and load |
| POST | `/api/v1/solar/calculate` | Full plan: sizing, bills, subsidies, 25-year finance, three scenarios |

## POST `/api/v1/solar/calculate`

```json
{
  "location": "bhubaneswar",
  "monthly_bill_inr": 1500,
  "consumer_category": "Domestic",
  "sanctioned_load_kw": 3,
  "phase": "1-Phase"
}
```

**Optional fields:**
- `monthly_consumption_kwh`: use it instead of `monthly_bill_inr`. Exactly one of the two is required.
- `proposed_capacity_kw`: leave it out to evaluate the recommended size.
- `available_roof_area_sqft`
- `tariff_code`, `apply_digital_rebate`, `apply_ebill_rebate`

**Response keys:**

| Key | Contents |
|---|---|
| `inputs_resolved` | Location label, DISCOM, tariff, resolved monthly units, settlement period, size limits, `generation_source` |
| `recommendation` | `capacity_kw`, `binding_constraint`, a plain-language `reason`, `objective`, expected figures |
| `sizing_options[]` | One entry per candidate size: you pay, year-1 savings, payback, IRR, NPV, % of use, lapsed units, recommended or proposed flags |
| `headline` | Bill before and after, what you pay, payback, NPV, 25-year profit and CO2 for the evaluated size |
| `subsidy` | `central_cfa_inr`, `state_subsidy_inr`, `total_subsidy_inr`, eligibility reason, scheme end date |
| `ula_option` | Eligibility and economics of the ₹5,000 1 kW scheme |
| `scenarios.{conservative,expected,optimistic}` | Monthly averages, annual totals (with lapsed credit), financials (with `npv_inr` and yearly cash flows), environment, `monthly_breakdown` (April to March) |
| `warnings[]` | Hard problems: size above sanctioned load, single-phase limit, roof area, OERC maximum |
| `notices[]` | Advice: 90% cap, lapsed credit, subsidy deadline |
| `shap_drivers[]`, `model_info` | Model explanation and provenance (`is_synthetic_training_data`) |
| `verified_rules`, `assumptions` | Versions and sources |

**Status codes:** 200 for a calculated plan; 422 for invalid input or an unsupported tariff, with a readable `detail`; 500 for an unexpected error (no stack trace is returned).

```bash
curl -X POST http://127.0.0.1:8000/api/v1/solar/calculate \
  -H "Content-Type: application/json" \
  -d '{"location":"cuttack","monthly_consumption_kwh":250,"consumer_category":"Domestic","sanctioned_load_kw":3,"phase":"1-Phase"}'
```
