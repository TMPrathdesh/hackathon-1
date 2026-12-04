# Technical Methodology — SuryaSetu

## 1. Metering Conservation Investigation
For each consumer-month record with non-null generation $G$, gross consumption $C$, import $I$, and export $E$:
$$C = S + I \qquad \text{and} \qquad G = S + E \quad \implies \quad (G - C) - (E - I) = 0$$
where $S \ge 0$ is solar self-consumption.

SuryaSetu **does not assume this identity blindly**. During training (`ml/physics_constraints.py`), `assess_conservation_identity` evaluates exact, $\le 0.5\text{ kWh}$, and $\le 1.0\text{ kWh}$ residual adherence strictly on the training fold. Only when adherence $\ge 95\%$ and bound violations are $\le 2\%$ (and validation MAE does not degrade) does Audit Mode apply closed-form orthogonal projection:
$$\hat{S}^* = \text{clip}\!\left(\frac{(\hat{G} - E) + (\hat{C} - I)}{2},\; 0,\; G_{\max} - E\right), \quad \hat{G}^* = \hat{S}^* + E, \quad \hat{C}^* = \hat{S}^* + I.$$

---

## 2. Dual-Mode Forecasting Architecture
- **Pipeline A (Audit Prediction):** Uses hidden-test inputs (`installed_capacity`, `sanctioned_load`, `import_units`, `export_units`, `location`, `bill_month`, `tariff`, `phase`, engineered grid-exchange ratios) to predict `solar_generation` and `gross_consumption`.
- **Pipeline B (Prospective Consumer Simulation):** Excludes `import_units` and `export_units` completely (`build_simulation_features`). Predicts `specific_yield` ($\text{kWh/kWp/month}$) plus P10/P90 LightGBM quantile intervals and `self_consumption_ratio`, then enforces exact consistency:
  $$\hat{S} = \min(\hat{r}\cdot\hat{G},\; \hat{G},\; \hat{C}), \quad \hat{E} = \max(0, \hat{G}-\hat{S}), \quad \hat{I} = \max(0, \hat{C}-\hat{S}).$$

---

## 3. Deterministic OERC Tariff & Inversion Engine
- **Telescopic Slabs (`tariff_engine.py`):** Applies verified FY 2025–26 OERC Domestic LT (`₹2.90 / ₹4.70 / ₹5.70 / ₹6.10`) and General Purpose LT (`₹5.90 / ₹7.00 / ₹7.60`) slab charges, `₹20` or `₹30` per kW fixed charge, and `4%` Odisha Electricity Duty on energy charges.
- **₹-to-kWh Inversion:** Since the bill function $B(u)$ is strictly monotonic increasing in units $u \ge 0$, `invert_bill_to_monthly_kwh` solves $B(u) = \text{target\_bill}$ via 80-step binary search (`< 10^{-12}` kWh precision).
- **Net-Metering Carry-Forward:** Monthly surplus export credits carry forward within the 12-month cycle (`carried_credit_kwh`), and any unadjusted balance at Month 12 lapses per OERC rules.

---

## 4. PM Surya Ghar Subsidy & 25-Year Financial Projections
- **Subsidy (`subsidy_engine.py`):** Residential (`domestic`) connections only: `₹30,000/kW` up to `2 kW` + `₹18,000/kW` for `2–3 kW`, capped at `₹78,000`. Non-domestic accounts strictly receive `₹0`.
- **Multi-Year Cashflow (`financial_engine.py`):** Across Years 1–25 under **Conservative**, **Expected**, and **Optimistic** scenarios, tracks annual panel degradation, tariff escalation, O&M inflation (`3%/yr`), Year 12/13/15 inverter replacement, fractional payback period, and 10-year / 25-year cumulative net profit & ROI.
