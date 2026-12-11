> **Historical note (11 Dec 2026):** this document describes the earlier version of SuryaSetu. Several findings below are now fixed. See WHATS_NEW.md in the project root for the current state.

# SuryaSetu — Master Technical Audit (Phase 1)

**Project:** SuryaSetu — Odisha Rooftop Solar Adoption Acceleration Platform  
**Competition:** Odisha Energy Innovation Hackathon 2027 (Problem 5)  
**Audit Scope:** Read-only source inspection, non-destructive environment/Git verification, and verification test execution (`SURYASETU_MASTER_AUDIT.md`). No application source code, ML logic, financial calculations, or frontend components were modified during this audit.  
**Audit Date:** 2026-12-09  

---

## 1. Executive Summary

### Overall Readiness Status
SuryaSetu has a well-structured FastAPI + React/TypeScript + Python ML scaffold with deterministic OERC FY 2025–26 tariff billing (`tariff_engine.py`), PM Surya Ghar CFA subsidy logic (`subsidy_engine.py`), 10/25-year scenario financials (`financial_engine.py`), a comprehensive read-only EDA module (`backend/eda/`), dual-mode ML training/inference scripts (`backend/ml/`), and a 10-view SaaS frontend (`frontend/src/`). All automated unit/integration checks on synthetic fixtures pass (`23 passed` in `pytest`, `ruff check .` clean, `tsc --noEmit` and `vite build` clean).

However, **four P0/P1 engineering defects and the absence of Dataset S5 locally prevent competition-grade submission readiness today**:

### Five Most Important Findings
1. **[P0 — Critical Data Protection Regression] Working-Tree `.gitignore` Stripped to 5 Lines:**  
   Committed commit `1cb63e4` contained a 61-line `.gitignore` covering `backend/data/raw/*`, `backend/models/*`, `backend/reports/*`, `*.parquet`, `*.csv`, `*.joblib`, `node_modules/`, `frontend/dist/`, and `**/.env`. The current working tree (`git status --short` shows `M .gitignore`) reduces `.gitignore` to 5 lines (`__pycache__/`, `*.pyc`, `.venv/`, `venv/`, `.env`). Running `git check-ignore -v` confirms `backend/data/raw/*.parquet`, `backend/models/*.joblib`, `frontend/dist/`, and `frontend/node_modules/` are **currently unignored**.
2. **[P0 — Competition Validation Integrity] `ml/train.py` Discards Official `train/` vs `val/` Partitions:**  
   `run_training_pipeline` (`backend/ml/train.py`, lines 219–255) loads all non-test files via `load_raw_dataset(..., include_test_split=explicit_file is not None)`—merging `train/` and `val/` into a single DataFrame—and immediately re-splits them randomly (`make_consumer_splits(..., 0.70, 0.15, 0.15)`). Model selection also optimizes **MAE** instead of the official primary metric **WAPE** (`_train_and_compare_target`, lines 91–120).
3. **[P0 — Confirmed Aggregation & Leakage Defects] `discom_analytics.py` Includes Test Split and Undercounts Capacity:**  
   `get_discom_overview` (`backend/app/services/discom_analytics.py`, lines 58–80) calls `load_raw_dataset(resolved_raw)` without `include_test_split=False` (exposing `test/` rows in live DISCOM summaries), computes division capacity via `s.mean() * len(s.unique())` (collapsing 100 consumers with identical capacity to `1×`), fails to normalize `bill_month` (`pstng_date_new`) to `YYYY-MM`, omits export-to-generation ratios, while UI copy (`LandingPage.tsx`, line 33) references "feeder-level" insights unsupported by the dataset schema.
4. **[P1 — Accuracy & Domain Modeling Gap] Static Solar Resource Heuristic & Pipeline Category Mismatch:**  
   Without trained ML weights or satellite irradiance integration, `solar_calculator.py` relies on a fixed `1440.0 kWh/kWp/yr` state baseline, 12 static monthly weights, and 10 city multipliers (`data/public/solar_assumptions_v1.json`) with zero modeling of panel tilt, azimuth, module temperature, or BOS losses. Additionally, `_ml_monthly_energy_curve` (`solar_calculator.py`, lines 203–216) passes UI labels (`"bhubaneswar"`, `"Domestic LT (Residential)"`) into `simulate_prospective_solar` without canonical mapping to Dataset S5 category strings.
5. **[P0 — Data & Provenance Status] Dataset S5 (`rooftop_solar_monthly`) and Trained Models Absent Locally:**  
   Both `backend/data/raw/` and `backend/models/` contain only `.gitkeep` (0 bytes). Real Dataset S5 training, EDA execution, WAPE benchmarks, and `audit_pipeline.joblib` / `simulation_pipeline.joblib` artifacts remain **pending**.

---

## 2. Existing Architecture

### 2.1 Technology Stack & Runtime Environment
Verified directly in workspace:
- **Python / Backend:** Python `3.12.16` (`.venv`), `uv 0.13.10`, FastAPI `>=0.115.0`, Pydantic `>=2.9.0`, Pydantic-Settings `>=2.6.0`, Pandas `>=2.2.2`, NumPy `>=2.0.0`, PyArrow `>=18.0.0`, Scikit-learn `>=1.5.2`, LightGBM `>=4.5.0`, CatBoost `>=1.2.7`, SHAP `>=0.46.0`, Matplotlib `>=3.9.0`, pytest `8.4.2`, ruff.
- **Frontend:** Node `v22.14.0`, npm `10.9.2`, React `18.3.1`, TypeScript `~5.7.2`, Vite `6.4.6`, Tailwind CSS `^4.0.0`, Recharts `^2.15.0`.

