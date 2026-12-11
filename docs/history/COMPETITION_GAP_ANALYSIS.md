> **Historical note (11 Dec 2026):** this document describes the earlier version of SuryaSetu. Several findings below are now fixed. See WHATS_NEW.md in the project root for the current state.

# Competition-Driven Technical Audit & Gap Analysis — SuryaSetu

**Target Problem:** Problem 5 — Rooftop Solar Adoption Acceleration Platform  
**Competition:** Odisha Energy Innovation Hackathon 2027 (PanIIT Odisha Summit 2027)  
**Audit Date:** 3 December 2026  
**Sources Reviewed:** Official *Applicant Guide* (23 pp.), *Applicant Brief* (5 pp.), *Data Guide* (16 pp.), *NDA* (1 p.), *Terms and Conditions* (6 pp.), and the full `odisha-solar-hackathon` codebase.

---

## 1. Official Competition Requirements & Precedence Check

Where working notes differ from official hackathon PDFs, the **official documents govern**:

1. **Overall Judging Rubric (100 Marks — Applicant Guide p. 4, Applicant Brief p. 5, Terms §6.3):**
   - Problem Understanding & Industry Relevance: **15**
   - Innovation & Originality: **15**
   - Technical Feasibility & Performance: **20**
   - Impact, Scalability & Commercial Viability: **30** (*requires who pays, cash flow, ROI, IRR, payback, MVP cost, pilot-to-state scaling*)
   - Economic Viability & Adoption Readiness: **15** (*realistic cost/savings/payback and real user adoption*)
   - Security, Privacy & Responsible AI: **5** (*data protection, explainability, human in charge*)
2. **Appendix 5 Problem-Specific Criteria (Applicant Guide p. 19):**
   - *Generation & Consumption Estimation Accuracy:* Monthly solar generation & gross consumption for held-out consumers vs. real bills.
   - *Financial Assessment:* Monthly bill savings & export credit via consumer's tariff; named public sources & stated assumptions for cost/subsidy/payback.
   - *Consumer Usability & Experience:* **Task test — time and questions needed to reach an answer.**
   - *Adoption Potential:* Addresses trust & net-metering understanding; **clear next step to the utility's application process**.
   - *Personalised Recommendation Quality:* Capacity suitability for consumption, load, and phase.
   - *Net-Metering Calculator:* Monthly import, export, net units, and resulting bill verified against real bills.
   - *Technical Feasibility & Scalability:* Tested across consumer categories, tariffs, phases, capacities, and locations.
   - *Data Integration & Solution Architecture:* Use of billing, capacity, tariff, phase, load, and location data; named external data (e.g., public irradiance).
   - *Security, Privacy & Responsible Data Use:* Minimal data collected; masked/secured; **clear consent**.
3. **Dataset S5 & Stage 2 Submission Rules (Data Guide p. 2, 10, 12, 14, 16; Terms §§3–9):**
   - Dataset: `rooftop_solar_monthly.parquet` (`11,869` bills, `1,100` existing solar consumers only, Oct 2025 – Sep 2026, split 70/15/15 by consumer).
   - Keys: `cons_code`, `pstng_date_new` (**empty in 2 test rows — must stay empty**).
   - Target in train: `tot_sol_gen_units_kwh` (both `tot_sol_gen_units_kwh` and `gross_consumption` withheld in `test/`).
   - Submission file: `<TeamID>_S5_predictions.csv` (`cons_code,pstng_date_new,pred_solar_gen_kwh`), **1,732 distinct keys** deduplicated from 1,761 test rows.
   - Primary metric: **WAPE** (lower is better; baseline ~0.07 due to repeating keys with different hidden values); **MAE (kWh)** also reported.
   - Data caveat: `installed_capacity` unit is **UNCONFIRMED** (probably kWp).
   - Deliverables & Deadlines: **Stage 1 (15 Dec 2026)** = signed NDA + 6-slide deck (official template); **Stage 2 (3 Jan 2027)** = code-only GitHub repo, `<TeamID>_S5_predictions.csv`, final deck, 3-minute demo video, technical note (declaring OSS & AI tools). Delete data & model weights by 31 Jan 2027.

---

## 2. System & Codebase Audit Findings

