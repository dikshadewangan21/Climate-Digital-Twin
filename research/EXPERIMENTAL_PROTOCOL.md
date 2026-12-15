# Experimental Protocol

## 1. Chronological Split & Zero-Leakage Justification
The initial protocol template proposed `1990–2017` (Train), `2018–2020` (Val), and `2021–2024` (Test). Inspection of the preserved authoritative dataset `backend/datasets/historical_chhattisgarh.csv` revealed that the archive spans **`2016-09-13` to `2026-09-13`** (10 complete years, $3,653$ days $\times 33$ districts $= 120,549$ rows), while the local IMD `.grd` ground-truth archive covers **`2025-01-01` to `2025-12-31`**.

Accordingly, the chronological split is rigorously aligned to the actual data coverage with $\ge 7$-day embargo boundaries so no 7-day forecast horizon overlaps across splits:
- **Training Split:** `2016-09-13` to `2022-12-31` (origins with $t + 7 \le \text{2022-12-31}$)
- **Validation & Conformal Calibration Split:** `2023-01-01` to `2024-06-30` (used for early stopping and CQR calibration)
- **Unseen Test Split:** `2024-07-01` to `2026-09-13` (completely held out from training, scaler fitting, and CQR calibration; contains all 365 days of IMD 2025)

All `StandardScaler` normalizers and climatological baselines (`SeasonalClimatology`, `SPI-30/90` empirical distributions, $T_{\max}$ normals) are fit **exclusively on the Training split**.

## 2. Suite of Six Reproducible Experiments
1. **Experiment 1 — Model Comparison:** Compare Persistence, Seasonal Climatology, Random Forest, XGBoost, chronological `ClimateLSTM`, `GRU`, and proposed `ST-GNN + LSTM` across temperature (`Tmax`, `Tmin`, `Tmean`), rainfall (`MAE`, `RMSE`, `Bias`, `CSI`, `POD`, `FAR`), soil moisture, and persistence skill score.
2. **Experiment 2 — Forecast Horizon Analysis:** Evaluate `1`, `3`, `5`, and `7`-day lead accuracy across all 7 models.
3. **Experiment 3 — Spatial Generalization:** Hold out 6 geographically diverse districts (`surguja`, `jashpur`, `durg`, `raigarh`, `bastar`, `bijapur`) during training and test inductive zero-shot transfer via spatial graph neighbors vs. no-graph LSTM.
4. **Experiment 4 — Causal EnKF Data Assimilation:** Sequentially assimilate test-origin observations ($y_{\le t}$) via `LocalizedEnKF` ($M=32$, $L=180\,\text{km}$) and measure pre- vs. post-assimilation error reduction across horizons and districts.
5. **Experiment 5 — Extreme Event Detection:** Evaluate historical `Heat_Excess_Event` and `Agricultural_Drought` detection on the test split using Precision, Recall, F1, CSI, POD, and FAR.
6. **Experiment 6 — Ablation & Explainability Study:** Compare `LSTM (Temporal Only)`, `LSTM + GCN`, `ST-GNN (GAT) + LSTM`, `+ CQR Uncertainty`, and `+ EnKF`, alongside Integrated Gradients, TreeSHAP, and feature-group masking ablation.

## 3. Reproducibility Controls
- Random seed fixed at `SEED = 42` across `random`, `numpy`, and `torch`.
- All configurations, metrics, CSV tables, and JSON artifacts saved under `research/results/` and `backend/saved_models_research/`.
