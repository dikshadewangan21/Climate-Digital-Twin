# ClimateTwin AI — Consolidated Experimental Research Results

This document provides a single publication-ready synthesis of verified experimental results across `research/results/master_research_results.json`, `research/results/extended_validation_metrics.json`, `research/results/uncertainty_validation.json`, `research/results/rainfall_regime_calibration.json`, and `research/results/nexus_experiments_results.json`.

---

## 1. Chronological Dataset & Split Fidelity
- **Archive:** `120,549` daily rows (`2016-09-13` to `2026-09-13`, `33` districts).
- **Purged 4-Way Split:** `Train = 2,104` origin days (`2016–2022`), `Validation = 352` days (`2022–2023`), `Calibration = 353` days (`2023–2024`), `Test = 792` days (`2024–2026`), `Embargoed = 39` boundary days.

## 2. Primary Forecasting & Extended Validation Summary (Locked Test Split)
- **Aggregate `Tmax` Error:** `GRU` (`1.5141°C`, $R^2=0.7994$, `MAPE=4.884%`), `ClimateLSTM` (`1.5295°C`, $R^2=0.7947$), `ST-GNN+LSTM` (`1.5427°C`, $R^2=0.7956$, `MAPE=4.956%`, bias `+0.0777°C`), `XGBoost` (`1.5509°C`, $R^2=0.7946$), `RandomForest` (`1.6222°C`, $R^2=0.7778$), `Persistence` (`1.8222°C`, $R^2=0.7031$).
- **Multi-Seed Stability (`n=3` seeds: `42, 101, 202`):** `ST-GNN+LSTM` `1.5265 ± 0.0157°C` (`95% CI ±0.0391°C`); `ClimateLSTM` `1.5216 ± 0.0099°C`; `GRU` `1.5216 ± 0.0122°C`; `XGBoost` `1.5514 ± 0.0014°C`.
- **Seasonal Leader (`ST-GNN+LSTM`):** Achieves the **best monsoon (`JJAS`) `Tmax` accuracy across all 7 models (`MAE = 1.7313°C`, `R² = 0.5363`)** and cuts monsoon rainfall `MAE` to `9.0230 mm` (`vs 12.5772 mm` Persistence).
- **Spatial Generalization (`Exp 3`):** Across 6 masked districts (`bastar, bijapur, durg, jashpur, raigarh, surguja`), spatial graph attention improves unobserved-station `Tmax MAE` across every district (e.g., `Durg 3.2303°C vs 3.7946°C`, `Bastar 2.3572°C vs 2.8729°C`).
- **Dry-Spell Detection (`< 1.0 mm`):** **`ST-GNN+LSTM`** achieves top single-day dry detection (`F1 = 0.8794`, `CSI = 0.7847`) and `96.13%` recall across full 4-horizon dry spells (`F1 = 0.8460`).
- **IMD 2025 Cross-Validation (`n = 12,045`):** `Tmax MAE = 1.154°C` (`r = 0.9519`); `+1d` rainfall `CSI = 0.5796`.
- **Conformal Uncertainty:** Overall `P10–P90` coverage = **`80.84%`** (`CRPS = 1.4156`); heavy rain (`>= 15 mm`) coverage drops to **`56.11%`** (honestly disclosed alongside calibrated exceedance Brier scores `0.07511 / 0.02479 / 0.00682`).
- **Causal EnKF (`Exp 6`):** Eliminates instantaneous `+6.112°C` innovation spike via 24h observation alignment and cuts 1-day `Tmax` error by `15.67%`.

## 3. Interpretability & Predictive Dependence (`Fig 19`)
- **Held-Out Permutation Importance (`Δ Tmax MAE`):** `ST-GNN+LSTM` depends primarily on `calendar_seasonality` (`+0.7837°C`), `thermal` (`+0.6415°C`), `soil_moisture_satellite` (`+0.4234°C`), and `precipitation_moisture` (`+0.3144°C`), whereas `XGBoost` concentrates heavily on `thermal` lags (`+1.2158°C`).

## 4. Multi-Sector Nexus & Adaptation Highlights
- **Industrial Exposure (`16` facilities):** Mean vulnerability `61.62` (peak `64.82` in Raigarh corridor; `64.29` Durg; `61.21` Korba).
- **Crop-Stage Stress:** Nursery/Transplanting (`18.70` mean, `24.61` max) dominates Kharif paddy vulnerability (`+9.03` peak amplification vs uniform average; `r = 0.2936` vs MODIS 2025 VCI).
- **Joint Adaptation (`S5`):** Combining `+25%` irrigation efficiency and `+30%` industrial ZLD recycling reduces simulated priority-corridor compound risk from `75.52` to `70.48` (`Scenario Simulation`).