### 2.2 Backend Architecture (`backend/app/`)
- **Entrypoint (`backend/app/main.py`):** Configures structured console logging (`core/logging_config.py`), CORS (`settings.cors_origins_list` allowing `GET`, `POST`, `OPTIONS`), security response headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`), global `500` JSON handler, `GET /health`, legacy scaffold `POST /api/estimate`, and mounts `routers/solar.py`.
- **Configuration (`backend/app/core/config.py`):** `Settings` via `pydantic-settings` pointing to `backend/.env`, `raw_data_dir`, `processed_data_dir`, `public_data_dir` (`../data/public`), and `models_dir`.
- **Public Rules (`data/public/`):**
  - `odisha_tariffs_v2025_26.json` (version `2025.26.1`, effective `2025-04-01`): `domestic_lt` (`₹20/kW` fixed, `4%` duty, telescopic slabs `0–50: 2.90`, `50–200: 4.70`, `200–400: 5.70`, `>400: 6.10`) and `general_purpose_lt` (`₹30/kW` fixed, `4%` duty, `0–100: 5.90`, `100–300: 7.00`, `>300: 7.60`), plus net-metering rules (`max_capacity_kw: 500`, `technical_feasibility_waiver_up_to_kw: 10`, `single_phase_typical_max_kw: 5`, intra-year surplus carry-forward with year-end lapse).
  - `pm_surya_ghar_v2025.json` (version `2025.1`): Domestic-only eligibility; Central CFA `₹30,000/kW` up to `2 kW` + `₹18,000/kW` from `2–3 kW` (`₹78,000` cap); `state_additional_subsidy_inr: 0.0`.
  - `solar_assumptions_v1.json` (version `1.0.0`): Static baseline yield, monthly weights, location multipliers, self-consumption ratios, turnkey costs (`₹49k–₹62k/kWp`), and 3 scenarios (`conservative`, `expected`, `optimistic`).
- **API Endpoints (`backend/app/routers/solar.py`, prefix `/api/v1/solar`):**
  - `GET /api/v1/solar/rules` — returns tariff, subsidy, and assumptions JSON + sorted locations.
  - `GET /api/v1/solar/discom-overview` — returns `get_discom_overview()` (live aggregation or labeled `DEMO_DISCOM_OVERVIEW`).
  - `POST /api/v1/solar/bill-preview` — deterministic OERC bill breakdown (`BillPreviewRequest`).
  - `POST /api/v1/solar/calculate` — validates `SolarCalculatorRequest` and invokes `run_rooftop_solar_calculation`.
- **Services (`backend/app/services/`):** `config_loader.py`, `tariff_engine.py`, `subsidy_engine.py`, `financial_engine.py` (10/25-yr cashflows, IRR, LCOE, payback), `solar_calculator.py`, `discom_analytics.py`.

### 2.3 EDA & ML Architecture (`backend/eda/`, `backend/ml/`)
- **EDA (`backend/eda/`):** `loader.py`, `schema.py`, `checks.py`, `physics.py`, `correlations`, `visualizations.py`, `report_builder.py`, `run_eda.py`.
- **ML (`backend/ml/`):** `splits.py`, `features.py`, `modeling.py`, `physics_constraints.py`, `evaluate.py`, `explain.py`, `train.py`, `predict.py`, `submit.py`.

### 2.4 Frontend & Deployment (`frontend/`, `vercel.json`)
- **SPA (`frontend/src/App.tsx`):** Single-page client-side state router across 10 lazy-loaded pages (`LandingPage`, `UserDashboardPage`, `CalculatorPage`, `GenerationPredictionPage`, `FinancialSavingsPage`, `SubsidyInfoPage`, `LocationsPotentialPage`, `ConsumerReportsPage`, `DiscomAnalyticsPage`, `MethodologyPage`).
- **Vite Dev Proxy (`frontend/vite.config.ts`):** Proxies `/api` and `/health` to `VITE_API_PROXY_TARGET` (default `http://127.0.0.1:8000`).
- **Vercel Config (`vercel.json`, `frontend/vercel.json`):** Static Vite SPA build (`frontend/dist`) with SPA fallback rewrites excluding `/api/*` and `/health`. No Python serverless/container backend is configured in `vercel.json`.

---

## 3. ML Audit

### 3.1 Model Inventory & Algorithms
Source inspected: `backend/ml/modeling.py` (lines 1–221), `backend/ml/train.py` (lines 47–126, 210–507), `backend/ml/evaluate.py` (lines 1–28).

- **Linear Regression / Ridge Regression Status:** **NOT implemented.** Searching `modeling.py` and `train.py` confirms no linear, Ridge, Lasso, or ElasticNet baseline exists.
- **Implemented Candidate Models (`CANDIDATE_MODELS` / `fit_candidate_model`):**
  1. `LocationMonthBaseline` (`modeling.py`): Group-mean lookup keyed by `(location, month_num)` with global-mean fallback.
  2. `lightgbm` (`LGBMRegressor`): `n_estimators=400`, `learning_rate=0.05`, `num_leaves=31`, `min_child_samples=15`, `subsample=0.85`, `colsample_bytree=0.85`, `random_state=42`, `verbose=-1`.
  3. `random_forest` (`RandomForestRegressor`): `n_estimators=200`, `min_samples_leaf=3`, `random_state=42`, `n_jobs=-1`.
  4. `gradient_boosting` (`GradientBoostingRegressor`): `n_estimators=200`, `learning_rate=0.05`, `max_depth=4`, `subsample=0.85`, `random_state=42`.
  5. `catboost` (`CatBoostRegressor`): `iterations=450`, `learning_rate=0.05`, `depth=6`, `random_seed=42`, `verbose=False`, native string `cat_features`.
- **Uncertainty Models (`fit_quantile_lightgbm`):** `LGBMRegressor(objective="quantile", alpha=0.10)` and `alpha=0.90` (`n_estimators=300`, `learning_rate=0.05`, `num_leaves=31`, `min_child_samples=15`) trained on `specific_yield` in Pipeline B.

### 3.2 Dual-Pipeline Targets, Feature Sets & Selection Logic
- **Pipeline A (`audit_pipeline.joblib` — Hidden-Test / Holdout Evaluation):**
  - **Targets:** `solar_generation` (kWh) and `gross_consumption` (kWh).
  - **Features (`build_audit_features`, `features.py` lines 104–157):**
    - *Numeric (15):* `installed_capacity`, `sanctioned_load`, `import_units`, `export_units`, `net_grid_exchange` (`import - export`), `total_grid_volume` (`import + export`), `capacity_utilization_proxy` (`export / cap`), `export_to_import_ratio`, `load_to_capacity_ratio`, `is_three_phase`, `month_num`, `month_sin`, `month_cos`, `days_in_month`, `capacity_x_days`.
    - *Categorical (4):* `location`, `tariff`, `phase`, `season`.
