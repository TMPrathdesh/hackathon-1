# What changed in this version (11 December 2026)

## 1. Rules corrected (these changed the answers)

| Rule | Before | Now | Source |
|---|---|---|---|
| Odisha state subsidy | ₹0 ("no separate state subsidy") | ₹25,000/kW up to 2 kW + ₹10,000 for the 3rd kW, max ₹60,000 (OASBY) | Odisha Cabinet approval; State Budgets 2025-26 and 2026-27 |
| Total subsidy, 3 kW home | ₹78,000 | ₹1,38,000 | Central + state |
| Installed cost | ₹62k / 57k / 53k per kW | ₹70k (≤2 kW), ₹66.7k (2–3 kW), ₹62k (3–5 kW), ₹58k (>5 kW) | PTI-reported Odisha prices: ~₹1.4 lakh for 2 kW, ~₹2 lakh for 3 kW |
| Net-metering year | January–December | April–March (financial year), with year-end lapse | OERC net-metering order, settlement period ends 31 March |
| 90% generation cap | Not modelled | Used as a sizing constraint | OERC net-metering order |
| Tariff year | FY 2025-26 | FY 2026-27 (rates unchanged) | OERC order dated 24.03.2026 |
| Tariff escalation (cautious / expected / hopeful) | 1.5% / 3% / 4.5% | 0% / 2% / 4% | OERC has not raised domestic tariffs for five years |
| Household use | Flat every month | Seasonal profile with a summer cooling peak, same yearly average | Stated assumption |
| Subsidy deadline | Not shown | 31 March 2027, the end of the current scheme period, shown with a countdown | MNRE scheme period |
| ₹5,000 1 kW DISCOM scheme (ULA) | Not shown | Offered automatically to eligible 1 kW domestic connections | DISCOM ULA scheme, launched 1 Sept 2025 |

Example, a 3 kW home in Bhubaneswar using 300 units a month: you pay **₹62,100**, not ₹93,000 as before, and the system pays back in about 4 years.

## 2. New: the sizing optimiser

The old version recommended a size with a rule of thumb. It now evaluates every size from 1 kW up to the household's limit (sanctioned load, roof area, single-phase ceiling) in 0.5 kW steps, through the full 12-month billing and 25-year cash flow. It picks the size with the **highest 25-year net present value** that keeps generation **within 90% of use**, and explains in plain words which constraint decided it. The plan page shows the whole comparison, including how many units would lapse at each size.

The API no longer needs a proposed size. Leave `proposed_capacity_kw` out and it evaluates the recommended size.

## 3. Audit bugs fixed

| Finding (from docs/history/SURYASETU_MASTER_AUDIT.md) | Fix |
|---|---|
| DISCOM analytics included hidden test rows | Test split excluded |
| DISCOM capacity used `mean × unique count` (100 × 3 kW = 3 kW) | Median capacity per consumer, then summed (100 × 3 kW = 300 kW). Has a test. |
| DISCOM months grouped by posting **day** | Grouped by YYYY-MM |
| Training merged the official `train/` and `val/` folders and re-split them randomly | Official folders respected: train on `train/`, split `val/` consumers into selection and reporting halves |
| Models selected by MAE | Selected by **WAPE**, the Problem 5 metric |
| UI labels ("bhubaneswar", "Domestic LT (Residential)") did not match training categories | Categories normalised and aligned to the spellings seen in training |
| `installed_capacity` unit unconfirmed | Converted from watts automatically if the median is over 100 |
| A missing location showed as "None" | Shown as "Not recorded" |

## 4. ML pipeline upgrades

- **Physics prior features:** every model gets the expected kWh per kW for its city and month (from PVGIS if fetched, otherwise the public baseline).
- **The baseline now competes.** For a brand-new home (Pipeline B), the city × month average beat every gradient-boosting model on the synthetic data (8.4% vs 9.0% WAPE). The old code could never choose it. Now the honest winner is used.
- **Regularised LightGBM** added as a candidate, plus a **top-2 ensemble** kept only when it wins on validation.
- **Model card** (`backend/models/model_card.json`): data source, split, chosen models, validation and test WAPE. It is shown on the "How we calculate" page.
- **Data provenance:** a model trained on synthetic data is labelled as such everywhere, in the API, on the plan page and on the method page.

## 5. Synthetic dataset (clearly labelled)

`backend/scripts/generate_synthetic_dataset.py` builds a stand-in for Dataset S5:

- **Same shape:** the same columns, split layout and quirks: 1,100 consumers, about 11,800 bills from Oct 2025 to Sep 2026, a 70/15/15 split by consumer, targets withheld in `test/`, duplicate test keys, two empty posting dates and some data-quality glitches.
- **Physically sensible:** generation follows capacity × yield × performance × weather. Use follows a seasonal pattern, and the meter identity holds to within rounding.
- **Hidden answers:** test answers are stored separately, so `ml.score_submission` can score a practice Stage 2 file. On the synthetic test set it scores 6.6% WAPE.

`uv run python -m scripts.bootstrap_demo` runs generate → EDA → train → submit → score in about a minute.

**This is not real data.** It shows that the pipeline works end to end. It says nothing about accuracy on real Odisha bills.

## 6. Frontend rebuilt

- **Five clear pages** instead of ten:
  - **Calculator:** a live estimate that updates as you type
  - **Your plan**
  - **Subsidy and how to apply**
  - **For DISCOMs**
  - **How we calculate**
- **Plan page:** the recommendation with its reason, the bill before and after, cost after both subsidies, payback, 25-year value and CO2 avoided. It also has:
  - the **solar-year wheel** (April–March, credit bank, 31 March seam)
  - the size comparison
  - funding breakdown and 25-year cash flow
  - month-by-month net-metering table
  - warnings and SHAP drivers, with sources
  - printing and save-as-PDF, plus a shareable link
- **Design:**
  - **Type:** Anek Odia (self-hosted, so the site works offline at the venue), with the brand name also in Odia script.
  - **Colours:** indigo, marigold, Chilika teal and madder.
  - **Accessibility:** keyboard focus rings, screen-reader labels and reduced-motion support.
  - **Layout:** works on mobile.
- **No dead ends:** if the backend is down, every page falls back to a stored sample and says so in a yellow banner. A static deploy (Vercel) therefore still demos.

## 7. Tests

35 backend tests (up from 23): the state subsidy, the April–March settlement, the optimiser's 90% rule, the ULA option, the DISCOM aggregation fixes, category alignment, watt-to-kW conversion, the synthetic dataset schema, training provenance, the calculator's ML path and a submission round trip. Frontend typecheck and production build are clean.

## Still to do before Stage 2 (3 Jan 2027)

1. Train and evaluate on the real Dataset S5, then replace the synthetic numbers in your deck and technical note.
2. Run `scripts/fetch_pvgis_yields.py` on a laptop with internet access and commit the resulting public file.
3. **Stage 1 (due 15 Dec 2026):** signed NDA and the 6-slide deck.
4. Get an Odia speaker to review any Odia text before adding more.
5. Re-check the subsidy and net-metering rules in the week of submission. The draft OERC GIDRES Regulations 2026 would pay for year-end surplus; set `year_end_surplus_compensation_inr_per_kwh` if they are notified.
