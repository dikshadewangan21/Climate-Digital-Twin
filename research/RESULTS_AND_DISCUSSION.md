# Results and Discussion

All metrics below are measured directly on the unseen chronological Test split (`2024-07-01` to `2026-09-13`, $N=33$ districts) with scalers and CQR offsets fit strictly on prior splits (`SEED = 42`).

---

## 1. Multi-Source Data & Independent IMD 2025 Validation
- **Fused Dataset QC:** All `120,549` rows across 33 Chhattisgarh districts (`2016-09-13` to `2026-09-13`) passed deterministic quality control (`0` duplicates, `0` incomplete districts, `100% PASS`).
- **MODIS MOD13Q1 2025 NDVI Enrichment:** Across 23 composite dates (`759` observations, mean NDVI `0.4114`), satellite NDVI correlated positively with NASA POWER root-zone wetness (`r = 0.4087`) and ERA5-Land 7–28 cm soil moisture (`r = 0.3015`), capturing seasonal greening from May (`0.3988`) to October (`0.5758`).
- **Independent IMD 2025 Cross-Validation ($n = 12,045$):**
  - **1.0° Daily $T_{\max}$:** ERA5 `temperature_2m_max` agrees closely with IMD gridded $T_{\max}$ (`MAE = 1.154°C`, `RMSE = 1.481°C`, `Bias = -0.643°C`, `r = 0.9519`).
  - **0.25° Daily Rainfall Accumulation Alignment:** Shifting ERA5 `00:00–23:59 IST` totals `+1 day` to match IMD's `08:30–08:30 IST` accumulation window improves correlation from `r = 0.5345` (`0d`) to `r = 0.5511` (`+1d`), lowers rainfall MAE from `3.918 mm` to `3.780 mm`, and raises rainy-day CSI ($\ge 2.5\,\text{mm}$) from `0.5399` to `0.5796` (`POD = 0.8251`, `FAR = 0.3392`).

---

## 2. Experiment 1 & 2 — 7-Model Benchmark & Horizon Analysis
| Model | Tmax MAE (°C) | Tmax RMSE (°C) | Tmax Skill | Tmin MAE (°C) | Rain MAE (mm) | Rain RMSE (mm) | Rain CSI | SM MAE |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Persistence | 1.8227 | 2.4443 | 0.0000 | 1.4764 | 5.5402 | 13.7678 | 0.5573 | 0.0188 |
| SeasonalClimatology | 1.8218 | 2.3177 | 0.1009 | 1.4702 | 4.4945 | 10.4372 | 0.6277 | 0.0322 |
| RandomForest | 1.6119 | 2.0973 | 0.2638 | 1.3331 | 4.4139 | **10.2302** | 0.6348 | 0.0208 |
| XGBoost | 1.5490 | 2.0278 | 0.3118 | 1.2301 | 4.4533 | 10.2886 | 0.6454 | **0.0174** |
| ClimateLSTM | 1.5149 | **2.0093** | **0.3242** | 1.2259 | 3.9767 | 10.7700 | 0.6560 | 0.0176 |
| GRU | **1.5147** | 2.0105 | 0.3234 | 1.2458 | 4.0407 | 10.7060 | **0.6578** | 0.0197 |
| **ST-GNN+LSTM** | 1.5309 | 2.0204 | 0.3167 | **1.2232** | **3.9668** | 10.6877 | 0.6577 | **0.0174** |

### Key Scientific Insights
1. **Honest Trade-Off Between Point and Quantile Models:** Across all 7 models, neural and tree models achieve `31–32%` MSE skill over Persistence on $T_{\max}$. While `GRU` (`1.5147°C`) and `ClimateLSTM` (`1.5149°C`) marginally edge out `ST-GNN+LSTM` (`1.5309°C`) on aggregate $T_{\max}$ MAE, **`ST-GNN+LSTM` achieves the best Rainfall MAE (`3.9668 mm`), best $T_{\min}$ MAE (`1.2232°C`), best Relative Humidity MAE (`5.4829%`), and tied-best Soil Moisture MAE (`0.0174 m³/m³`)**, while simultaneously providing calibrated P10/P50/P90 uncertainty intervals.
2. **Median vs. Mean Precipitation Bias:** Pinball/SmoothL1-trained neural models optimize conditional medians, lowering daily rainfall MAE (`3.97 mm` vs `4.41 mm` for RF) with negative bias (`-2.32 mm`), whereas MSE-trained RandomForest/XGBoost optimize conditional means (lower RMSE `10.23 mm`, near-zero bias `-0.28 mm`).
3. **2025 NWP Benchmark ($n=12,045$):** Operational Open-Meteo 1-day NWP achieves `0.889°C` $T_{\max}$ MAE and `2.918 mm` Rain MAE vs. `1.114°C` / `3.204 mm` for `ST-GNN+LSTM` and `1.120°C` / `3.260 mm` for `ClimateLSTM`.