- **Pipeline B (`simulation_pipeline.joblib` — Prospective Consumer Advisory):**
  - **Targets:** `specific_yield` (`solar_generation / installed_capacity`) + `P10`/`P90` quantile models, and `self_consumption_ratio` (`clip((solar_generation - export_units) / solar_generation, 0, 1)`).
  - **Features (`build_simulation_features`, `features.py` lines 160–220):**
    - *Numeric (11):* `installed_capacity`, `sanctioned_load`, `pre_solar_monthly_kwh`, `capacity_to_consumption_ratio`, `load_to_capacity_ratio`, `is_three_phase`, `month_num`, `month_sin`, `month_cos`, `days_in_month`, `capacity_x_days`.
    - *Categorical (4):* `location`, `tariff`, `phase`, `season`.
- **Production Inference (`predict.py`):** Loads whichever winner `audit_pipeline.joblib` or `simulation_pipeline.joblib` persisted `best_model` + `best_model_name` for each target.
- **Model Selection Defect (`train.py`, lines 91–92, 117–120):** `_train_and_compare_target` initializes `best_val_mae = float("inf")` and compares `val_metrics["mae"] < best_val_mae`. `_render_comparison_table` (lines 510–522) omits WAPE entirely.

### 3.3 Validation Split Integrity & Competition Metric Findings
1. **Confirmed Official Split Override (`train.py`, lines 219–255):**  
   `load_raw_dataset(raw_dir, explicit_file=explicit_file, include_test_split=explicit_file is not None)` loads **all** files under `train/` and `val/` into a single DataFrame `raw_df`, keeps rows with non-null `solar_generation` and `gross_consumption`, and invokes `make_consumer_splits(labeled_df, consumer_col="consumer_id", train_ratio=0.70, val_ratio=0.15, test_ratio=0.15)`.  
   - **Consequence:** When official `train/` and `val/` datasets are placed in `backend/data/raw/`, `train.py` discards the portal's official `train/` vs `val/` partition, fits models on random mixtures containing official validation consumers, and invalidates official leaderboard parity. (On the positive side, internal splitting uses `GroupShuffleSplit` + `assert_no_consumer_leakage`, and `test/` is excluded when `explicit_file is None`.)
2. **Preprocessing Fit Isolation (`modeling.py`, lines 113–149):**  
   `fit_candidate_model` fits `SimpleImputer(median)` and `OrdinalEncoder` inside `_make_preprocessor` strictly on `X_train`. `val` and `test` partitions are never used to fit preprocessors or targets.
3. **WAPE Reporting Convention (`evaluate.py`, lines 19–21):**  
   `compute_regression_metrics` computes `wape = float(np.abs(yt_v - yp_v).sum() / denom * 100.0)` (percentage scale, e.g., `7.0` instead of fractional `0.07` shown in the competition Data Guide p. 14). Both fractional and percentage values should be surfaced to avoid ambiguity, and WAPE must govern model selection for Pipeline A.

### 3.4 Feature Engineering & Encoding Risks
- **Target & Post-Solar Leakage Guards (`features.py`):**  
  - Pipeline A drops `FORBIDDEN_TARGET_COLUMNS` (`solar_generation`, `gross_consumption`, variants) and raises `ValueError` if any leak into the output frame.  
  - Pipeline B additionally asserts zero overlap with `{"import_units", "export_units"}` (`lines 215–218`).
- **Pre-Solar Consumption Proxy Assumption (`features.py`, lines 189–191):**  
  During Pipeline B training, `gross_consumption` is used as `pre_solar_monthly_kwh`, assuming total household demand does not rebound significantly post-solar. This is reasonable but must be explicitly documented as an assumption.
- **Confirmed Encoding Weakness (`modeling.py`, lines 72–95):**  
  `_make_preprocessor` uses `OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1, encoded_missing_value=-1)` on `location`, `tariff`, `phase`, `season`:
  - `RandomForestRegressor` and `GradientBoostingRegressor` treat those alphabetical integers as continuous ordered numbers (artificial numerical ordering).
  - `LGBMRegressor` receives `float32`/integer matrix output from `ColumnTransformer` without specifying `categorical_feature`, so LightGBM also splits them as numeric thresholds rather than Fisher optimal categorical subsets (unless specified).
  - All unseen/missing categories collapse to `-1`, conflating missing values with novel locations/tariffs.
- **Calendar Fallback & Redundant Features (`features.py`, lines 29–35, 134–140):**  
  - `_extract_calendar` parses `bill_month` (`pstng_date_new`) cleanly via `pd.to_datetime(..., format="mixed")`, falling back to month `6`, year `2026` when empty/unparseable (`line 33` — note two test rows have empty `pstng_date_new`, so defaulting empty dates to June injects seasonal bias into those predictions if `month_num` drives seasonal splits).  
  - `month_num`, `month_sin`, `month_cos`, `days_in_month`, and `season` encode overlapping calendar cycles (safe for trees, collinear if linear/Ridge models are added later).

### 3.5 Physical Constraints & Metering Conservation Identity
Source inspected: `backend/ml/physics_constraints.py` (lines 1–135), `backend/ml/train.py` (lines 285–345).
- **Empirical Verification Only on `train_df`:** `assess_conservation_identity(train_df, ...)` evaluates `(G - C) - (E - I) == 0` strictly on `train_df` (never validation or test). It checks `median_abs_residual`, `p95_abs_residual`, adherence within `1.0 kWh`, and bound violation rate (`I > C` or `E > G`), returning `justified=True` only when adherence `>= 95.0%` and violations `<= 2.0%`.
- **Conditional Validation Ablation (`train.py`, lines 318–335):**  
  Even when `justified=True`, `train.py` tests `reconcile_audit_predictions` on `val_df` and keeps `use_reconciliation = True` only if reconciled validation error does not degrade unreconciled predictions (`reconciled_mae <= raw_mae + 0.5`). *(Note: should be gated on validation WAPE rather than MAE.)*
- **Non-Negativity & Physical Bounds:**  
  `reconcile_audit_predictions` clips `G >= 0`, `C >= 0`, solves orthogonal projection onto $G - C = E - I$ under $S = G - E = C - I \ge 0$, and enforces optional upper physical bound `max_monthly_yield_per_kwp = 220.0` (`pred_generation <= cap * 220.0`, lines 77–91). `reconcile_simulation_predictions` preserves $S + E = G$ and $S + I = C$ (`lines 106–134`). Zero future/test-label information is used at inference.

