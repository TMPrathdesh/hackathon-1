# Demo Guide — SuryaSetu

## 1. Running Without the Restricted Hackathon Dataset (Demo Mode)

SuryaSetu works immediately **without** any masked DISCOM data in `backend/data/raw/`:
- **Backend Calculator (`/api/v1/solar/calculate`):** Runs full deterministic OERC FY 2025–26 tariffs, PM Surya Ghar CFA subsidies, and 25-year financial scenarios using public Odisha irradiance & market assumptions (`solar_assumptions_v1.json`) and transparently tags `generation_source: "public_irradiance_baseline_assumption"`.
- **DISCOM Analytics (`/api/v1/solar/discom-overview`):** Returns clearly labeled `mode: "demo"` synthetic division/monthly aggregates (`[Demo Mode Sample]` badge in UI).
- **Frontend Demo Mode (`Demo Data` button):** If the backend is stopped or the user clicks **Demo Data** in the navbar, a prominent yellow `[DEMO MODE]` banner appears so illustrative sample numbers are never mistaken for live portal results.

---

## 2. 3-Minute Live Jury Demo Script

1. **Landing Page (`0:00–0:30`):** Highlight SuryaSetu's architectural separation of verified OERC/PM Surya Ghar policy rules from ML forecasting and assumptions.
2. **4-Step Calculator (`0:30–1:30`):**
   - Step 1: Select `Bhubaneswar` + `Domestic LT (Residential)`.
   - Step 2: Switch to **Monthly Bill (₹)** and enter `₹1,537` (`3 kW`, `1-Phase`) — show FastAPI deterministic ₹-to-kWh inversion (`~300 kWh`).
   - Step 3: Set capacity to `3 kWp`, roof area `350 sq ft` → submit to FastAPI.
   - Step 4: Toggle **Conservative / Expected / Optimistic** scenarios; highlight `₹78,000` PM Surya Ghar subsidy, net investment, payback period, and 25-year cumulative cashflow curve.
3. **Regulatory Guardrail Demo (`1:30–2:00`):** Switch category to `Commercial` (`General Purpose LT`) and `6 kWp` on `1-Phase / 4 kW` load — show subsidy dropping strictly to `₹0` (never invented) and real-time OERC load/phase/roof warnings triggering.
4. **Consumer Report & DISCOM Analytics (`2:00–2:40`):** Open **Reports** (`Print / Save PDF` + `Export JSON`), **Locations** across Odisha cities, and **DISCOM** division peak-offset & export overview.
5. **Methodology & Data Hygiene (`2:40–3:00`):** Show dual-mode ML design (Audit vs. Prospective Simulation), conservation identity check, and `.gitignore` exclusion of raw data & weights.
