# ClimateTwin AI — Model Validation & Benchmark Analysis

All metrics below were computed strictly on the **unseen Chronological Test Split** (`2024-07-07` to `2026-09-06` origin window, `792` days $\times$ `33` districts, `n = 104,544` prediction-target pairs across horizons $+1, +3, +5, +7$ days) using leak-free models fit only on `2016–2022`.

---

## 1. Aggregate 7-Model Benchmark Comparison (Seed 42 + Extended $R^2$ / MAPE)

Sources: [`research/results/exp1_model_comparison.csv`](research/results/exp1_model_comparison.csv), [`research/results/extended_validation_metrics.json`](research/results/extended_validation_metrics.json)

| Model | Tmax MAE (°C) | Tmax RMSE (°C) | Tmax $R^2$ | Tmax MAPE (%) | Tmin MAE (°C) | Tmean $R^2$ | Rain MAE (mm) | Rain RMSE (mm) | Rain $R^2$ | Rain CSI ($\ge 2.5\text{mm}$) | Soil M MAE | Soil M $R^2$ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Persistence** | 1.8222 | 2.4449 | 0.7031 | 5.844 | 1.4827 | 0.8359 | 5.5040 | 13.7671 | -0.3494 | 0.5561 | 0.0188 | 0.9211 |
| **SeasonalClimatology** | 1.8205 | 2.3194 | 0.7308 | 5.862 | 1.4740 | 0.8329 | 4.4405 | 10.4222 | 0.2300 | 0.6268 | 0.0327 | 0.8510 |
| **RandomForest** | 1.6222 | 2.1152 | 0.7778 | 5.193 | 1.3279 | 0.8647 | 4.4388 | **10.3013** | **0.2445** | 0.6336 | 0.0207 | 0.9239 |
| **XGBoost** | 1.5509 | 2.0338 | 0.7946 | 4.975 | 1.2387 | 0.8765 | 4.4267 | 10.3120 | 0.2429 | 0.6449 | 0.0175 | 0.9319 |
| **ClimateLSTM** | 1.5295 | 2.0332 | 0.7947 | 4.941 | **1.2349** | 0.8787 | **3.9363** | 10.7598 | 0.1757 | 0.6520 | **0.0174** | **0.9392** |
| **GRU** | **1.5141** | **2.0095** | **0.7994** | **4.884** | 1.2377 | **0.8851** | 4.0279 | 10.7666 | 0.1747 | **0.6559** | 0.0202 | 0.9352 |
| **ST-GNN+LSTM** | 1.5427 | 2.0287 | 0.7956 | 4.956 | 1.2564 | 0.8780 | 3.9798 | 10.7082 | 0.1836 | 0.6516 | 0.0178 | 0.9383 |

> **Honest Note on Rainfall MAPE:** Daily precipitation MAPE is reported as `null` (`N/A`) because daily rainfall in Chhattisgarh is strongly zero-inflated (~69% dry/trace days), making division by $y \approx 0$ mathematically ill-defined. Relative Humidity MAPE across models ranges from **8.936%** (`ST-GNN+LSTM`) to **10.806%** (`SeasonalClimatology`).

### Why Deep Learning (`ST-GNN+LSTM`) Does Not Dominate Every Single Aggregate Metric
1. **Local Point Temperature vs. Multi-Task Quantile Objective:** Flat `GRU` attains marginally lower single-seed aggregate `Tmax MAE` (`1.5141°C` vs `1.5427°C`) because `ST-GNN+LSTM` jointly optimizes calibrated `[P10, P50, P90]` Pinball Loss across all 7 variables and spatial neighbors simultaneously, trading ~`0.028°C` of aggregate mean point error for well-calibrated probability quantiles (`80.84%` CQR coverage) and near-zero `Tmax` bias (`+0.0777°C` vs `+0.2076°C` for GRU). Across 3 seeds (`[42, 101, 202]`), `ST-GNN+LSTM`, `ClimateLSTM`, and `GRU` are statistically indistinguishable within 95% t-confidence intervals (`1.5265 ± 0.0391°C` vs `1.5216 ± 0.0246°C` vs `1.5216 ± 0.0304°C`).
2. **Spatial Transfer Advantage (`Exp 3`):** When 6 held-out districts (`bastar`, `bijapur`, `durg`, `jashpur`, `raigarh`, `surguja`) have zero historical local observations masked out during evaluation (`exp3_spatial_generalization.csv`), `ST-GNN+LSTM` outperforms non-graph `LSTM` across every district (e.g., `Bastar Tmax MAE 2.3572°C vs 2.8729°C`, `Durg 3.2303°C vs 3.7946°C`, `Raigarh 3.0150°C vs 3.4769°C`) by aggregating neighboring stations via GAT attention.
3. **Rainfall RMSE vs. MAE:** Tree models (`RandomForest` RMSE `10.3013 mm`, $R^2=0.2445$) optimize MSE and predict slightly higher variance during convective spikes, whereas pinball-median neural models predict conservative medians (`bias -2.309 mm`), reducing median error (`MAE 3.936–3.980 mm`) and improving rainy-day `CSI` (`0.652–0.656`), at the expense of underpredicting rare extreme convective downpours (`RMSE ~10.71 mm`).

---

## 2. Multi-Seed Variability (Seeds 42, 101, 202; $n=3$, 95% CI)
Source: [`research/results/exp1_multiseed_summary.csv`](research/results/exp1_multiseed_summary.csv)

