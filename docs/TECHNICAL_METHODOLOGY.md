# Technical methodology

## 1. Billing (`app/services/tariff_engine.py`)

OERC FY 2026-27 retail tariff, slab by slab:

- **Domestic LT:** ₹2.90 (0–50), ₹4.70 (51–200), ₹5.70 (201–400), ₹6.10 (above 400) per unit
- **General Purpose LT:** ₹5.90 (0–100), ₹7.00 (101–300), ₹7.60 (above 300) per unit

Monthly bill = energy charge + fixed charge (₹20 or ₹30 per kW of load) + 4% electricity duty on the energy charge − optional rebates.

**Bill to units.** The bill $B(u)$ is strictly increasing in units $u$, so a rupee bill is turned back into units by an 80-step bisection.

## 2. Net metering (OERC net-metering order)

The settlement period is the financial year, **April to March**. For each month $m$, in order:

$$n_m = I_m - E_m - c_{m-1}, \qquad \text{billed}_m = \max(0, n_m), \qquad c_m = \max(0, -n_m)$$

Credit left at the end of March, $c_{12}$, lapses unpaid. If the draft OERC GIDRES Regulations 2026 are notified, set `year_end_surplus_compensation_inr_per_kwh` to pay for it instead.

Generation above **90% of yearly use** counts as free energy at year end. The sizing optimiser treats this 90% as a limit.

## 3. Subsidies (`app/services/subsidy_engine.py`)

For capacity $k$ in kW, residential connections only:

- Central CFA: $\min(78000,\ 30000\cdot\min(k,2) + 18000\cdot\max(0,\min(k,3)-2))$
- Odisha OASBY: $\min(60000,\ 25000\cdot\min(k,2) + 10000\cdot\max(0,\min(k,3)-2))$

Non-domestic connections get neither. A domestic connection with sanctioned load up to 1 kW is also offered the DISCOM's ₹5,000 one-kilowatt ULA scheme.

## 4. Energy in each month

Household use is spread from the average the user gives with a seasonal profile, normalised to the same yearly mean: $C_m = \bar C \cdot w_m / \bar w$.

Generation $G_m$ comes from one of two sources:

- **Without a trained model:** $k \cdot Y \cdot \mu_{city} \cdot \omega_m \cdot \sigma$, where $Y$ = 1,440 kWh/kWp/yr, $\omega_m$ is the monthly weight and $\sigma$ is the scenario factor. With PVGIS data fetched, $Y \cdot \mu_{city} \cdot \omega_m$ is replaced by the PVGIS monthly yield for that city.
- **With Pipeline B trained:** the model's P10 (cautious), P50 (expected) and P90 (hopeful) estimates × $k$.

Self-use $S_m = \min(r\,G_m,\ G_m,\ C_m)$, export $E_m = G_m - S_m$, import $I_m = C_m - S_m$.

## 5. Money (`app/services/financial_engine.py`)

For each year $t$ from 1 to 25:

- savings = year-1 savings × $(1-d)^{t-1}$ × $(1+e)^{t-1}$
- costs = O&M per kW (rising 3% a year) + one inverter replacement in year 12, 13 or 15, depending on the scenario

From these the engine reports payback (fractional year), IRR (bisection), NPV at 8%, LCOE, and 10- and 25-year totals. CO2 avoided = generation × 0.71 kg/kWh, an assumption to check against the latest CEA baseline.

## 6. Sizing optimiser (`app/services/solar_calculator.py`)

Candidate sizes run from 1 kW to $k_{max}$ in 0.5 kW steps, where:

$$k_{max} = \min(\text{sanctioned load},\ \text{roof area}/100,\ 5\text{ kW if single-phase},\ 10)$$

Each candidate goes through steps 2 to 5 in the expected scenario. The recommendation is

$$k^* = \arg\max_{k} \text{NPV}(k) \quad \text{subject to} \quad \textstyle\sum_m G_m(k) \le 0.9 \sum_m C_m$$

The response names the constraint that decided the size: NPV optimum, the 90% cap, sanctioned load, roof area or single phase.

## 7. ML pipelines (`backend/ml/`)

**Two pipelines.**
- **Pipeline A (audit):** reconstructs generation and use for existing solar homes from import/export readings. It writes the Stage 2 submission.
- **Pipeline B (simulation):** for new homes. It uses no import/export columns, and this is enforced by an assertion.

**Physics prior.** Both pipelines get `prior_kwh_per_kwp` for the city and month, `prior_generation_kwh` = prior × capacity, and ratios against it.

**Candidates.**
- city × month median baseline
- LightGBM and regularised LightGBM
- random forest
- sklearn gradient boosting
- CatBoost (native categoricals)
- an equal-weight top-2 ensemble

The winner is the lowest **validation WAPE**, the Problem 5 metric. Ties are broken on MAE. The baseline can win, and it is used when it does.

**Splits.** With the portal layout, models train on `train/`, and the `val/` consumers are split 50/50 into a selection set and an untouched reporting set. Without it, a consumer-disjoint 70/15/15 split is used. A chronological check (last two months held out) is also reported.

**Conservation.** For each bill, $G - C = E - I$. The identity is tested on the training fold. If it holds (at least 95% of rows within 1 kWh) and does not hurt validation error, Pipeline A projects predictions onto it:

$$\hat S^* = \text{clip}\left(\tfrac{(\hat G - E) + (\hat C - I)}{2},\ 0,\ G_{max}-E\right), \quad \hat G^* = \hat S^* + E, \quad \hat C^* = \hat S^* + I$$

**Explanations.** TreeSHAP drivers come from the lead tree model. When the generation model is the lookup baseline, the self-consumption model is explained instead.

**Inputs.** Categories are lower-cased and aligned to the training spellings. `installed_capacity` is converted from watts if its median is over 100.
