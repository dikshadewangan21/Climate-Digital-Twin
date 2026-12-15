# Implementation Report — ClimateTwin AI Research-Level Upgrade

**Date:** 2026-12-16  
**Branch:** `research-upgrade` (preserving `main` cleanly)  
**Pilot Scope:** All 33 districts of Chhattisgarh, India

---

## 1. Existing Features Preserved
- Preserved authoritative dataset `backend/datasets/historical_chhattisgarh.csv` (120,549 rows, 2016-09-13 to 2026-09-13, 33 districts) and IMD 2025 `.grd` binaries.
- Preserved original `ClimateLSTM` architecture (`backend/ai/model.py`), v2 weights (`backend/saved_models_v2/climate_lstm_best.pth`), and v1 checkpoints (`backend/saved_models/`).
- Preserved all legacy and compatibility API routes (`/`, `/health`, `/weather/*`, `/climate/*`, `/simulate`, `/ai/next-day/{id}`, `/api/districts`, `/api/forecast`, `/api/alerts`, `/api/scenario`, `/api/compare`, `/api/report`, `/api/model-metrics`, `/api/pilot-info`, `/predict`, `/predict/7days`).
- Preserved all 11 existing React frontend pages, Google Maps + Leaflet OSM fallback, and dark glassmorphic UI.

---

## 2. New Features Implemented
1. **Multi-Source Climate Data Fusion & QC (`backend/data/`):** ERA5 atmospheric + ERA5-Land soil moisture (`0–7 cm`, `7–28 cm`, soil temp) + NASA POWER satellite root-zone wetness (`GWETTOP`, `GWETROOT`, `ALLSKY_SFC_SW_DWN`) + MODIS MOD13Q1 250m 16-day NDVI (2025) + independent IMD 2025 `.grd` cross-validation (`0.25°` rainfall & `1.0°` $T_{\max}$) + Open-Meteo Previous-Runs NWP 2025 comparison + deterministic QC (`qc_flag`, `qc_notes`, provenance).
2. **33-District Spatial Graph (`backend/data/district_graph.py`):** Haversine geodesic radius ($R=115\,\text{km}$) $\cup$ 4-NN symmetric graph (`132` undirected edges, Gaussian $\sigma=83.63\,\text{km}$) with 6 static physiographic node features.
3. **Spatio-Temporal Graph Attention + LSTM (`backend/models/st_gnn_lstm.py`):** 2-layer LSTM + static conditioning + 2-layer 4-head masked Spatial GAT + direct 1/3/5/7-day decoder with non-crossing P10/P50/P90 quantile heads.
4. **Leakage-Free Chronological Pipeline & 7-Model Benchmark (`backend/training/`, `backend/models/`):** Train (`2016–2022`), Val/Calibration (`2023–2024H1`), Test (`2024H2–2026`) with $\ge 7$-day embargo and train-only `StandardScaler`.
5. **Conformalized Quantile Regression (`backend/uncertainty/conformal.py`):** Split CQR offsets calibrated on validation set, evaluated via PICP, MPIW, Pinball Loss, and CRPS.
6. **Localized Ensemble Kalman Filter Digital Twin (`backend/assimilation/`):** 231-dimensional ($33 \times 7$) state-space EnKF ($M=32$, Gaspari-Cohn $L=180\,\text{km}$) with physical bounds clamping, sync timestamps, and causal historical backtesting.
7. **Scientific Extreme Climate Risk (`backend/risk/extreme_events.py`):** IMD elevation-aware heatwave criteria + quantile exceedance probability, empirical SPI-30/90 meteorological drought, soil-moisture + satellite root-zone/NDVI agricultural drought, Compound Heat-Drought Risk Index, and CSI/POD/FAR/F1 verification.
8. **Explainable AI (`backend/explainability/shap_explainer.py`):** 16-step Integrated Gradients (global, seasonal, local district), XGBoost TreeSHAP, and feature-group masking ablation.
9. **Physically Constrained Sensitivity Simulator (`backend/simulation/scenario_engine.py`):** Heat (`+1/+2°C`), Drought (`-10/-20%` + soil stress), and Compound presets with Clausius-Clapeyron coupling and plausibility checks.
10. **Frontend Upgrades (`frontend/src/pages/`):** Upgraded `AIPredictionPage.jsx` and `ScenarioAnalysisPage.jsx`; added `DigitalTwinAssimilationPage.jsx`, `ClimateRiskPage.jsx`, and `ResearchAnalyticsPage.jsx`.

