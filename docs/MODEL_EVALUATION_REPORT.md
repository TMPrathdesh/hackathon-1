# Model Evaluation Report — Problem 5 (`rooftop_solar_monthly`)

## 1. Current Dataset Execution Status
> **Status:** `backend/data/raw/` does not yet contain the portal `rooftop_solar_monthly.parquet` dataset (`Dataset S5`).  
> Per strict anti-fabrication policy, **real hackathon dataset training metrics (WAPE, MAE, RMSE, $R^2$) are pending** until the registered team downloads the dataset after NDA approval and runs `eda.run_eda` and `ml.train`.

All code paths, splits, metrics, SHAP explainers, and Stage 2 CSV submission formatting have been **verified on an isolated synthetic fixture inside `pytest`** (`tests/test_ml_pipeline.py` and `tests/test_end_to_end_audit.py`).

---

## 2. Evaluation Protocol (Ready to Run on Portal Data)

| Aspect | Specification | Implementation |
|---|---|---|
| **Primary Competition Metric** | **WAPE** (lower is better); **MAE (kWh)** also reported (Data Guide p. 14) | `ml/evaluate.py` (`compute_regression_metrics`) |
| **Additional Regression Metrics** | **RMSE**, **$R^2$** | `ml/evaluate.py` |
| **Primary Split Strategy** | **70 / 15 / 15 consumer-disjoint split** (`GroupShuffleSplit` on `cons_code`) | `ml/splits.py` (`make_consumer_splits` + `assert_no_consumer_leakage`) |
| **Temporal Validation** | Latest `holdout_months` chronological holdout | `ml/splits.py` (`make_chronological_split`) |
| **Candidate Models** | `LocationMonthBaseline`, `LightGBM`, `RandomForest`, `GradientBoosting`, `CatBoost` | `ml/modeling.py` (`fit_candidate_model`) |
| **Uncertainty Intervals** | `LGBMRegressor(objective="quantile", alpha=0.10 / 0.90)` on specific yield | `ml/modeling.py` (`fit_quantile_lightgbm`) |
| **Conservation Verification** | Empirical check of $(G - C) - (E - I) = 0$ on train fold before enabling reconciliation | `ml/physics_constraints.py` (`assess_conservation_identity`) |
| **Explainability** | Global normalized feature importance + `shap.TreeExplainer` (with LightGBM `pred_contrib` fallback) | `ml/explain.py` |
| **Stage 2 Submission File** | `<TeamID>_S5_predictions.csv` (`cons_code,pstng_date_new,pred_solar_gen_kwh`) deduplicated per key, keeping 2 empty dates empty | `ml/submit.py` (`generate_s5_submission`) |

---

## 3. How to Generate Real Evaluation Numbers Once Data Is Downloaded

Place the portal `Dataset S5` files (`train/rooftop_solar_monthly.parquet`, `test/rooftop_solar_monthly.parquet`, etc.) into `backend/data/raw/` and execute:

```powershell
Set-Location backend
uv run python -m eda.run_eda
uv run python -m ml.train
uv run python -m ml.submit --team-id YOUR_TEAM_ID
```

Outputs generated automatically (gitignored):
- `backend/reports/eda/eda_report.md` & `data_quality_report.md` & `figures/*.png`
- `backend/reports/ml/training_report.md` & `model_comparison.json`
- `backend/models/audit_pipeline.joblib` & `simulation_pipeline.joblib`
- `backend/reports/submissions/<TEAM_ID>_S5_predictions.csv`
