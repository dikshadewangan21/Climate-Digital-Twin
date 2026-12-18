# Scientific Model Validation Report

**Date:** 2026-12-18  
**Evaluation Protocol:** Four-Way Chronological Disjoint Purged Splits (`fused_chhattisgarh_research.csv`, 33 districts, `2016-09-13` to `2026-09-13`)

---

## 1. Chronological Split & Anti-Leakage Design

- **Train:** `2016-09-13` to `2022-06-30` (`2,104` origin days; scalers fit strictly here)
- **Validation (Early Stopping Only):** `2022-07-08` to `2023-06-30` (8-day purge gap after Train)
- **Calibration (Disjoint Conformal CQR Only):** `2023-07-08` to `2024-06-30` (`11,649` district-origin samples)
- **Locked Final Test:** `2024-07-08` to `2026-09-13` (`792` origin days, $26,136$ district-days)

---

## 2. Multi-Seed Evaluation (`Seeds = [42, 101, 202]`, `research/results/exp1_multiseed_summary.csv`)

| Model | Seeds | Tmax MAE Mean ± SD (95% CI) | Tmax RMSE Mean ± SD (95% CI) | Tmax Skill Mean ± SD | Rain MAE Mean ± SD (mm) | Rain CSI (≥2.5 mm) | Soil Moisture MAE |
|---|---|---|---|---|---|---|---|
| **RandomForest** | 3 | `1.6207 ± 0.0021` (±0.0053) | `2.1128 ± 0.0026` (±0.0065) | `0.2532 ± 0.0019` | `4.4349 ± 0.0042` | `0.6351 ± 0.0018` | `0.0207 ± 0.0000` |
| **XGBoost** | 3 | `1.5514 ± 0.0014` (±0.0034) | `2.0353 ± 0.0018` (±0.0044) | `0.3069 ± 0.0012` | `4.4358 ± 0.0099` | `0.6441 ± 0.0012` | `0.0175 ± 0.0000` |
| **ClimateLSTM** | 3 | **`1.5216 ± 0.0099`** (±0.0246) | `2.0172 ± 0.0144` (±0.0357) | `0.3192 ± 0.0097` | **`3.9579 ± 0.0240`** | `0.6543 ± 0.0025` | **`0.0173 ± 0.0002`** |
| **GRU** | 3 | **`1.5216 ± 0.0122`** (±0.0304) | `2.0172 ± 0.0234` (±0.0581) | `0.3192 ± 0.0158` | `4.0671 ± 0.0374` | **`0.6559 ± 0.0005`** | `0.0201 ± 0.0002` |
| **ST-GNN+LSTM** | 3 | `1.5265 ± 0.0157` (±0.0391) | **`2.0160 ± 0.0125`** (±0.0309) | **`0.3201 ± 0.0084`** | `3.9775 ± 0.0021` | `0.6508 ± 0.0008` | `0.0177 ± 0.0002` |

---

## 3. Ablation Study Summary (`research/results/exp6_ablation_study.csv`)

| Configuration | Tmax MAE | Tmax RMSE | Tmax Bias | Rain MAE | Rain RMSE | PICP (80%) | CRPS |
|---|---|---|---|---|---|---|---|
| 1. LSTM (Temporal Only) | 1.5295 | 2.0332 | +0.2815°C | **3.9363** | 10.7598 | -- | -- |
| 2. LSTM + Spatial Graph (GCN) | 1.5400 | 2.0671 | +0.1805°C | 3.9637 | 10.7814 | -- | -- |
| 3. ST-GNN (GAT) + LSTM | 1.5427 | **2.0287** | **+0.0777°C** | 3.9798 | 10.7082 | 0.8083 | 1.4162 |
| 3b. ST-GNN + LSTM + CQR | 1.5427 | **2.0287** | **+0.0777°C** | 3.9798 | 10.7082 | **0.8084** | **1.4156** |
| 4. ST-GNN + LSTM + EnKF (Open-Loop Eval) | 1.5596 | 2.0443 | +0.0555°C | 3.9831 | **10.7032** | 0.8084 | 1.4156 |

---

## 4. Causal EnKF & Extreme Event Validation

- **Causal EnKF vs 14-day Rolling Bias Correction (`exp4_assimilation_horizons.csv`):**  
  At 1-day lead, EnKF cuts $T_{\max}$ MAE from `1.3907°C` to **`1.1728°C` (`-15.67%`, ±0.0269°C CI)**, outperforming causal EMA bias correction (`1.3485°C`). Improvement attenuates realistically with lead time (`-4.31%` at 3d, `-2.48%` at 5d, `-1.44%` at 7d).
- **Documented Negative / Underperforming Findings (Full Honesty):**
  1. **Rare Official IMD Heatwave Recall (`exp5_extreme_events.csv`):** On `Official_IMD_Heatwave` (`support = 163` positive events out of `26,136`), 1-day precision/recall is low (`F1 = 0.1284`, `POD = 0.0859`, `FAR = 0.7455` for `ST-GNN+LSTM` vs `F1 = 0.2213` for `ClimateLSTM`), whereas Compound Heat-Drought reaches `F1 = 0.6518` (`ST-GNN+LSTM`) / `0.6748` (`ClimateLSTM`). Quantile smoothing dampens acute single-day heat spikes.
  2. **Heavy-Rain Conformal Undercoverage (`uncertainty_validation.json`):** Disjoint CQR reaches `80.84%` overall (`1d: 83.86%`, `3d: 81.02%`, `5d: 80.00%`), but drops to **`56.11%`** on heavy-rain days (`>=15 mm`) due to zero-inflated skewed precipitation distributions.
  3. **ST-GNN Aggregate MAE Trade-off:** `ST-GNN+LSTM` beats single-node baselines on $T_{\max}$ RMSE (`2.0160°C`), bias reduction (`+0.0777°C`), and spatial transfer (`-12.6%` to `-18.0%` MAE on held-out nodes), yet trails `GRU`/`ClimateLSTM` slightly on aggregate $T_{\max}$ MAE (`1.5265` vs `1.5216°C`).