---

## 3. Modified Files
- `backend/main.py` — Registered `research_router` and `forecast_v2_router`.
- `backend/weather_service.py` — Added `retrieved_at_utc` and `data_source` provenance metadata.
- `backend/api/compat.py` — Replaced hardcoded `/api/model-metrics` and baseline drought `30` with measured values; clarified precipitation-advisory wording.
- `backend/api/forecast.py` — Implemented modular v2 delegation router.
- `backend/digital_twin/{climate_state,simulation,twin_engine}.py` — Populated facades delegating to new engines.
- `frontend/src/services/api.js`, `App.jsx`, `Sidebar.jsx`, `AIPredictionPage.jsx`, `ScenarioAnalysisPage.jsx`.
- `.gitignore`, `README.md`.

---

## 4. New Files
- **Backend Modules:** `backend/data/{__init__,district_graph,era5_land,imd_validation,open_meteo_nwp,quality_control,satellite_ndvi,multi_source_fusion}.py`, `backend/models/{__init__,baselines,gru_model,st_gnn_lstm}.py`, `backend/training/{__init__,chronological_pipeline}.py`, `backend/uncertainty/{__init__,conformal}.py`, `backend/assimilation/{__init__,enkf,twin_manager}.py`, `backend/risk/{__init__,extreme_events}.py`, `backend/explainability/{__init__,shap_explainer}.py`, `backend/simulation/{__init__,scenario_engine}.py`, `backend/evaluation/{__init__,run_experiments,generate_figures}.py`, `backend/api/research.py`, `backend/tests/test_platform.py`.
- **Frontend Pages:** `frontend/src/pages/{DigitalTwinAssimilationPage,ClimateRiskPage,ResearchAnalyticsPage}.jsx`.
- **Docs & Research:** `docs/{PROJECT_AUDIT,DATA_DICTIONARY,DATA_SOURCES,IMPLEMENTATION_REPORT}.md`, `research/{RESEARCH_PROPOSAL,PROBLEM_STATEMENT,RESEARCH_OBJECTIVES,RELATED_WORK,PROPOSED_METHODOLOGY,DATASET_DESCRIPTION,EXPERIMENTAL_PROTOCOL,RESULTS_AND_DISCUSSION,LIMITATIONS,FUTURE_WORK}.md`, `research/results/*.{csv,json}`, `research/figures/fig01..fig10.png`.

---

## 5. Models Implemented
1. `PersistenceBaseline`
2. `SeasonalClimatologyBaseline`
3. `RandomForestForecaster`
4. `XGBoostForecaster`
5. `ClimateLSTM` (chronological benchmark + preserved `saved_models_v2`)
6. `MultiHorizonGRU`
7. `STGNNLSTM` (4-head GAT + 2L LSTM + non-crossing P10/P50/P90 + CQR) + `GCN` ablation variant

---

## 6. Dataset Integrations Completed
- ERA5 atmospheric (`120,549` rows, `2016–2026`, `100% PASS` QC)
- ERA5-Land volumetric soil moisture (`0–7 cm`, `7–28 cm`, soil temp, `3,653` days × 33 districts)
- NASA POWER v2 (`GWETTOP`, `GWETROOT`, `ALLSKY_SFC_SW_DWN`, `2016–2026`)
- MODIS MOD13Q1 250m 16-day NDVI (`2025`, `759` observations across 33 districts, `r = 0.4087` vs NASA `GWETROOT`)
- IMD 2025 `.grd` independent validation (`12,045` matched district-days)
- Open-Meteo Previous-Runs NWP 2025 (`11,315` rows; `12,045` matched comparisons)

---

## 7. Experiments Executed (1–6)
All 6 reproducible experiments ran on `SEED=42` via `python -m evaluation.run_experiments`:
1. Model Comparison (7 models + 2025 NWP + IMD 2025)
2. Forecast Horizon Analysis (1, 3, 5, 7 days)
3. Spatial Generalization (6 geographically held-out districts)
4. Causal Digital Twin EnKF Assimilation
5. Extreme Event Detection (Heat excess & Agricultural drought)
6. Architecture & Feature-Group Ablation + Integrated Gradients + TreeSHAP

---