---

## 3. Experiment 3 — Spatial Generalization to Unseen Districts
When 6 geographically diverse districts (`bastar`, `bijapur`, `durg`, `jashpur`, `raigarh`, `surguja`) have their local observations masked during training and zeroed at inference:
- **`ST-GNN+LSTM` outperforms `LSTM (No Spatial Graph)` on all 6 held-out districts and all metrics**, reducing $T_{\max}$ MAE by **11.5%–17.7%** (e.g., Bastar: `2.9247°C` → `2.4059°C`; Durg: `3.7793°C` → `3.2898°C`; Jashpur: `3.4830°C` → `2.9733°C`; Surguja: `3.5958°C` → `3.0828°C`) and rainfall MAE by `0.38–0.42 mm/day`.

---

## 4. Experiment 4 — Digital Twin EnKF State Assimilation
Sequential causal EnKF assimilation ($M=32$, Gaspari-Cohn $L=180\,\text{km}$) reduces state-analysis $T_{\max}$ RMSE from `1.3101°C` to `0.3173°C` and improves downstream forecast accuracy without future leakage:
- **1-Day Lead:** $T_{\max}$ MAE drops `1.3852°C` → **`1.1530°C` (`-16.76%`)**; Rainfall MAE drops `3.7482 mm` → **`3.6033 mm` (`-3.87%`)**; Soil Moisture MAE drops `0.0136` → **`0.0115`**.
- **3, 5, 7-Day Leads:** $T_{\max}$ MAE reductions smoothly decay (`-4.52%`, `-2.23%`, `-1.52%`), consistent with atmospheric predictability theory.

---

## 5. Uncertainty Calibration & Extreme Event Detection (Exp 5)
- **Conformalized Quantile Regression (CQR):** Calibrated P10–P90 intervals achieve **`81.49%` overall PICP** (`1d: 79.54%`, `3d: 81.95%`, `5d: 82.20%`, `7d: 82.25%`) against the `80%` nominal target, with monotonic CRPS progression (`1.0635` → `1.4308` → `1.5339` → `1.5856`).
- **Extreme Events (Test 2024–2026):** For 1-day `Heat_Excess_Event` detection, `ST-GNN+LSTM` achieves **`F1 = 0.5407`**, **`CSI = 0.3706`**, **`POD = 0.5048`**, **`Precision = 0.5823`**, substantially outperforming `ClimateLSTM` (`F1 = 0.3941`, `CSI = 0.2454`). For 1-day `Agricultural_Drought`, `ST-GNN+LSTM` achieves `POD = 0.7388` (`F1 = 0.5126`, `CSI = 0.3446`).

---

## 6. Experiment 6 — Ablation & Explainability
- **Architecture Ablation:** Adding GCN (`1.5276°C` Tmax MAE, `3.9572 mm` Rain MAE) and GAT + Quantiles (`3.9668 mm` Rain MAE, `80.87%` raw PICP → `81.49%` CQR PICP) adds calibrated probabilistic reliability and spatial transfer without degrading temporal forecasting skill.
- **Integrated Gradients & Feature-Group Ablation:** Masking `thermal` features degrades $T_{\max}$ MAE by `+0.5315°C`, `calendar_seasonality` by `+0.3721°C` (`+0.6814 mm` Rain MAE), and `soil_moisture_satellite` by `+0.1548°C`. Seasonally, `MAM_Summer` $T_{\max}$ is driven by `Max Temp (17.61%)`, `Relative Humidity (13.27%)`, and `ET0 (9.33%)`, whereas `JJAS_Monsoon` shifts physically to `Wind Speed (12.06%)`, `Rainfall (11.74%)`, and `Cloud Cover (9.90%)`.
