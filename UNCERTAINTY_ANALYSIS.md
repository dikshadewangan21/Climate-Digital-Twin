# ClimateTwin AI — Uncertainty Estimation & Calibration Analysis

## 1. Conformalized Quantile Regression (CQR) Framework
`ST-GNN+LSTM` outputs direct lower/median/upper conditional quantiles `(P10, P50, P90)` trained with Pinball Loss (`tau in {0.10, 0.50, 0.90}`). To obtain finite-sample distribution-free coverage guarantees targeting nominal **`80.0%`**, [`uncertainty/conformal.py`](backend/uncertainty/conformal.py) calibrates additive conformal adjustments (`saved_models_research/cqr_offsets.npy`) strictly on the **disjoint Conformal Calibration Split (`2023-07-07` to `2024-06-23`, `353` days $\times$ `33` districts)** and evaluates coverage out-of-sample on the **Locked Test Split (`2024-07-07` to `2026-09-06`)**.

---

## 2. Uncalibrated vs. CQR-Calibrated Coverage (Aggregate & Horizon-Wise)
Source: [`research/results/uncertainty_validation.json`](research/results/uncertainty_validation.json)

| Scope | Uncalibrated PICP | CQR-Calibrated PICP | Notes |
|---|---:|---:|---|
| **Overall Across Targets** | `0.8083` (80.83%) | **`0.8084` (80.84%)** | Near-exact nominal 80% calibration (`target = 0.80`) |
| **DJF Winter** | `0.8563` | `0.8563` | Over-covers during stable cool-dry winter |
| **MAM Summer (Pre-Monsoon)** | `0.7528` | `0.7528` | Under-covers `~4.7%` due to sharp pre-monsoon convective swings |
| **JJAS Monsoon** | `0.8117` | `0.8117` | Slightly above 80% overall, masking heavy-rain tail deficit below |
| **ON Post-Monsoon** | `0.8130` | `0.8130` | Well-calibrated (`~81.3%`) |

---

## 3. Extreme Weather & Rainfall Regime Coverage Deficit (Critical Finding)
Honest stratification reveals why global `80.84%` coverage cannot be blindly trusted during tail extremes:

Sources: [`research/results/uncertainty_validation.json`](research/results/uncertainty_validation.json), [`research/results/rainfall_regime_calibration.json`](research/results/rainfall_regime_calibration.json)

### A. Extreme Heat Regime
- **`extreme_heat_tmax >= 38.4°C`:** CQR interval coverage drops to **`73.38%` (`0.7338`)**, indicating slight interval under-coverage during peak April–May heatwave maxima.

### B. Rainfall Intensity Stratified Calibration (`n = 104,544` test predictions)
| Rainfall Regime | Samples (`%`) | MAE (mm) | Bias (mm) | Standard CQR PICP (80%) | Standard MPIW (mm) | Ex-Ante Wet-Cond. CQR PICP |
|---|---:|---:|---:|---:|---:|---:|
| **Overall** | `104,544` (`100.0%`) | 3.980 | -2.309 | **85.02%** | 10.639 | 79.00% |
| **Light (`< 2.5 mm`)** | `71,819` (`68.70%`) | 0.988 | +0.831 | **88.46%** | 4.767 | 84.24% |
| **Moderate (`2.5–15 mm`)** | `21,478` (`20.54%`) | 3.567 | -1.518 | **88.65%** | 21.708 | 81.93% |
| **Heavy (`>= 15.0 mm`)** | `11,247` (`10.76%`) | 23.873 | -23.873 | **56.11%** | 26.991 | 39.92% |
| **Very Heavy (`>= 35.0 mm`)** | `2,876` (`2.75%`) | 49.999 | -49.999 | **2.96%** | 28.696 | 0.80% |
| **IMD Heavy (`>= 64.5 mm`)** | `740` (`0.71%`) | 84.348 | -84.348 | **0.00%** | 29.221 | 0.00% |

**Diagnostic Interpretation (Zero-Leakage Testing):**
- Naive *ex-ante* wet-conditional CQR (`P90 >= 4.0 mm` OR JJAS month) yields slightly tighter overall coverage (`79.00%`, `MPIW = 8.051 mm` vs `10.639 mm`) and lowers heavy-rain exceedance Brier Score slightly (`0.07469` vs `0.07511`), **but** negative quantile offsets computed globally across wet months still shrink intervals on extreme `>= 15 mm` events (`39.92%` vs `56.11%`).
- Because standard additive offsets cannot expand asymmetrically when point medians under-predict intense cloudburst spikes (`bias = -84.35 mm` on `>= 64.5 mm` days), operational alerts in ClimateTwin AI explicitly supplement CQR intervals with **Rainfall Exceedance Probabilities (`P(>15mm)`, `P(>35mm)`, `P(>64.5mm)`)** validated by Brier scores (`0.07511`, `0.02479`, `0.00682` vs climatology base rates `0.1071`, `0.0274`, `0.0070`).

---

## 4. Runtime Out-of-Distribution (OOD) Safety Flag
To avoid presenting uncalibrated extrapolation as reliable intervals, [`api/research.py`](backend/api/research.py) (`/api/forecast/research`) evaluates every incoming 7-day district window against the **training-only `feature_scaler.pkl` (`2016–2022`)**. Whenever any physical predictor exceeds $|z| \ge 3.5$, the API sets `ood_assessment.is_ood = true` and `AIPredictionPage.jsx` displays an explicit out-of-range reliability warning banner.