## 8. Actual Measured Results (Test Split 2024–2026)
- **Model Comparison:** `ST-GNN+LSTM` achieved best `Rain MAE = 3.9668 mm`, `Tmin MAE = 1.2232°C`, `RH MAE = 5.4829%`, and tied-best `Soil Moisture MAE = 0.0174 m³/m³`; `GRU` (`1.5147°C`) and `ClimateLSTM` (`1.5149°C`) marginally outperformed `ST-GNN+LSTM` (`1.5309°C`) on aggregate $T_{\max}$ MAE.
- **Spatial Generalization (Exp 3):** `ST-GNN+LSTM` beat graph-free `LSTM` across all 6 held-out districts, reducing $T_{\max}$ MAE by **11.5%–17.7%** (e.g., Bastar `2.9247°C` → `2.4059°C`).
- **EnKF Assimilation (Exp 4):** Reduced 1-day $T_{\max}$ MAE by **`-16.76%`** (`1.3852°C` → `1.1530°C`), 1-day Rain MAE by **`-3.87%`**, and state-analysis $T_{\max}$ RMSE from `1.3101°C` to `0.3173°C`.
- **Uncertainty (CQR):** `81.49%` P10–P90 coverage (`1d: 79.54%`, `3d: 81.95%`, `5d: 82.20%`, `7d: 82.25%`; overall `CRPS = 1.4034`).
- **Extreme Events (Exp 5, 1d):** `ST-GNN+LSTM` achieved Heat-Excess `F1 = 0.5407`, `CSI = 0.3706` (vs `ClimateLSTM` `F1 = 0.3941`, `CSI = 0.2454`), and Agricultural-Drought `POD = 0.7388`, `F1 = 0.5126`.
- **IMD 2025 Validation:** $T_{\max}$ `r = 0.9519`, `MAE = 1.154°C`; Rainfall `+1d` accumulation alignment `r = 0.5511`, `CSI = 0.5796`.

---

## 9. Tests Passed & Build Verification
- `python -m pytest backend/tests/test_platform.py -v`: **7/7 PASSED** (`15.01s`).
- All 13 legacy & live compatibility endpoints (`GET /api/districts`, `/api/forecast`, `/api/alerts`, `/api/compare`, `/api/report`, `/ai/next-day/raipur`, `/weather/district/raipur`, `/climate/summary/raipur`, `/predict`, `/predict/7days`, `/api/digital-twin/state`, `POST /api/scenario`, `POST /simulate`): **13/13 returned 200 OK**.
- `frontend` production build (`npm run build`): **Succeeded in 1.38s**.
- `frontend` linter (`npm run lint` / `oxlint`): **0 errors** (116 pre-existing unused-import/hook warnings).

---

## 10. Remaining Limitations
- Historical training archive spans 10 years (`2016–2026`), not 30 years (`1990–2020`), so SPI baselines reflect a 6.3-year reference (`2016–2022`).
- MODIS MOD13Q1 250m NDVI was downloaded for `2025` (`759` observations) rather than all 10 years due to ORNL DAAC 10-tile-per-call rate limits.
- Heavy rainfall advisories are meteorological precipitation thresholds, not coupled 2D hydrodynamic flood models.
- `backend/venv` on disk references the original author's Python 3.13 path; execution uses the host Python 3.14 runtime (`C:\Python314\python.exe`).

---

## 11. Instructions to Run the Complete Project
1. **Backend:** From `backend/`, run `python -m uvicorn main:app --host 0.0.0.0 --port 8000`
2. **Frontend:** From `frontend/`, run `npm install && npm run dev` (or `npm run build`)
3. **Experiments & Figures:** From `backend/`, run `python -m evaluation.run_experiments` then `python -m evaluation.generate_figures`
4. **Tests:** From repo root, run `python -m pytest backend/tests/test_platform.py -v`

---

## 12. Research Contributions Ready for Publication
- First multi-source (ERA5 + ERA5-Land + NASA POWER + MODIS 2025 + IMD 2025) district-level climate digital twin benchmark across all 33 districts of Chhattisgarh under strictly embargoed chronological evaluation.
- Empirical proof of graph-mediated spatial generalization (`-11.5%` to `-17.7%` $T_{\max}$ MAE on unseen districts), `08:30 IST` IMD accumulation alignment (`+0.04` CSI gain), conformal uncertainty calibration (`81.49%` coverage), and causal EnKF assimilation (`-16.76%` 1-day $T_{\max}$ MAE).
