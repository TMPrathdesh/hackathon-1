# System Architecture — SuryaSetu

## 1. High-Level Design

SuryaSetu separates **statistical energy forecasting** (Python ML engine), **statutory regulatory & financial math** (deterministic FastAPI services), and **interactive visualization** (React + TypeScript + Recharts) across clean service boundaries.

```text
+-----------------------------------------------------------------------+
|  React 18 + TypeScript + Vite 6 + Tailwind CSS v4 + Recharts 2        |
|  10 Pages: Landing, Dashboard, 4-Step Calculator, Generation,         |
|            Financials, Subsidy, Locations, Reports, DISCOM, Methods   |
|  * Zero tariff/subsidy math in browser; calls FastAPI via /api proxy  |
+-----------------------------------+-----------------------------------+
                                    | HTTP/JSON (Vite Proxy -> :8000)
                                    v
+-----------------------------------------------------------------------+
|  FastAPI Backend (Python 3.12)                                        |
|  - Security Headers Middleware + Strict CORS + Pydantic Validation    |
|  - /health                                                            |
|  - /api/v1/solar/rules                                                |
|  - /api/v1/solar/bill-preview                                         |
|  - /api/v1/solar/calculate                                            |
|  - /api/v1/solar/discom-overview                                      |
+-------------------+-------------------------------+-------------------+
                    |                               |
                    v                               v
+-----------------------------------+   +-------------------------------+
|  Deterministic Domain Core        |   |  Dual-Mode ML Engine (backend/ml)
|  - tariff_engine.py (OERC slabs)  |   |  - Pipeline A: Audit Mode     |
|  - subsidy_engine.py (PM Surya    |   |    (hidden-test keys + import/|
|    Ghar CFA, strict eligibility)  |   |     export -> solar_gen)      |
|  - financial_engine.py (10/25 yr) |   |  - Pipeline B: Prospective    |
|  - config_loader.py               |   |    Simulation (no import/exp) |
+-------------------+---------------+   +---------------+---------------+
                    |                                   |
                    v                                   v
      data/public/*.json (Tracked)          backend/data/raw/* (Gitignored)
      - odisha_tariffs_v2025_26.json        backend/models/*   (Gitignored)
      - pm_surya_ghar_v2025.json            backend/reports/*  (Gitignored)
      - solar_assumptions_v1.json
```

---

## 2. Core Architectural Decisions

1. **Dual-Mode ML Separation (No Post-Solar Leakage):**
   - **Pipeline A (`audit_pipeline.joblib`):** Uses hidden-test available features (`installed_capacity`, `sanctioned_load`, `import_units`, `export_units`, `location`, `bill_month`, `tariff`, `phase`) to generate `<TeamID>_S5_predictions.csv` (`pred_solar_gen_kwh`).
   - **Pipeline B (`simulation_pipeline.joblib`):** Strictly forbids `import_units` and `export_units` from features (`build_simulation_features`), predicting `specific_yield` (P10/P50/P90) and `self_consumption_ratio` from pre-solar household inputs.
   - **Graceful Baseline Fallback:** When `simulation_pipeline.joblib` is absent (e.g., before portal data onboarding), `solar_calculator.py` falls back to `data/public/solar_assumptions_v1.json` and flags `generation_source = "public_irradiance_baseline_assumption"`.
2. **Deterministic Regulatory Core (Zero LLM Billing Math):**
   - OERC telescopic tariffs, fixed charges, 4% electricity duty, net-metering carry-forward, and PM Surya Ghar CFA subsidies are encoded in versioned JSON files (`data/public/`) and executed deterministically.
3. **Security & Privacy Controls:**
   - Masked portal data is read strictly read-only (`eda/loader.py`), never logged verbatim, never returned row-by-row in API responses, and excluded from Git via `.gitignore`.
   - FastAPI enforces explicit `CORS_ORIGINS`, Pydantic input bounds (`gt=0`, `Literal["1-Phase", "3-Phase"]`), and security response headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`) plus sanitized `500` responses without stack trace leakage.
