# Data Dictionary — SuryaSetu (Problem 5)

## 1. Hackathon Portal Dataset (`rooftop_solar_monthly.parquet`)
Source: Odisha Energy Innovation Hackathon 2027 Applicant Guide (p. 20) & Data Guide (p. 10, 14).  
Size: 11,869 bills from 1,100 existing solar consumers (Oct 2025 – Sep 2026), split 70/15/15 by consumer.

| Canonical Name (`backend/eda/schema.py`) | Known Portal Key / Column | Description & Notes |
|---|---|---|
| `consumer_id` | `cons_code` | Masked unique consumer identifier (key) |
| `bill_month` | `pstng_date_new` | Bill posting date / month (key; **empty in 2 test rows — preserve empty**) |
| `location` | `location` | Masked Odisha location / circle / division |
| `tariff` | `tariff` | Consumer tariff category |
| `phase` | `phase` | Electrical supply phase (`1-Phase` / `3-Phase`) |
| `sanctioned_load` | `load` | Contract / sanctioned load (kW) |
| `installed_capacity` | `installed_capacity` | Installed rooftop capacity (**probably kWp; marked UNCONFIRMED in Data Guide p. 10**) |
| `import_units` | `import_units` | Grid electricity imported in billing period (kWh) |
| `export_units` | `export_units` | Solar electricity exported to grid in billing period (kWh) |
| `solar_generation` | `tot_sol_gen_units_kwh` | **Target (withheld in `test/`)** — monthly solar generation (kWh) |
| `gross_consumption` | `gross_consumption` | **Target (withheld in `test/`)** — monthly gross household consumption (kWh) |

**Stage 2 Submission Schema (`<TeamID>_S5_predictions.csv`):**
- `cons_code` (string)
- `pstng_date_new` (string `YYYY-MM-DD`, empty preserved for the 2 blank test rows)
- `pred_solar_gen_kwh` (float, finite, non-negative; 1,732 distinct keys deduplicated from 1,761 test rows)

---

## 2. Public Regulatory & Assumption Files (`data/public/`)

### `data/public/odisha_tariffs_v2025_26.json`
- `net_metering_rules`: `max_capacity_kw` (`500`), `capped_by_sanctioned_load` (`true`), `technical_feasibility_waiver_up_to_kw` (`10`), `single_phase_typical_max_kw` (`5`), `surplus_carry_forward_within_year` (`true`), `year_end_surplus_lapses` (`true`).
- `tariffs.domestic_lt`: fixed charge `₹20/kW/month`, 4% electricity duty, telescopic slabs (`0–50: 2.90`, `51–200: 4.70`, `201–400: 5.70`, `>400: 6.10` ₹/kWh).
- `tariffs.general_purpose_lt`: fixed charge `₹30/kW/month`, 4% electricity duty, telescopic slabs (`0–100: 5.90`, `101–300: 7.00`, `>300: 7.60` ₹/kWh).

### `data/public/pm_surya_ghar_v2025.json`
- `eligible_consumer_categories`: `["domestic"]` (commercial/industrial excluded).
- `cfa_slabs`: `₹30,000/kW` up to `2 kW` + `₹18,000/kW` for `2–3 kW`, capped at `₹78,000`.
- `state_additional_subsidy_inr`: `0.0`.

### `data/public/solar_assumptions_v1.json`
- `roof_area_sqft_per_kwp`: `100.0` sq ft/kWp.
- `baseline_annual_yield_kwh_per_kwp`: `1440.0` kWh/kWp/yr.
- `monthly_yield_weights`, `location_yield_multipliers`, `turnkey_cost_per_kwp_inr`, and `scenarios` (`conservative`, `expected`, `optimistic`).
