# Architecture

```text
Browser: React 18 + TypeScript + Vite 6 + Tailwind CSS v4 + Recharts
  Pages: Calculator (live estimate) | Your plan | Subsidy and how to apply | For DISCOMs | How we calculate
  Hash routes (#/plan?city=...&amount=...) make every plan shareable and printable.
  No tariff or subsidy maths in the browser. If the API is unreachable, bundled samples
  (src/data/*.json, real API responses) are shown under a "saved sample" banner.
        |  /api and /health via the Vite proxy (dev) or a reverse proxy (production)
        v
FastAPI (Python 3.12)
  CORS allow-list, Pydantic validation, security headers, sanitised 500s
  /api/v1/solar: rules | locations | model-card | discom-overview | bill-preview | calculate
        |                                          |
        v                                          v
Deterministic core (app/services)          ML engine (backend/ml)
  config_loader: versioned rule files        features: physics prior, category alignment, W to kW
  tariff_engine: slabs, Apr-Mar net metering train: Pipeline A (audit) + B (simulation),
  subsidy_engine: central + Odisha + ULA       WAPE selection, baseline competes, ensemble,
  financial_engine: payback, IRR, NPV, LCOE    official splits, model card
  solar_calculator: seasons, sizing           predict: cached, batched across candidate sizes
    optimiser, scenarios, notices            submit / score_submission: Stage 2 file
  discom_analytics: real > synthetic > demo
        |                                          |
        v                                          v
data/public/*.json (tracked, public)       backend/data/raw/      Dataset S5 (git-ignored)
  odisha_tariffs_v2026_27.json             backend/data/synthetic/ labelled stand-in (git-ignored)
  pm_surya_ghar_v2026.json                 backend/models/        *.joblib + model_card.json (git-ignored)
  solar_assumptions_v2.json                backend/reports/       EDA, training, submissions (git-ignored)
  pvgis_monthly_yield.json (optional)
```

## Decisions

1. **Rules are code plus data, not AI.** Bills, net metering and subsidies are deterministic functions of versioned JSON, each with listed sources. ML only estimates generation and self-use.
2. **Two pipelines, no leakage.** Pipeline B never sees import/export columns, and an assertion enforces it. Pipeline A is used only where those readings exist (existing consumers, the Stage 2 file).
3. **The data source is always visible.** Where analytics come from is resolved in this order: real data, then synthetic, then demo. Models carry their training data source, so synthetic results can never be presented as real.
4. **Graceful degradation.** No model: public baseline. No PVGIS file: documented yields. No backend: labelled samples.
5. **Privacy.** The calculator asks for no personal identifiers and stores nothing. Dataset S5 is read-only and never logged row by row or returned by the API.