### 3.6 Data & Training Provenance Status
- Checked `backend/data/raw/`, `backend/data/processed/`, `backend/models/`, `backend/reports/`: only `.gitkeep` placeholders exist. Real `Dataset S5` (`rooftop_solar_monthly.parquet`) is **not present**, and no genuine trained `.joblib` artifacts or real-data metrics exist.

---

## 4. Solar Resource Audit

### 4.1 Current Calculation Method & Static Assumptions
Inspected: `backend/app/services/solar_calculator.py` (lines 1–354), `backend/app/services/config_loader.py` (lines 70–151), `data/public/solar_assumptions_v1.json` (lines 1–81), `backend/app/routers/solar.py` (lines 1–86), `backend/app/schemas/calculator.py` (lines 1–61).

1. **Source of Generation Estimates:**
   - When `backend/models/simulation_pipeline.joblib` is absent (current repository state), `run_rooftop_solar_calculation` uses `_baseline_monthly_energy_curve` (`solar_calculator.py`, lines 50–108), marked explicitly in outputs via `generation_source = "public_assumptions_v1"`.
   - Formula in static fallback:  
     $$\text{Monthly Gen}_m = \text{cap\_kwp} \times 1440.0 \times \text{location\_yield\_multiplier} \times \text{monthly\_weight}_m \times \text{scenario.yield\_multiplier}$$
   - Self-consumption uses static ratio (`0.42` Domestic, `0.68` Commercial from `solar_assumptions_v1.json`) scaled by `scenario.self_consumption_multiplier`, capped at `min(gen, gross_cons)`.
2. **Disclosure Status:**  
   - **Disclosed:** `generation_source`, `assumptions.note`, and `MethodologyPage.tsx` (`line 78`: *"Roof tilt, azimuth, shading, and inverter sizing losses are not directly measured."*) disclose assumptions. However, `LocationsPotentialPage.tsx` presents district figures derived from the static `1440 * multiplier` table without an API/satellite source badge.
3. **Physical / PV System Gaps:**
   - **No Satellite Radiation:** Zero GHI, DNI, DHI, or GTI integration exists anywhere in the backend.
   - **No Orientation / Temperature / Loss Model:** `SolarCalculatorRequest` (`schemas/calculator.py`, lines 8–52) collects location, load, phase, capacity, and optional roof area—not **tilt angle**, **azimuth**, **shading**, **panel temperature coefficient**, or **DC-to-AC / inverter / soiling derate factors**. Temperature derating in Odisha summers (April–May ambient temperatures exceeding 40–44°C, cell temperatures >60°C causing ~10–18% thermal loss) is invisible unless learned from real bills or modeled explicitly from satellite air temperature / wind speed.
4. **Confirmed ML Category/Location Mismatch (`solar_calculator.py`, lines 203–216):**  
   `_ml_monthly_energy_curve` calls `simulate_prospective_solar` passing `location=location` (raw user string or lowercase slug like `"bhubaneswar"`) and `tariff=tariff_plan.display_name` (verbose string `"Domestic LT (Residential)"` or `"General Purpose LT (<110 kVA / Commercial)"`). If Dataset S5 uses utility codes (`LT-DOM`, `GP`, `Bhubaneswar Circle`, masked codes, etc.), `OrdinalEncoder` will treat `"Domestic LT (Residential)"` as an unseen category (`-1`), silently degrading ML yield inference.

### 4.2 Satellite Irradiance Integration Architecture (Open-Meteo / PVGIS / NASA POWER)
*Per Phase 1 instructions, no external APIs were called or integrated yet. Below is the exact data & architectural blueprint required for Phase 2+:*

1. **Candidate Public Sources & Complementarity:**
   - **Open-Meteo Solar Radiation / Historical Weather API** (`shortwave_radiation` [GHI], `direct_normal_irradiation` [DNI], `diffuse_radiation` [DHI], `global_tilted_irradiation` [GTI] when tilt/azimuth supplied, `temperature_2m`, `wind_speed_10m` at hourly/monthly resolution for Odisha latitude/longitude coordinates; free without API key for non-commercial/hackathon use, fast JSON responses).
   - **PVGIS v5.2/v5.3** (`seriescalc` / `MRcalc` / `PVcalc` at `re.jrc.ec.europa.eu`): TMY & multi-year monthly GHI/GTI and empirical horizon/temperature/loss PV yield reference; covers India/Odisha via ERA5/SARAH-E/NSRDB datasets (validate exact coverage for Odisha coordinates during implementation).
   - **NASA POWER** (`ALLSKY_SFC_SW_DWN` GHI, `CLRSKY_SFC_SW_DWN`, `T2M` monthly climatology & historical timeseries globally at 0.5°×0.625° grid): reliable historical backfill fallback if PVGIS/Open-Meteo rate-limits.
2. **Required Domain Inputs (`SolarCalculatorRequest` optional additions with sensible defaults):**
   - `latitude` / `longitude` resolved from `data/public/odisha_locations_v1.json` geocoded lookup table for Odisha districts/circles (mapping Dataset S5 location names/aliases to coordinates).
   - Optional `tilt_deg` (default: local latitude ~`20°` for Odisha flat roofs), `azimuth_deg` (default: `180°` / South-facing), `shading_factor` (`0.0–0.5`, default `0.0`), `system_loss_pct` (default ~`14%` covering wiring, soiling, inverter, mismatch).
3. **Architectural Changes Required:**
   - **Cache-First Irradiance Service (`backend/app/services/irradiance_service.py`):** Offline-resilient local parquet/JSON cache under `data/public/irradiance_odisha_monthly.json` pre-populated for supported Odisha locations + optional on-demand HTTP fetcher (Open-Meteo primary, NASA POWER/PVGIS cross-check/fallback) with circuit-breaker timeout (`<=2s`) so calculator SLA remains `<500 ms` and demo/offline tests never break.
   - **ML Feature Enrichment (`ml/features.py`):** Left-join monthly climatology / historical billing-month GHI (`kwh_m2_day`), DHI fraction, `temp_2m_mean`, and monsoon clearness index by `(location_canonical, month_num)` *without* touching test targets.
   - **Physics-Informed Fallback (`solar_calculator.py`):** Upgrade `_baseline_monthly_energy_curve` when ML weights are unavailable (or for custom tilt/azimuth adjustments) to compute PVWatts-style cell-temperature-adjusted yield: $Y = \text{GTI} \times \eta_{\text{PR}}(T_{\text{cell}})$, replacing static `location_yield_multipliers` while continuing to return explicit provenance (`generation_source` = `ml_pipeline_b_with_satellite_ghi` vs `open_meteo_pvwatts_fallback`).

