# Experimental Protocol (Phase 2 — Verified 4-Way Purged Protocol)

## 1. Chronological Split & Zero-Leakage Embargo Justification
An initial Phase 1 audit confirmed that `backend/datasets/historical_chhattisgarh.csv` spans **`2016-09-13` to `2026-09-13`** (10 complete years, $3,653$ days $\times 33$ districts $= 120,549$ rows; `uv_index_max` 100% missing -> isolated as optional metadata under `PASS_CORE_ONLY` QC flag), while the local IMD `.grd` archive covers **`2025-01-01` to `2025-12-31`**.

To eliminate all reuse of validation data between neural early stopping and Conformalized Quantile Regression (CQR), Phase 2 enforces a strict **four-way disjoint chronological split** with $\ge 8$-day embargo gaps ($\text{seq\_len} = 7$ days + $\text{max\_horizon} = 7$ days), guaranteeing zero overlapping target windows across boundaries:

- **1. Training Split:** Origins up to `2022-06-30` (last target $\le \text{2022-06-30}$). All `StandardScaler` normalizers, seasonal climatologies, and `SPI-30/90` distributions are fit **strictly** here.
- **2. Validation Split:** `2022-07-08` to `2023-06-30` (used strictly for early stopping and checkpoint selection).
- **3. Calibration Split:** `2023-07-08` to `2024-06-30` (held out from training & tuning; used **exclusively** for CQR conformal quantile calibration).
- **4. Test Split:** `2024-07-08` to `2026-09-13` (locked final evaluation window containing all 365 days of IMD 2025, 2025 MODIS MOD13Q1 composites, and 2025 Open-Meteo Previous-Runs NWP forecasts).

## 2. Suite of Reproducible Phase 1 + Phase 2 Experiments

### Climate Forecasting, EnKF & Extreme Events (Experiments 1–6)
1. **Experiment 1 — Model Comparison & Multi-Seed Variance:** Compare Persistence, Seasonal Climatology, Random Forest, XGBoost, chronological `ClimateLSTM`, `GRU`, and proposed `ST-GNN + LSTM` across seeds `[42, 101, 202]`, reporting mean $\pm$ SD and 95% CIs alongside Fair Lead-Matched Open-Meteo `previous_day1` (1d) and `previous_day3` (3d) NWP comparisons.
2. **Experiment 2 — Forecast Horizon Analysis:** Evaluate `1`, `3`, `5`, and `7`-day lead accuracy and uncertainty coverage (`per_horizon`, `per_season`, and extreme heat/rain regimes).
3. **Experiment 3 — Spatial Generalization (Unmonitored Node Simulation):** Hold out 6 geographically diverse districts (`surguja`, `jashpur`, `durg`, `raigarh`, `bastar`, `bijapur`) during training and mask held-out dynamic histories (`0.0`) at inference to isolate spatial graph neighbor transfer vs. graph-free `LSTM`.
4. **Experiment 4 — Causal EnKF vs. Rolling Bias Correction:** Compare open-loop forecasts, a causal 14-day EMA bias-correction baseline, and `LocalizedEnKF` ($M=32$, $L=180\,\text{km}$) with paired 95% CIs over daily MAE differences.
5. **Experiment 5 — Extreme Event Verification:** Separately evaluate `Official_IMD_Heatwave` (plains/hills anomaly rules), `Heat_Excess_Event`, `Agricultural_Drought`, and `Compound_Heat_Drought` with full TP/FP/FN/TN confusion counts, Precision, Recall/POD, F1, CSI, FAR, and district breakdown.
6. **Experiment 6 — Ablation & Explainability Study:** Architectural ablations + Integrated Gradients, TreeSHAP, and feature-group masking ablation (`all_features`, `drop_soil`, `drop_precip`, `drop_thermal`, `drop_radiation`).

### Chhattisgarh Industry–Agriculture–Water Nexus (Experiments N1–N5)
- **N1 — Industrial Climate Vulnerability:** Evaluate 16 verified coal mines, thermal power plants, steel works, and DRI clusters using IPCC Hazard–Exposure–Sensitivity–Adaptive Capacity decomposition.
- **N2 — Crop-Stage Agricultural Stress vs. Uniform Baseline:** Compare Kharif paddy growth-stage-weighted stress against equal-stage averages and verify correlation with real 2025 MODIS MOD13Q1 VCI.
- **N3 — Shared Water Stress Regimes:** Quantify demand/supply stress proxies across 6 hydro-climatic/sectoral regimes anchored to CGWRD basins, CWC reservoirs, and CGWB 2024 groundwater data.
- **N4 — Compound Probabilistic Risk & Sector Ablation:** Evaluate joint heat-drought tail dependence ($LM = P(H\cap D)/(P(H)P(D))$) and noisy-OR multi-sector coupling vs. single-sector baselines.
- **N5 — Counterfactual Adaptation Sensitivity Sweep:** Evaluate irrigation efficiency + industrial water recycling interventions under moderate and severe climate perturbations.