### What Works Well Today
- **Deterministic OERC & PM Surya Ghar Core:** `tariff_engine.py`, `subsidy_engine.py`, and `financial_engine.py` compute exact FY 2025–26 OERC telescopic slabs, 4% electricity duty, ₹-to-kWh monotonic inversion, 12-month carry-forward net metering, strict residential-only PM Surya Ghar CFA (`₹30k/₹18k/₹78k` cap, `₹0` for commercial), and 25-year payback, ROI, IRR (`18.21%` verified on 3 kWp sample), and LCOE (`₹1.91/kWh`). Verified by 23 passing `pytest` cases and live HTTP `200` probe (`129 ms`).
- **Leakage-Free Dual-Mode ML Architecture:** `ml/splits.py`, `ml/features.py`, `ml/physics_constraints.py`, `ml/train.py`, `ml/predict.py`, and `ml/submit.py` cleanly separate Audit Mode (Pipeline A) from Prospective Simulation (Pipeline B, forbidding `import_units`/`export_units`), include TreeSHAP, and preserve `YYYY-MM-DD` / empty test dates in `<TeamID>_S5_predictions.csv`.
- **Frontend Build & Security Hygiene:** React 18 + TypeScript + Vite 6 + Tailwind CSS v4 + Recharts builds cleanly with zero chunk warnings (`npm.cmd run build`), enforces `nosniff` / `DENY` / strict CORS, labels Demo Mode transparently, and excludes `backend/data/`, `backend/models/`, `backend/reports/`, and `.env*` via `.gitignore`.

### Verified Bugs, Gaps & Weaknesses
1. **[CRITICAL BLOCKER] Portal `Dataset S5` Missing & Untrained Real Models (`backend/data/raw/`, `backend/models/`):** Only `.gitkeep` exists. No real-data EDA, no real WAPE/MAE validation, and no `TEAM*_S5_predictions.csv` exist yet.
2. **[CRITICAL BUG] `discom_analytics.py` Live Aggregation Defects (`backend/app/services/discom_analytics.py:58,69,80`):**
   - Line 58 loads `test/` alongside `train/` because `include_test_split=False` is omitted.
   - Line 80 computes `s.mean() * len(s.unique())` for `capacity_kwp`—producing `3.0 kWp` instead of `300.0 kWp` if 100 consumers share a 3 kWp rating!
   - Line 69 groups by raw `bill_month` string (`pstng_date_new`), which aggregates by individual day instead of `YYYY-MM` month.
3. **[HIGH] ML Inference Category Mismatch & Model Selection Metric (`solar_calculator.py:205`, `ml/train.py:130`):**
   - `solar_calculator.py:205` passes `tariff=tariff_plan.display_name` (`"Domestic LT (Residential)"`) to `simulate_prospective_solar` alongside lowercase `location="bhubaneswar"`, risking unseen-category encoding (`-1`) once trained on portal strings.
   - `ml/train.py` picks best models by **Val MAE**, whereas Data Guide p. 14 states **WAPE** is the primary Problem 5 metric.
   - `installed_capacity` units (`kWp` vs `W`) are marked `UNCONFIRMED` in Data Guide p. 10; `ml/train.py` currently assumes kWp (`specific_yield > 250` filter) without verifying unit scale during EDA.
4. **[HIGH] Missing Real Public Irradiance Dataset (`data/public/solar_assumptions_v1.json`):** Uses static 10-city reference multipliers rather than cited **PVGIS / NASA POWER** monthly GHI/yield records across Odisha circles/divisions (Appendix 5 criterion: *"any outside data, such as public irradiance, is named"*).
5. **[HIGH] Missing Stage 1 / Stage 2 Deliverables & Commercial Business Case:** No 6-slide Stage 1 deck (due 15 Dec 2026), no DISCOM commercial viability model (who pays, MVP cost, CAC/LTV, utility ROI/IRR), no 3-minute demo video, and `git` CLI is not installed locally yet.
6. **[MEDIUM] UX & Appendix 5 Adoption Gaps (`CalculatorPage.tsx`, `Navbar.tsx`, `KpiSummaryStrip.tsx`):**
   - 4-step wizard adds clicks before showing an initial answer (risking the Appendix 5 *time & questions* task test); clicking tab `04` directly after editing Step 1–3 inputs shows stale/demo results without a "stale inputs — click Calculate" warning.
   - `CalculatorPage.tsx` Step 4 lacks an inline **plain-language net-metering explainer**, **clear privacy/consent notice**, and **direct `pmsuryaghar.gov.in` / DISCOM application link** (currently split onto `UserDashboardPage` and `SubsidyInfoPage`).
   - 10 top-level tabs in `Navbar.tsx` create cognitive load for first-time homeowners; `KpiSummaryStrip.tsx` omits the newly computed `IRR` and `LCOE`.
7. **[MEDIUM] Missing Automated Frontend UI/Accessibility Tests:** `frontend/` has `tsc --noEmit` and `vite build`, but zero Vitest/Playwright DOM, mobile-viewport, or ARIA tests.
8. **[LOW] Production Hardening:** No API rate limiting and no `Dockerfile` / `docker-compose.yml`.

---

## 3. User Journey Simulations