---

## 5. DISCOM Audit

Inspected: `backend/app/services/discom_analytics.py` (lines 1–125) and `frontend/src/pages/DiscomAnalyticsPage.tsx`.

### 5.1 Confirmed Defects in `discom_analytics.py`
1. **Hidden Test Data Mixed into Live Analytics (`line 58`):**  
   `loaded = load_raw_dataset(resolved_raw)` defaults to `include_test_split=True`. Whenever Dataset S5 (`train/`, `val/`, `test/`) is present, `get_discom_overview` loads `test/` rows alongside `train/`/`val/`, violating strict test-split isolation and distorting row counts (`NaN` targets in test rows skew averages).
2. **Broken Capacity Aggregation (`line 80`):**  
   ```python
   capacity_kwp=("cap", lambda s: round(float(s.mean() * len(s.unique())), 1))
   ```
   This neither deduplicates by `consumer_id` nor sums per consumer. If a division has 200 residential consumers each owning a `3.0 kWp` system, `len(s.unique())` equals `1`, reporting **`3.0 kWp` instead of `600.0 kWp`**. Even across heterogeneous sizes, unique values ignore consumer count.
   - **Correct computation:** First aggregate per `(division, consumer_id)` taking `cap.max()` (or `last()`), then sum across distinct consumers in each division, and compute `avg_yield_kwh_kwp` as division total generation divided by active consumer-months × consumer capacity (or mean monthly `gen / cap`).
3. **Broken Chronological Month Grouping (`line 69`):**  
   `work["bill_month"] = df[m["bill_month"]].astype(str)` reads raw `pstng_date_new` strings directly without calling `parse_bill_month_series()` (`eda/loader.py` line 92). Multi-day posting dates within a month (e.g., `2026-05-03`, `2026-05-14`) fragment into separate daily buckets instead of clean chronological `YYYY-MM` bars, and empty strings in the 2 blank-date rows form an invalid `""` bucket (also causing `.head(12)` sorting anomalies).
4. **Missing Export-to-Generation Ratio Metric:**  
   Neither `summary` nor `by_division` nor `DiscomAnalyticsPage.tsx` exposes `export_to_generation_pct` (`export_mwh / generation_mwh * 100`), a key indicator of daytime reverse power flow and self-consumption efficiency for utility planners.
5. **Unsupported "Feeder-Level" Terminology:**  
   `Dataset S5` schema (`backend/eda/schema.py`, `docs/DATA_DICTIONARY.md`) contains `location` (circle/division/section level, masked), not transformer/DT/feeder IDs or hosting-capacity curves. However, `LandingPage.tsx` (`line 33`) advertises *"feeder-level daytime export and peak-offset insights"* and `DiscomAnalyticsPage.tsx` uses transformer/feeder planning phrasing. Copy must be constrained strictly to **location/division-level monthly aggregate generation, export, import, and export-to-generation ratio**, explicitly stating that feeder/DT hosting capacity requires SCADA/GIS topology outside Dataset S5.

### 5.2 Supportable DISCOM Insights (Once Fixed)
- Distinct solar consumer counts and total installed capacity (`kWp`) per `location` (excluding `test/` split).
- Chronological monthly solar generation vs. grid export vs. grid import (`MWh`).
- Division-level specific yield (`kWh/kWp/month`) and export-to-generation ratio (`%`) highlighting high daytime surplus locations.

---

## 6. Frontend Audit

Inspected: `frontend/src/App.tsx`, `frontend/src/api/solarApi.ts`, `frontend/src/types/solar.ts`, `frontend/index.html`, `frontend/src/index.css`, `frontend/vite.config.ts`, `frontend/vercel.json`, and all 10 page components + 5 shared components.

### 6.1 What Works Well
- **Distinct Editorial Design Identity:** Crisp white + warm paper (`#F7F6F2`) drafting-grid surfaces, deep forest green (`#0B4F3A`) primary, solar yellow (`#F5B800`) accents, zero purple gradients or generic card bloat, `Space Grotesk` + `IBM Plex Sans` + `IBM Plex Mono` typography with `tabular-nums`, and print CSS (`@media print` hiding `.no-print`).
- **10 Complete Lazy-Loaded Pages & Code Splitting:** Vite builds into clean route chunks (`CalculatorPage` 14.70 kB, `UserDashboardPage` 6.00 kB, `DiscomAnalyticsPage` 5.23 kB, etc.; Recharts `BarChart` chunk 396.63 kB / 109.01 kB gzip).
- **Clear Regulatory Transparency (`MethodologyPage`, `SubsidyInfoPage`, `DemoBanner`):** Separates statutory rules from assumptions; warns clearly when Demo Mode is active (`DEMO_CALCULATION_RESULT`, `DEMO_DISCOM_FALLBACK`).

### 6.2 Usability, Integration & Architectural Issues Found
1. **Vercel Production Deployment Has No Backend (`vercel.json`, `solarApi.ts`):**  
   `vercel.json` builds only `frontend/dist` and has zero rewrite or deployed FastAPI target URL (`VITE_API_BASE_URL` does not even exist in `solarApi.ts`, which hardcodes relative `/api/v1/...` paths!). Consequently, on Vercel, `/api/v1/solar/rules` and `/api/v1/solar/discom-overview` return HTML `index.html` or HTTP 404, forcing every remote Vercel user onto hardcoded `DEMO_RULES_FALLBACK`, `DEMO_CALCULATION_RESULT`, and `DEMO_DISCOM_FALLBACK` rather than live FastAPI calculations.
2. **State Routing Without URL History Sync (`App.tsx`):**  
   Navigation uses `useState<PageId>('landing')` instead of URL hashes/routes (`window.location.hash` or router). Browser Back/Forward buttons leave the app, and deep-linking pages (`/calculator`, `/discom`) is unsupported.
