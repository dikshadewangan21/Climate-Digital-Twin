# Forecast Accuracy Verification Results

**Date:** 2026-12-18  
**Sources Verified:**  
- Live Operational Verification Ledger (`GET /api/verification/summary`, SQLite `forecast_records` & `forecast_verifications`)  
- Disjoint Chronological Locked Test (`research/results/exp2_horizon_comparison.csv`, `2024-07-08` to `2026-09-13`, $n = 26,136$ district-days per horizon)

---

## 1. Live Operational Verification Ledger Status (`2026-12-18`)

- **Total Archived Operational Forecasts:** `140` (`status: "awaiting_target_window"`)
- **Total Realized Verified Records:** `0` (`pending_verification: 140`)
- **Scientific Guardrail Enforced:** Forecasts issued on `2026-12-18` target `2026-12-19` through `2026-12-25`. Because target calendar windows have not elapsed in IST, zero synthetic verification records are fabricated. Once `target_date < today_ist`, `verify_due_forecasts()` matches Open-Meteo `past_days` daily realized observations and automatically computes:
  - ST-GNN+LSTM MAE, RMSE, Bias (`temperature_2m_max`, `precipitation_sum`)
  - Mean P10/P50/P90 Pinball Loss (`tmax_pinball_mean`) and 80% Conformal PICP / MPIW
  - Persistence baseline error (`obs(created_date)` vs `obs(target_date)`)
  - Train-only Monthly Climatology baseline error (`<= 2022-06-30`) and skill score vs Persistence
- **Scoring Math Unit Verification:** Passed cleanly (`test_verification_includes_persistence_and_climatology_baselines`) confirming exact Persistence MAE (`1.18..2.2°C` fixture delta) and non-null Climatology + Pinball calculations.

---

## 2. Out-of-Sample Multi-Horizon Benchmark (`1d`, `3d`, `5d`, `7d`)

Evaluated on strictly held-out chronological test split (`2024-07-08` to `2026-09-13`, purged with $\ge 8$-day gaps):

| Model | Horizon | Tmax MAE (°C) | Tmax RMSE (°C) | Tmax Bias (°C) | Tmax Skill Score | Rain MAE (mm) | Rain RMSE (mm) | Rain CSI (≥2.5 mm) |
|---|---|---|---|---|---|---|---|---|
| **Persistence** | 1d | 1.1206 | 1.5266 | -0.0004 | 0.0000 | 4.4272 | 12.1446 | 0.6550 |
| **SeasonalClimatology** | 1d | 1.8195 | 2.3181 | -0.0081 | -1.3057 | 4.4235 | 10.3906 | 0.6287 |
| **XGBoost** | 1d | **1.0347** | **1.3735** | 0.0000 | **0.1905** | 3.8002 | **9.4343** | 0.6868 |
| **GRU** | 1d | 1.1104 | 1.4647 | +0.0764 | 0.0795 | 3.6691 | 10.2068 | 0.6973 |
| **ST-GNN+LSTM** | 1d | 1.1359 | 1.4598 | -0.1593 | 0.0856 | **3.6625** | 10.1182 | **0.6982** |
| **Persistence** | 3d | 1.8167 | 2.3691 | +0.0002 | 0.0000 | 5.7267 | 14.1986 | 0.5560 |
| **SeasonalClimatology** | 3d | 1.8193 | 2.3180 | -0.0079 | 0.0427 | 4.4303 | **10.3914** | 0.6262 |
| **XGBoost** | 3d | 1.5997 | 2.0443 | -0.0475 | 0.2554 | 4.5541 | 10.4573 | 0.6382 |
| **GRU** | 3d | **1.5324** | **2.0029** | +0.2111 | **0.2853** | 4.0660 | 10.8684 | **0.6530** |
| **ST-GNN+LSTM** | 3d | 1.5598 | 2.0169 | +0.0688 | 0.2752 | **4.0001** | 10.7410 | 0.6509 |
| **Persistence** | 5d | 2.0986 | 2.7144 | +0.0046 | 0.0000 | 5.9283 | 14.3563 | 0.5222 |
| **GRU** | 5d | **1.6755** | **2.1852** | +0.2357 | **0.3519** | 4.1898 | 10.9342 | **0.6385** |
| **ST-GNN+LSTM** | 5d | 1.6912 | 2.1955 | +0.1512 | 0.3458 | **4.0939** | 10.9393 | 0.6366 |
| **Persistence** | 7d | 2.2529 | 2.9324 | +0.0112 | 0.0000 | 5.9339 | 14.2457 | 0.5000 |
| **SeasonalClimatology** | 7d | 1.8240 | 2.3231 | +0.0033 | 0.3724 | 4.4562 | **10.4714** | 0.6256 |
| **GRU** | 7d | **1.7382** | **2.2850** | +0.3073 | **0.3928** | 4.1868 | 11.0373 | **0.6377** |
| **ST-GNN+LSTM** | 7d | 1.7839 | 2.3333 | +0.2499 | 0.3669 | **4.1625** | 11.0110 | 0.6230 |

**Key Empirical Findings:**
1. At short 1-day lead time, tabular `XGBoost` achieves lowest $T_{\max}$ MAE (`1.0347°C`), while `ST-GNN+LSTM` leads **1-day rainfall MAE (`3.6625 mm`)** and **rainy-day CSI (`0.6982`)**, improving over Persistence (`4.4272 mm`, `CSI 0.6550`).
2. Across medium horizons (3d, 5d, 7d), recurrent temporal models (`GRU`, `ST-GNN+LSTM`) sustain +27.5% to +39.3% $T_{\max}$ skill over Persistence, while `ST-GNN+LSTM` consistently outperforms both `Persistence` and `SeasonalClimatology` on 3d–7d rainfall MAE (`4.0001–4.1625 mm`).
3. See [`research/figures/fig17_verification_horizon_baselines.png`](../research/figures/fig17_verification_horizon_baselines.png) and [`research/figures/fig09_uncertainty_calibration.png`](../research/figures/fig09_uncertainty_calibration.png).
