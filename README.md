# SuryaSetu (ସୂର୍ଯ୍ୟସେତୁ): rooftop solar, worked out for Odisha homes

**Competition:** Odisha Energy Innovation Hackathon 2027, Problem 5 (Rooftop Solar Adoption Acceleration Platform)

A household answers three questions from its electricity bill. SuryaSetu returns:

- the **best system size** for the home, picked by a sizing optimiser rather than a rule of thumb
- the **cost after both subsidies**: PM Surya Ghar central assistance plus the Odisha state top-up (OASBY)
- the **new monthly bill**, calculated under OERC's FY 2026-27 tariff and April–March net-metering settlement
- **payback, return and 25-year value** in cautious, expected and hopeful cases
- **the steps to apply** on the national portal, before the subsidy window closes on 31 March 2027

DISCOM planners get division-level analytics, and judges can trace every number to a published rule or a stated assumption.

## Run it

You need **Node.js 22** and **uv** (uv installs Python 3.12 for you). Full step-by-step instructions for Windows, macOS and Linux are in [TEAM_SETUP_INSTRUCTIONS.md](TEAM_SETUP_INSTRUCTIONS.md).

```bash
# one-time
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env
cd backend && uv sync && uv run python -m scripts.bootstrap_demo   # synthetic data + trained practice model (~1 min)
cd ../frontend && npm install

# every time: two terminals
cd backend  && uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
cd frontend && npm run dev                                          # open http://127.0.0.1:5173
```

## What is real and what is not

| Part | Status |
|---|---|
| OERC tariff slabs, fixed charge, 4% duty | Published FY 2026-27 rates (unchanged from FY 2025-26 per OERC order of 24.03.2026) |
| Net metering | April–March settlement, monthly carry-forward, year-end lapse, 90% generation cap (OERC net-metering order) |
| Subsidies | Central ₹30,000/kW up to 2 kW + ₹18,000 for the 3rd kW (max ₹78,000); Odisha ₹25,000/kW up to 2 kW + ₹10,000 for the 3rd kW (max ₹60,000) |
| Installed cost, yields, tariff escalation | Stated assumptions, editable in `data/public/solar_assumptions_v2.json` |
| **Synthetic dataset and the model trained on it** | **Not real.** Generated with the Dataset S5 schema so the pipeline can be built and demonstrated. Every screen that uses it says so. Retrain on Dataset S5 before quoting any accuracy. |

## Documentation

| Document | What it covers |
|---|---|
| [WHATS_NEW.md](WHATS_NEW.md) | Everything that changed in this version and why |
| [TEAM_SETUP_INSTRUCTIONS.md](TEAM_SETUP_INSTRUCTIONS.md) | Install and run, step by step, plus using the real dataset |
| [docs/DEMO_GUIDE.md](docs/DEMO_GUIDE.md) | A 3-minute demo script for the judges |
| [docs/TECHNICAL_METHODOLOGY.md](docs/TECHNICAL_METHODOLOGY.md) | Billing, net metering, subsidy, sizing optimiser and ML maths |
| [docs/MODEL_EVALUATION_REPORT.md](docs/MODEL_EVALUATION_REPORT.md) | Evaluation protocol and current (synthetic) results |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | System design |
| [docs/API.md](docs/API.md) | API endpoints |
| [docs/DATA_DICTIONARY.md](docs/DATA_DICTIONARY.md) | Dataset S5 fields, public rule files, synthetic dataset |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | Production deployment and the data-compliance checklist |
| [docs/history/](docs/history/) | Earlier audits and working notes |

## Data confidentiality and AI disclosure

- **No challenge data in Git.** `.gitignore` excludes `backend/data/raw/`, `backend/data/synthetic/`, `backend/models/`, `backend/reports/`, `*.parquet`, `*.csv`, `*.joblib` and `.env` files. Check `git status` before every commit.
- **Never** upload Dataset S5 or extracts of it to any AI tool (Terms clauses 8.5, 8.9, 9.1, 9.4). Delete the data and trained weights by **31 January 2027**.
- **AI assistance:** the scaffolding was built with Antigravity. This version (rules update, ML pipeline changes, synthetic data generator, frontend redesign, tests and docs) was produced with **Claude (Anthropic)**. No hackathon data was shared with either tool. Declare both in the Stage 2 technical note.