| Model | Tmax MAE (Mean ± SD) | 95% CI Half-Width | Rain MAE (Mean ± SD) | Rain CSI ($\ge 2.5\text{mm}$) |
|---|---:|---:|---:|---:|
| **RandomForest** | `1.6207 ± 0.0021` | `±0.0053°C` | `4.4349 ± 0.0042 mm` | `0.6351` |
| **XGBoost** | `1.5514 ± 0.0014` | `±0.0034°C` | `4.4358 ± 0.0099 mm` | `0.6441` |
| **ClimateLSTM** | `1.5216 ± 0.0099` | `±0.0246°C` | `3.9579 ± 0.0240 mm` | `0.6543` |
| **GRU** | `1.5216 ± 0.0122` | `±0.0304°C` | `4.0671 ± 0.0374 mm` | `0.6559` |
| **ST-GNN+LSTM** | `1.5265 ± 0.0157` | `±0.0391°C` | `3.9775 ± 0.0021 mm` | `0.6508` |

---

## 3. Seasonal Accuracy Breakdown (`DJF`, `MAM`, `JJAS`, `ON`)
Source: [`research/results/exp8_seasonal_model_performance.csv`](research/results/exp8_seasonal_model_performance.csv) & `research/figures/fig18_seasonal_model_accuracy.png`

| Season (`n_origin_days`) | Persistence Tmax MAE | XGBoost Tmax MAE | GRU Tmax MAE | ST-GNN+LSTM Tmax MAE | ST-GNN+LSTM Tmax $R^2$ | ST-GNN+LSTM Rain MAE |
|---|---:|---:|---:|---:|---:|---:|
| **DJF Winter** (`180`) | 1.3340°C | 1.2069°C | **1.0915°C** | 1.1618°C | 0.7779 | 0.2336 mm |
| **MAM Pre-Monsoon** (`184`) | 2.1557°C | **1.8675°C** | 1.8914°C | 1.9148°C | 0.4009 | 1.1226 mm |
| **JJAS Monsoon** (`306`) | 2.1334°C | 1.7623°C | 1.7473°C | **1.7313°C** | **0.5363** | 9.0230 mm |
| **ON Post-Monsoon** (`122`) | 1.2592°C | 1.0508°C | **0.9837°C** | 1.0704°C | 0.6922 | 1.1668 mm |

---

## 4. Dry-Spell & Extreme Event Detection
Sources: [`research/results/exp9_dry_spell_detection.csv`](research/results/exp9_dry_spell_detection.csv), [`research/results/exp5_extreme_events.csv`](research/results/exp5_extreme_events.csv)

- **Dry-Spell Detection (`precip < 1.0 mm`):**
  - Single-horizon dry day F1: **`ST-GNN+LSTM` (`0.8794`, CSI `0.7847`)** > `ClimateLSTM` (`0.8791`) > `GRU` (`0.8652`) > `Persistence` (`0.8500`) > `XGBoost` (`0.8460`).
  - Multi-horizon dry spell (all 4 horizons `+1..+7d < 1.0 mm`, `support = 11,358`): `GRU` (`F1=0.8505`, `CSI=0.7399`), `ST-GNN+LSTM` (`F1=0.8460`, `Recall=0.9613`, `CSI=0.7330`).
- **Extreme Heat & Drought (`+1d` horizon, `exp5_extreme_events.csv`):**
  - `Compound_Heat_Drought` (`support=1,117`): `ST-GNN+LSTM` F1 **`0.6518`** (`Precision=0.7295`, `Recall=0.5891`, `CSI=0.4835`); `ClimateLSTM` F1 `0.6748`.
  - **Disclosed Weakness — Official IMD Heatwave (`support=163`, strict two-day `>=40°C/+4.5°C` departure):** `ST-GNN+LSTM` `+1d` F1 **`0.1284`** (`POD=0.0859`, `FAR=0.7455`); `ClimateLSTM` F1 **`0.2213`**. Under rare tail thresholds (`0.6%` prevalence), quantile-median forecasts regress slightly below strict IMD departure cutoffs—requiring explicit exceedance-probability alerts rather than deterministic median thresholding.

---

## 5. Architecture Ablation (`Exp 6`) & Permutation Feature Importance
Sources: [`research/results/exp6_ablation_study.csv`](research/results/exp6_ablation_study.csv), [`research/results/exp10_permutation_importance.csv`](research/results/exp10_permutation_importance.csv)

- **Ablation (`Exp 6`):** Full `ST-GNN+LSTM+CQR` achieves balanced multi-target performance (`Tmax MAE=1.5427°C`, `Tmax Bias=+0.0777°C`, `PICP_80=0.8084`, `CRPS=1.4156`); causal 24h-aligned `EnKF` reduces 1-day `Tmax` error further (`SCIENTIFIC_MODEL_VALIDATION_REPORT.md` records `-15.67%` 1-day `Tmax` MAE reduction after observation assimilation).
- **Group Permutation Feature Importance (Test Split, 3 repeats, `fig19_permutation_importance.png`):**
  - For `ST-GNN+LSTM` `Tmax MAE`: `calendar_seasonality` (`+0.7837°C`), `thermal` (`+0.6415°C`), `soil_moisture_satellite` (`+0.4234°C`), `precipitation_moisture` (`+0.3144°C`), `radiation_et0` (`+0.2393°C`), `wind_pressure_cloud` (`+0.1402°C`).
  - For `XGBoost` `Tmax MAE`: `thermal` (`+1.2158°C`), `calendar_seasonality` (`+0.4103°C`), demonstrating that `ST-GNN+LSTM` distributes predictive dependence more evenly across seasonal phase and soil/land-surface coupling (correlational dependence, not causal proof).
