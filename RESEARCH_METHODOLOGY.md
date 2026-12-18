# ClimateTwin AI — Research Methodology

## 1. Study Domain & Problem Formulation
ClimateTwin AI models multi-horizon atmospheric, hydrologic, and land-surface state across **all 33 administrative districts of Chhattisgarh, India** across four distinct agro-industrial zones (Mahanadi Plains, Northern Hills, Bastar Plateau, and Korba–Raigarh–Bhilai–Raipur Industrial Belts).

The forecasting task maps a synchronized 7-day multivariate lookback tensor across the spatial district graph,
$$\mathbf{X}_{t-6:t} \in \mathbb{R}^{33 \times 7 \times 16},$$
alongside static physiographic descriptors (`elevation_m`, centroid coordinates, physiographic zone encoding) and normalized geodesic adjacency matrix $\mathbf{A}_{\text{norm}} \in \mathbb{R}^{33 \times 33}$, onto probabilistic horizons $h \in \{+1, +3, +5, +7\}\text{ days}$ across seven core targets:
`temperature_2m_max`, `temperature_2m_min`, `temperature_2m_mean`, `precipitation_sum`, `relative_humidity_2m_mean`, `wind_speed_10m_mean`, and `soil_moisture_0_to_7cm_mean`.

## 2. Leakage-Free Chronological Validation Protocol
To eliminate temporal, scaler, and calibration leakage present in legacy random splits (`backend/scripts/prepare_training.py`, retained only as historical audit artifact), [`chronological_pipeline.py`](backend/training/chronological_pipeline.py) enforces a strictly ordered **4-way purged split** anchored by input window bounds $[t-6, t]$ and maximum target horizon $t+7$:

| Split | Origin Window Range | Days | Districts | Purpose |
|---|---|---:|---:|---|
| **Training** | `2016-09-19` to `2022-06-23` (`max_target <= 2022-06-30`) | `2,104` | 33 | Scaler fitting (`StandardScaler`) & weight training only |
| **Embargo Gap 1** | Overlapping boundary origins | `13` (per boundary) | 33 | Zero window overlap between Train and Val |
| **Validation** | `2022-07-07` to `2023-06-23` (`max_target <= 2023-06-30`) | `352` | 33 | Early stopping & learning rate selection only |
| **Calibration** | `2023-07-07` to `2024-06-23` (`max_target <= 2024-06-30`) | `353` | 33 | Split Conformalized Quantile Regression (CQR) offsets only |
| **Locked Test** | `2024-07-07` to `2026-09-06` (`max_target <= 2026-09-13`) | `792` | 33 | Unseen final evaluation (incl. IMD 2025 & NWP 2025) |

Total embargoed boundary origin days excluded across transitions: `39`. Standard scalers (`feature_scaler.pkl`, `target_scaler.pkl`) are fit **strictly** on training rows (`date <= 2022-06-30`).

## 3. Model Architectures & Baselines
1. **PersistenceBaseline:** Last observed value propagation $y_{t+h} = x_t$.
2. **SeasonalClimatologyBaseline:** District $\times$ week-of-year mean climatology fit strictly on `2016–2022` training data.
3. **RandomForestForecaster:** Multi-horizon `RandomForestRegressor` (`n_estimators=70`, `max_depth=14`) over flattened temporal lags `[last, prev, mean, std]`.
4. **XGBoostForecaster:** Histogram-based multi-output `XGBRegressor` (`n_estimators=110`, `max_depth=6`, `lr=0.06`).
5. **ClimateLSTM (`ablation_lstm_only.pth`):** Two-layer LSTM sequence encoder/decoder (`hidden_size=96`, no graph message passing).
6. **MultiHorizonGRU (`gru_baseline.pth`):** Two-layer GRU flat temporal baseline (`hidden_size=96`).
7. **ST-GNN+LSTM (`st_gnn_lstm_best.pth`):** Spatial Graph Attention (`4` GAT heads on `adj_norm`) coupled with 2-layer LSTM (`hidden_size=96`, `dropout=0.2`), trained with horizon-weighted Pinball loss directly outputting $q \in \{0.10, 0.50, 0.90\}$ quantiles.

## 4. Uncertainty, Out-of-Distribution & Explainability Pipeline
- **Distribution-Free CQR:** Non-conformity adjustments `cqr_offsets.npy` are calibrated on the disjoint Calibration split (`2023–2024`) targeting 80% nominal coverage (`P10–P90`), evaluated out-of-sample across regimes, seasons, and districts (`research/results/uncertainty_validation.json`, `research/results/rainfall_regime_calibration.json`).
- **Rainfall Exceedance Probabilities:** Derived transparently from calibrated `[P10, P50, P90]` via piecewise-linear CDF interpolation anchored at $P10 = 0.10$, $P50 = 0.50$, $P90 = 0.90$ and evaluated via Brier Score against climatological base rates (`services/rain_reliability.py`).
- **Out-of-Distribution (OOD) Guard:** Live `/api/forecast/research` inputs are z-scored against train-only `feature_scaler.pkl`; any physical variable with $\max |z| \ge 3.5$ triggers an OOD reliability warning.
- **Multi-Method Explainability:** Combines gradient-based Integrated Gradients (`compute_stgnn_integrated_gradients`), TreeSHAP on XGBoost (`compute_xgboost_shap_summary`), feature-group masking ablation (`run_feature_group_ablation`), and model-agnostic Permutation Feature Importance (`compute_permutation_importance`). Attribution scores are explicitly reported as correlational, never causal evidence.