### Journey A — Household User
*Open app → Understand product → Enter bill → Calculate → Compare scenarios → Understand investment → Obtain report*
- **Friction Observed:**
  1. Landing CTA leads to Step 1 of a 4-step wizard (`Property & Tariff` → `Usage & Load` → `Capacity & Roof` → `Results`), requiring >=4 clicks across 3 screens before seeing an answer.
  2. Default `Demo Mode` banner stays visible even when the API is live until the user submits Step 3; if they jump directly to tab `04`, they see demo values rather than their edited inputs.
  3. Step 4 displays savings, subsidy, and charts clearly, but forces the homeowner to visit `Financials` to see IRR/LCOE, `Subsidy` for `pmsuryaghar.gov.in` instructions, and `Reports` to print—splitting the "trust + next step" journey across 4 pages.

### Journey B — DISCOM Administrator
*Open dashboard → Examine adoption → Inspect geography → Understand imports/exports → Identify planning opportunities*
- **Friction Observed:**
  1. `DiscomAnalyticsPage.tsx` renders division and monthly export charts cleanly in Demo Mode, **but currently lacks transformer/feeder hosting-capacity flags or net-export ratio indicators** (e.g., divisions where daytime export > 60% of generation) and lacks tariff-category breakdown (`Domestic` vs `Commercial`).
  2. When live `rooftop_solar_monthly.parquet` is loaded, `discom_analytics.py`'s `s.mean() * len(s.unique())` bug and `test/` inclusion would corrupt live capacity totals until fixed.

### Journey C — Technical Evaluator
*Inspect architecture → Understand modelling → Verify metrics → Reproduce results → Inspect limitations*
- **Friction Observed:**
  1. Architecture, API, data dictionary, methodology, and 23 backend tests are exceptionally clear and reproducible.
  2. **Major gap:** `MODEL_EVALUATION_REPORT.md` has no real-data metrics yet because `Dataset S5` has not been downloaded, and `ml/train.py` selects on MAE instead of WAPE.
  3. Technical evaluator cannot verify `git status` locally because `git` is not installed on `PATH`.

---

## 4. Objective Scoring Assessment (Applicant Guide Rubric)

> Scores reflect **current verified evidence**, not merely page existence.

| # | Category | Max | Est. Current Readiness | Current Evidence | Missing Requirements & Weakness Severity | Recommended Improvements |
|---|---|---|---|---|---|---|
| 1 | **Problem Understanding & Industry Relevance** | **15** | **11 / 15** | Deep Odisha domain alignment: verified OERC FY 2025–26 slabs, 4% duty, 10 kW feasibility waiver, PM Surya Ghar CFA, `cons_code`/`pstng_date_new` schema support | **Medium:** `installed_capacity` unit unconfirmed against portal `DATA_DICTIONARY.md`; rural/BPL tariff variants not modeled | Inspect portal `DATA_DICTIONARY.md` on download; confirm units & exact tariff strings |
| 2 | **Innovation & Originality** | **15** | **10 / 15** | Dual-mode ML (Audit vs. Prospective Simulation), closed-form conservation projection, ₹-bill binary-search inversion, TreeSHAP drivers | **Medium:** Static 10-city irradiance table; no feeder hosting-capacity / clustering insight on DISCOM view | Cache real PVGIS/NASA POWER irradiance per Odisha circle; add daytime export-ratio risk indicator in DISCOM view |
| 3 | **Technical Feasibility & Performance** | **20** | **10 / 20** | 23/23 backend tests pass; 4 model families + TreeSHAP verified synthetically; `129 ms` live API; clean Vite build (`3.81s`); `submit.py` tested | **CRITICAL:** No real `Dataset S5` loaded or trained; WAPE not used as primary selection metric; `discom_analytics.py` aggregation bugs; no frontend tests | Download `Dataset S5`, fix `discom_analytics.py`, switch model selection to WAPE, run `eda.run_eda` + `ml.train` + `ml.submit`, add Vitest/Playwright checks |
| 4 | **Impact, Scalability & Commercial Viability** | **30** | **16 / 30** | Consumer 10/25-yr ROI, IRR, LCOE, payback, 3 scenarios, and DISCOM analytics scaffold exist | **CRITICAL:** No Stage 1/2 business case (who pays, utility/vendor pricing, CAC/LTV, MVP budget, pilot-to-state roadmap); no live dataset DISCOM proof | Quantify DISCOM & vendor unit economics in Stage 1/2 deck; fix live `discom_analytics.py` & add export-stress metrics |
| 5 | **Economic Viability & Adoption Readiness** | **15** | **10 / 15** | Realistic OERC bills, strict residential-only CFA, 3-scenario ranges, clean print report | **Medium:** 4-step calculator click overhead; stale-result risk on Step 4 tab; net-metering explainer & DISCOM application CTA missing inside Step 4 | Add "Quick Estimate" single-screen option / stale-input indicator, inline net-metering explainer, and `pmsuryaghar.gov.in` next-step CTA in Step 4 |
| 6 | **Security, Privacy & Responsible AI** | **5** | **4 / 5** | `.gitignore` excludes raw data/weights/secrets; read-only loader; security headers; explicit Demo Mode banner; SHAP explainability | **Low:** No privacy/consent notice in Calculator UI; `git` CLI missing to verify `git status` | Add minimal-data & consent notice in `CalculatorPage.tsx`; install Git and verify `git status` |
| | **TOTAL** | **100** | **61 / 100** | Strong engineering foundation; blocked on real data & Stage 1/2 commercial artifacts | **Biggest gap:** `-10` to `-14` marks lost until real `Dataset S5` models + Stage 1/2 business case are executed | Execute the Top 5 priorities below |