3. **Interactive Sizing & Location Parity (`CalculatorPage.tsx`, `LocationsPotentialPage.tsx`):**  
   - Calculator submits a full POST per calculation (good), but lacks instant side-by-side comparison of candidate capacities (e.g., 2 kWp vs 3 kWp vs 5 kWp optimal payback).  
   - `LocationsPotentialPage` uses only the 10 hardcoded `solar_assumptions_v1.json` multipliers (`1200–1600` fixed Y-axis domain in `line 57`, which would clip values outside `[1200, 1600]` if real irradiance exceeds 1600 kWh/kWp!).
4. **Accessibility & Telemetry:**  
   - Navigation relies cleanly on semantic `<button>` and `<nav>`, though charts (`Recharts`) lack `<figure>` / accessible summary descriptions (`aria-label` or screen-reader data summaries), and form inputs/error banners should ensure `aria-live="polite"` on async calculation failures.

---

## 7. Security and Data Protection

Inspected: `.gitignore` (`git diff .gitignore`, `git check-ignore -v`), `git ls-files`, `backend/.env` (key names only), `frontend/.env` (key names only), `backend/app/main.py`, `backend/app/core/config.py`, `SURYASETU_CODEBASE_FOR_CHATGPT.md` (metadata/scan).

### Confirmed Findings & Unresolved Risks
1. **[P0] `.gitignore` Working-Tree Regression (`M .gitignore`):**  
   - Evidence: `git diff .gitignore` shows 56 lines removed from `HEAD`, leaving only `__pycache__/`, `*.pyc`, `.venv/`, `venv/`, `.env`.  
   - `git check-ignore -v backend/data/raw/test.parquet backend/models/test.joblib backend/.env frontend/dist/ frontend/node_modules/` confirms only `backend/.env` is ignored; raw data, models, reports, `dist/`, and `node_modules/` are **exposed to accidental staging/commit**.
2. **[P0] Untracked Local Build/Snapshot Artifacts (`git status --short`):**  
   - Untracked in root: `SURYASETU_CODEBASE_FOR_CHATGPT.md` (`393,413` bytes), `backend/.cache/matplotlib/fontlist-v390.json`, `frontend/dist/`, `frontend/node_modules/`. Verified via regex search that `SURYASETU_CODEBASE_FOR_CHATGPT.md` contains no `.env` sections (`Select-String` returned 0 matches).
3. **[Verified Clean] Git Tracking History (`HEAD` `1cb63e4`):**  
   `git ls-files` confirms zero raw datasets, zero `.env` files, and zero `.joblib`/`.pkl` artifacts are committed in Git history; only `.gitkeep`, `.env.example`, and `data/public/*.json` are tracked.
