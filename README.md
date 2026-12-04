# SuryaSetu — Odisha Rooftop Solar Intelligence Platform

**Competition:** Odisha Energy Innovation Hackathon 2027 (Problem 5: Rooftop Solar Adoption Acceleration Platform)  
**Organised by:** PanIIT Alumni India · **Powered by:** Government of Odisha & Tata Power

SuryaSetu combines a **dual-mode ML forecasting engine** (LightGBM, CatBoost, Random Forest, Gradient Boosting + TreeSHAP), a **deterministic OERC retail tariff & net-metering engine**, verified **PM Surya Ghar CFA subsidy rules**, and a **10-page React + TypeScript SaaS dashboard** with an explicit **Demo Mode** that runs without restricted utility data.

---

## Documentation Index

| Document | Purpose |
|---|---|
| [Architecture](docs/ARCHITECTURE.md) | System boundaries, dual-mode ML vs. deterministic core, security & privacy controls |
| [API Reference](docs/API.md) | FastAPI endpoints, request/response schemas, status codes, curl/PowerShell examples |
| [Model Evaluation Report](docs/MODEL_EVALUATION_REPORT.md) | Evaluation protocol, metrics (WAPE, MAE, RMSE, R²), conservation check, current dataset status |
| [Data Dictionary](docs/DATA_DICTIONARY.md) | Portal `rooftop_solar_monthly` keys/fields, OERC/MNRE config schemas, unit caveats |
| [Technical Methodology](docs/TECHNICAL_METHODOLOGY.md) | Conservation equation $G - C = E - I$, telescopic slab inversion, 25-year cashflow math |
| [Installation Guide](docs/INSTALLATION.md) | Step-by-step Windows PowerShell setup (`uv` + Python 3.12 + Node 22 `npm.cmd`) |
| [Demo Guide](docs/DEMO_GUIDE.md) | Running Demo Mode offline/without restricted data + 3-minute live demo script |
| [Deployment Guide](docs/DEPLOYMENT.md) | Production deployment checklist, reverse proxy, NDA & 31 Jan 2027 data deletion rules |
| [Development Roadmap](DEVELOPMENT_ROADMAP.md) | Implementation phases and hackathon milestone schedule |

---

## Quickstart (PowerShell)

```powershell
# 1. Create local env files
Copy-Item "backend\.env.example" "backend\.env"
Copy-Item "frontend\.env.example" "frontend\.env"

# 2. Backend (Terminal 1)
Set-Location backend
uv sync
uv run pytest
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# 3. Frontend (Terminal 2)
Set-Location frontend
npm.cmd install
npm.cmd run dev
```

Open `http://127.0.0.1:5173`. Without the restricted portal dataset, the platform runs cleanly in **Demo Mode** (clearly labeled) using deterministic OERC/PM Surya Ghar rules and public Odisha baseline irradiance assumptions.

---

## Data Confidentiality & AI Tool Disclosure

- **Zero Challenge Data in Git:** `.gitignore` strictly excludes `backend/data/raw/*`, `data/raw/*`, `backend/data/processed/*`, `backend/models/*`, `backend/reports/*`, `*.parquet`, `*.csv`, `*.xlsx`, and `.env*` secrets.
- **Compliance (Terms Clauses 8.5, 8.9, 9.1, 9.4):** Never commit masked utility data or upload raw/extracted utility records to public AI tools. Delete all challenge data and trained model weights upon organizer request or by **31 January 2027**.
- **AI Assistance Disclosure:** This repository's scaffolding, documentation, and unit tests were developed with AI coding assistance (`Antigravity`); zero restricted hackathon data was uploaded or used.