---

## 5. Prioritised Issue Register (Blockers vs. Enhancements)

### Critical Blockers (Fix Before Stage 1 / Stage 2)
| Rank | Issue | Impact | Severity | User Impact | Complexity | Regression Risk |
|---|---|---|---|---|---|---|
| **B1** | Download `Dataset S5`, inspect `DATA_DICTIONARY.md`, run `eda.run_eda` + `ml.train` + `ml.submit` | Very High (20+30) | Critical | High | Low–Med | Low |
| **B2** | Fix `discom_analytics.py` live bugs (`include_test_split=False`, true per-consumer capacity sum, `YYYY-MM` month grouping) | High (30) | Critical | High (DISCOM) | Low | Low |
| **B3** | Fix `solar_calculator.py` ML `tariff`/`location` normalization & add WAPE primary selection in `ml/train.py` | High (20) | High | High | Low | Low |
| **B4** | Prepare Stage 1 6-slide pitch deck (with commercial viability: who pays, MVP cost, ROI/IRR, scaling) + signed NDA (due 15 Dec 2026) | Very High (30+15) | Critical | N/A (Jury) | Medium | None |
| **B5** | Install Git, initialize repo, and audit `git status` so zero masked data/weights are ever committed | High (5 + DQ risk) | Critical | N/A (Compliance) | Low | None |

### High/Medium Enhancements
| Rank | Issue | Impact | Severity | User Impact | Complexity | Regression Risk |
|---|---|---|---|---|---|---|
| **E1** | Add PVGIS / NASA POWER cached Odisha district irradiance data (`data/public/`) with explicit citation | Medium (15+15) | Medium | Medium | Medium | Low |
| **E2** | Streamline `CalculatorPage.tsx` (stale-input indicator, inline net-metering explainer, privacy consent notice, `pmsuryaghar.gov.in` CTA, quick-estimate mode) | High (15) | Medium | High | Low–Med | Low |
| **E3** | Add IRR/LCOE to `KpiSummaryStrip` / `UserDashboardPage` & export-ratio planning insights to `DiscomAnalyticsPage` | Medium (30+15) | Medium | Medium | Low | Low |
| **E4** | Add automated frontend tests (Vitest + React Testing Library) for calculator/navigation/API states | Medium (20) | Medium | Low | Medium | Low |
| **E5** | Add `Dockerfile` + `docker-compose.yml` + basic FastAPI rate limiting | Low | Low | Low | Low | Low |

---

## 6. Top 5 Highest-Impact Improvements to Implement First

1. **Onboard Portal `Dataset S5` & Train Real Models (`B1` + `B3`):** Download `Dataset S5` into `backend/data/raw/`, inspect `DATA_DICTIONARY.md` (especially `installed_capacity` units and exact `tariff`/`location` labels), switch `ml/train.py` selection to **WAPE**, align `solar_calculator.py` category passing, and generate real `MODEL_EVALUATION_REPORT.md` + `TEAM*_S5_predictions.csv`.
2. **Fix `discom_analytics.py` Live Aggregation Bugs (`B2`):** Exclude `test/`, fix `capacity_kwp` per-consumer summation (`groupby(["location", "consumer_id"])`), parse posting dates to `YYYY-MM`, and add feeder export-ratio planning indicators.
3. **Elevate `CalculatorPage.tsx` for the Appendix 5 Task Test & Adoption Score (`E2`):** Add a stale-input warning when switching directly to Results, inline plain-language net-metering breakdown, clear privacy/consent notice, and direct `pmsuryaghar.gov.in` + Odisha DISCOM next-step links.
4. **Integrate Named Public Odisha Irradiance (`E1`):** Replace generic 10-city multipliers in `solar_assumptions_v1.json` with a cited, locally cached PVGIS / NASA POWER monthly irradiance lookup across Odisha circles/districts.
5. **Lock Git Compliance & Stage 1 Commercial Deck (`B4` + `B5`):** Install Git, verify `.gitignore` excludes all raw data/weights/reports, and finalize the 6-slide Stage 1 pitch deck (due **15 Dec 2026**) covering DISCOM/vendor commercial viability, MVP cost, and scaling.