4. **[Verified Clean] Credentials & Runtime Security:**  
   - `backend/.env` and `frontend/.env` contain only local paths, ports, log levels, and CORS origins—no API keys or secrets.  
   - `backend/app/main.py` sets `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, and masks unhandled exceptions behind a generic `500 {"detail": "Internal server error."}` without leaking tracebacks or raw consumer rows.

---

## 8. Prioritised Technical Roadmap

### P0 — Critical Correctness, Data Integrity & Compliance

1. **P0.1: Restore Complete `.gitignore` Protection Rules**
   - **Problem:** Working-tree `.gitignore` was truncated to 5 lines, leaving `backend/data/raw/*`, `backend/models/*`, `backend/reports/*`, `*.parquet`, `*.csv`, `*.joblib`, `node_modules/`, `frontend/dist/`, `.cache/`, and `.env.*` unignored.
   - **Affected files:** `.gitignore`
   - **Proposed solution:** Restore full exclusion rules from `HEAD` (`git checkout -- .gitignore` or equivalent comprehensive `.gitignore`) plus keep `.cache/` and `SURYASETU_CODEBASE_FOR_CHATGPT.md` (or remove temporary snapshot doc cleanly with user consent).
   - **Dependencies:** None.
   - **Risk of breaking existing features:** None.
   - **Measurable acceptance criteria:** `git check-ignore -v backend/data/raw/x.parquet backend/models/m.joblib backend/reports/r.md frontend/dist/index.html frontend/node_modules/x backend/.env` exits `0` and matches `.gitignore` rules for every path.

2. **P0.2: Preserve Official `train/` vs `val/` Competition Split & Select Models by WAPE**
   - **Problem:** `train.py` merges `train/` and `val/` files and re-splits randomly (`70/15/15`), and `_train_and_compare_target` / reconciliation ablation select models using `mae` rather than primary metric `wape`.
   - **Affected files:** `backend/ml/train.py`, `backend/eda/loader.py`, `backend/ml/evaluate.py`, `backend/tests/test_ml_pipeline.py`
   - **Proposed solution:** When `train/` and `val/` partitions exist on disk, fit strictly on `train/`, evaluate/select on official `val/` (asserting consumer disjointness across `train` vs `val` vs `test`), keeping 70/15/15 `make_consumer_splits` only as fallback when a single combined labeled file is supplied. Switch `best_model_name` selection and reconciliation gating (`reconciled_wape <= raw_wape + tol`) to **WAPE**, and report both WAPE ratio (`0.0700`) and WAPE % (`7.00%`) alongside MAE, RMSE, and $R^2$ in `training_report.md`.
   - **Dependencies:** P0.1 (ensure dataset safety first).
   - **Risk of breaking existing features:** Low–Medium (synthetic pytest uses single CSV fallback; add dedicated test verifying partitioned `train/` + `val/` + `test/` directory preservation).
   - **Measurable acceptance criteria:** Unit test with explicit `train/` + `val/` + `test/` directories proves `val_df` equals exact official `val/` consumers (`0` validation consumers in `train_df`), `test/` never accessed during training, and model winner matches minimum `val["wape"]`.

3. **P0.3: Fix `discom_analytics.py` Test-Split Exclusion, Capacity Counting & Month Grouping**
   - **Problem:** `get_discom_overview` loads `test/` rows, undercounts capacity via `s.mean() * len(s.unique())`, fails to normalize `bill_month` (`pstng_date_new`) to `YYYY-MM`, and lacks export-to-generation ratio.
   - **Affected files:** `backend/app/services/discom_analytics.py`, `frontend/src/pages/DiscomAnalyticsPage.tsx`, `frontend/src/pages/LandingPage.tsx`, `frontend/src/types/solar.ts`, `backend/tests/test_solar_calculator.py`
   - **Proposed solution:** Pass `include_test_split=False` to `load_raw_dataset`; normalize dates via `parse_bill_month_series` filtering null/empty months cleanly; compute installed capacity by deduplicating `(division, consumer_id)` first then summing; add `export_to_generation_pct`; replace unsupported "feeder-level" wording with "location/division-level" metrics.
   - **Dependencies:** None.
   - **Risk of breaking existing features:** Low (schema extension only if adding `export_to_generation_pct` as optional/computed field).
   - **Measurable acceptance criteria:** Unit test with synthetic multi-consumer dataset containing a `test/` split and identical capacities across consumers confirms `test/` exclusion, exact `sum(unique_consumer_capacity)`, chronological `YYYY-MM` ordering, and accurate export ratio.

4. **P0.4: Execute Real Dataset S5 Ingestion, EDA & Model Training (`pending` User Upload)**
   - **Problem:** `backend/data/raw/` has no Dataset S5 parquet/csv files, so all current ML artifacts and EDA reports are ungenerated.
   - **Affected files:** `backend/data/raw/` (gitignored), `backend/reports/eda/*`, `backend/reports/ml/*`, `backend/models/*.joblib`
   - **Proposed solution:** Once Dataset S5 is placed locally under `backend/data/raw/`, run `uv run python -m eda.run_eda` (updating `run_eda.py` to separate/flag unlabeled `test/` if present) and `uv run python -m ml.train`, inspect residual physics compliance, and benchmark all models.
   - **Dependencies:** P0.1, P0.2, P0.3, Dataset S5 download.
   - **Risk of breaking existing features:** None (additive runtime artifacts).
   - **Measurable acceptance criteria:** Genuine `training_report.md`, `model_comparison.json`, `audit_pipeline.joblib`, `simulation_pipeline.joblib`, and Stage 2 `<TeamID>_S5_predictions.csv` generated with real consumer-disjoint WAPE/MAE metrics.

---

### P1 — High-Impact Accuracy & Core Functionality Improvements

5. **P1.1: Canonical Category & Location Mapping Between Calculator and ML Pipeline B**
   - **Problem:** `solar_calculator.py` sends lowercase slugs (`"bhubaneswar"`) and UI display labels (`"Domestic LT (Residential)"`) to `simulate_prospective_solar`, risking unknown-category (`-1`) encoding mismatches against Dataset S5 categories.
   - **Affected files:** `backend/app/services/solar_calculator.py`, `backend/ml/predict.py`, `data/public/` (category mapping table once EDA inspects Dataset S5 categories)
   - **Proposed solution:** Store canonical observed category/location vocabularies and normalization map inside saved model metadata (`artifact["schema_vocab"]`) and map UI tariff/location inputs cleanly before ML inference, warning if an unseen category fallback occurs.
   - **Dependencies:** P0.4 (Dataset S5 category inspection via EDA).
   - **Risk of breaking existing features:** Low.
   - **Measurable acceptance criteria:** `simulate_prospective_solar` receives verified Dataset S5 category strings (`0` silent mismatches on supported locations/tariffs).

6. **P1.2: Upgrade ML Preprocessing & Add Linear/Ridge Regression Baselines**
   - **Problem:** `OrdinalEncoder` imposes arbitrary alphabetical numeric order for `RandomForest`/`GradientBoosting` and leaves `LightGBM` without explicit `categorical_feature` flags; no Linear/Ridge Regression baseline exists for comparison.
   - **Affected files:** `backend/ml/modeling.py`, `backend/ml/train.py`, `backend/tests/test_ml_pipeline.py`
   - **Proposed solution:** Replace `OrdinalEncoder` with `OneHotEncoder(handle_unknown="ignore")` for Linear/Ridge, RF, and GB pipelines (plus clean numeric scaling inside Ridge `Pipeline`); configure LightGBM `categorical_feature` natively using pandas `"category"` dtype or column indices; add `Ridge(alpha=1.0)` to `CANDIDATE_MODELS`.
   - **Dependencies:** P0.2.
   - **Risk of breaking existing features:** Low–Medium (`joblib` artifact format version bump).
   - **Measurable acceptance criteria:** Ridge, LightGBM, RF, GB, and CatBoost all train and score cleanly across `pytest` and Dataset S5 validation with zero artificial integer ordering on categoricals.

7. **P1.3: Satellite Solar Irradiance & PV Physics Integration (Open-Meteo / PVGIS / NASA POWER)**
   - **Problem:** Current yield relies on static `solar_assumptions_v1.json` weights without real GHI/GTI, ambient temperature, panel tilt/azimuth, or BOS system losses.
   - **Affected files:** `backend/app/services/irradiance_service.py` (new), `data/public/odisha_locations_v1.json` (new geocoded cache), `backend/app/schemas/calculator.py`, `backend/app/services/solar_calculator.py`, `backend/ml/features.py`
   - **Proposed solution:** Implement cached Odisha location coordinates + offline-first monthly/climatological GHI, DNI, DHI, GTI, temperature (`T2M`), and wind speed sourced from Open-Meteo Solar Radiation API (cross-checked against PVGIS/NASA POWER), optional `tilt_deg`/`azimuth_deg`/`shading_factor` calculator fields, and PVWatts-style cell-temperature derating in both physics fallback and ML features.
   - **Dependencies:** None for fallback path; P0.4 for ML feature retraining.
   - **Risk of breaking existing features:** Low (existing request JSON remains 100% backward compatible via defaults; cached irradiance preserves `<500 ms` latency & offline test determinism).
   - **Measurable acceptance criteria:** Calculator API latency remains `<500 ms`, all location/tilt scenarios vary monotonically and physically with Open-Meteo/PVGIS data, and source provenance is explicitly returned.

8. **P1.4: Connect Live Backend Deployment URL for Shared Web Hosting (`VITE_API_BASE_URL`)**
   - **Problem:** `solarApi.ts` hardcodes relative `/api/v1/...` paths while `vercel.json` only hosts static Vite assets, forcing shared Vercel previews into Demo Mode.
   - **Affected files:** `frontend/src/api/solarApi.ts`, `frontend/.env.example`, `docs/DEPLOYMENT.md`
   - **Proposed solution:** Introduce `import.meta.env.VITE_API_BASE_URL` prefix cleanly (default `""` for local Vite proxy), and document free/tier-appropriate FastAPI deployment (Render/Railway/Fly/HuggingFace Spaces + CORS configuration) alongside Vercel frontend.
   - **Dependencies:** None.
   - **Risk of breaking existing features:** Very low (`""` preserves Vite dev proxy untouched).
   - **Measurable acceptance criteria:** Production build with `VITE_API_BASE_URL=https://<api>` routes live `/api/v1/solar/calculate` calls instead of falling back to Demo Mode.

---

### P2 — Important Product & UX Improvements

9. **P2.1: Multi-Capacity Sizing Comparison & Roof/Load Optimizer in Calculator**
   - **Problem:** Households currently evaluate one `proposed_capacity_kw` at a time without seeing side-by-side payback/subsidy jumps (e.g., 2 kW vs 3 kW subsidy sweet spot).
   - **Affected files:** `frontend/src/pages/CalculatorPage.tsx`, optional backend helper endpoint
   - **Proposed solution:** Add recommended vs custom vs max-subsidy (3 kWp) quick-comparison strip once calculated.
   - **Risk / Acceptance:** Low risk; increases adoption usability directly under Problem 5 "Consumer Usability & Personalized Recommendation Quality".

10. **P2.2: Fix Dynamic Y-Axis Domain on `LocationsPotentialPage.tsx` & URL Hash Navigation**
    - **Problem:** Hardcoded `domain={[1200, 1600]}` in `LocationsPotentialPage.tsx` (`line 57`) clips values if satellite/ML yields exceed `1600` kWh/kWp; `App.tsx` lacks browser history sync.
    - **Affected files:** `frontend/src/pages/LocationsPotentialPage.tsx`, `frontend/src/App.tsx`
    - **Proposed solution:** Switch Y-axis to `domain={['auto', 'auto']}` (or `[0, 'dataMax + 150']`) and synchronize `PageId` with `window.location.hash`.

11. **P2.3: Calendar Empty-Date Handling in `ml/features.py` & `eda/run_eda.py` Split Isolation**
    - **Problem:** Empty `pstng_date_new` in 2 Stage-2 test rows currently defaults to month `6` (`features.py` line 33), and `eda/run_eda.py` loads `test/` rows by default without labeling/filtering them out of target statistics.
    - **Affected files:** `backend/ml/features.py`, `backend/eda/run_eda.py`, `backend/eda/checks.py`
    - **Proposed solution:** Add `is_missing_bill_month` indicator or impute missing posting date using consumer/global median month rather than hardcoded June monsoon (`6`); update `eda/run_eda.py` to report `train+val` labeled distributions separately from unlabeled `test/` row counts.

---

### P3 — Optional Enhancements

12. **P3.1: Accessibility & Bundle Optimization**
    - Add `aria-live="polite"` error regions, screen-reader summary captions on Recharts SVGs, and check Recharts tree-shaking (`BarChart` chunk is `396.63 kB` / `109.01 kB` gzip).
13. **P3.2: Consumer Report Export Polish (`ConsumerReportsPage.tsx`)**
    - Add downloadable JSON/CSV alongside print view with full provenance timestamp and assumption version stamps.

---

## 9. Current Verification Status

All verification commands below were executed fresh during this Phase 1 read-only audit (`2026-12-09`) with zero source modifications.

### Verified Passing (on Local Scaffold & Synthetic Fixtures)
| Check | Command Executed | Observed Result |
|---|---|---|
| **Backend Linter** | `cd backend; uv run --offline ruff check .` | **Passed** (`All checks passed!`) |
| **Backend Automated Test Suite** | `cd backend; uv run --offline pytest` | **23 passed, 1 Starlette `httpx` deprecation warning in 101.25s** (`test_eda_pipeline.py` ×3, `test_end_to_end_audit.py` ×4, `test_health.py` ×3, `test_ml_pipeline.py` ×5, `test_solar_calculator.py` ×8) |
| **Frontend Type Check** | `cd frontend; npm.cmd run typecheck` (`tsc --noEmit`) | **Passed** (exit code `0`) |
| **Frontend Production Build** | `cd frontend; npm.cmd run build` (`tsc --noEmit && vite build`) | **Passed** (exit code `0`, `460 modules transformed`, built in `1.98s`) |
| **Git History & Env Cleanliness** | `git ls-files` & env key scan | **Passed** (no raw datasets, `.joblib` weights, or secrets committed in `HEAD` `1cb63e4`) |

### Verified Failing / Confirmed Defects
| Finding | Verification Command / Source Proof | Status |
|---|---|---|
| **`.gitignore` Regression** | `git diff .gitignore` & `git check-ignore -v backend/data/raw/test.parquet backend/models/test.joblib frontend/dist/ frontend/node_modules/` | **CONFIRMED DEFECT** — only `.env` ignored in working tree; raw data, models, `dist/`, and `node_modules/` are currently unignored. |
| **Official Split Override & MAE Selection** | Source inspection `backend/ml/train.py` (`lines 91–92, 117–120, 219–255`) | **CONFIRMED DEFECT** — combines `train/` + `val/` before random re-split; selects best model via MAE instead of WAPE. |
| **DISCOM Capacity & Month Bugs** | Source inspection `backend/app/services/discom_analytics.py` (`lines 58, 69, 80`) | **CONFIRMED DEFECT** — includes `test/` split, computes capacity as `mean * n_unique`, unparsed posting dates, missing export ratio. |

### Not Executed
- `uv run python -m eda.run_eda` against real Dataset S5 (cannot run: `backend/data/raw/` empty).
- `uv run python -m ml.train` against real Dataset S5 (cannot run: `backend/data/raw/` empty).
- `uv run python -m ml.submit --team-id <TEAM_ID>` against real test split (cannot run: `backend/data/raw/` and `backend/models/` empty).
- Live Playwright/browser end-to-end click-through against running FastAPI + Vite dev servers (`netstat` confirmed ports `8000` and `5173` are not currently running).

### Cannot Verify (Pending External Data / Deployment)
- Actual Dataset S5 column values, category vocabularies (`location`, `tariff`, `phase`), unit confirmation for `installed_capacity`, and real WAPE / MAE / RMSE / $R^2$ generalization accuracy.
- Conservation identity `(G - C) - (E - I) = 0` adherence percentage on actual DISCOM consumer bills.
- Live Vercel URL API connectivity (no remote FastAPI host exists in `vercel.json` / `.env`).
