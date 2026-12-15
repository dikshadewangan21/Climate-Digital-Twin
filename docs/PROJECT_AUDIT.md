# ClimateTwin AI — Repository Audit & Upgrade Plan

**Audit Date:** 2026-12-15  
**Target Repository:** `dikshadewangan21/Climate-Digital-Twin` (Pilot: 33 districts of Chhattisgarh, India)  
**Branch Created for Upgrade:** `research-upgrade` (preserving `main` cleanly)

---

## 1. Existing Architecture

### 1.1 Backend (`backend/`)
- **Entrypoint:** `backend/main.py` — FastAPI v2.0.0 with permissive CORS middleware (`allow_origin_regex=".*"`).
- **Active Routers:**
  - `api/health.py`: `GET /health`
  - `api/weather.py`: `GET /weather/locations`, `GET /weather/district/{district_id}`, `GET /weather/point`
  - `api/climate.py`: `GET /climate/history/{district_id}`, `GET /climate/summary/{district_id}`
  - `api/simulate.py`: `POST /simulate`
  - `api/ai_predict.py`: `GET /ai/next-day/{district_id}`
  - `api/compat.py`: Frontend compatibility layer (`GET /api/districts`, `GET /api/forecast`, `GET /api/alerts`, `POST /api/scenario`, `GET /api/compare` & `/api/districts/compare`, `GET /api/report`, `GET /api/model-metrics` & `/api/model/metrics`, `GET /api/pilot-info`, plus root `GET /predict`, `GET /predict/7days`).
- **Stub / Empty Files:**
  - `backend/api/forecast.py` (0 bytes)
  - `backend/digital_twin/climate_state.py` (0 bytes)
  - `backend/digital_twin/simulation.py` (0 bytes)
  - `backend/digital_twin/twin_engine.py` (0 bytes)
- **Model Definitions & Artifacts:**
  - `backend/ai/model.py`: `ClimateLSTM` (`input_size=10, hidden_size=96, num_layers=2, dropout=0.2, output_size=8` with `LayerNorm`).
  - `backend/saved_models_v2/climate_lstm_best.pth`: Trained checkpoint loaded by `api/compat.py` and `api/ai_predict.py`.
  - `backend/saved_models/climate_lstm_best.pth`: Legacy v1 model checkpoint (7 features, 2 outputs) loaded by `backend/ai/predict_utils.py` and `backend/api/predict.py`.
- **Datasets On Disk:**
  - `backend/datasets/historical_chhattisgarh.csv`: **120,549 rows × 20 columns**, covering **33 Chhattisgarh districts** from **2016-09-13 to 2026-09-13** (3,653 days/district; Open-Meteo `models=era5` daily archive). Note: `uv_index_max` is 100% NaN (`120549` missing).
  - `backend/datasets/processed/v2/{X.npy, Y.npy, feature_scaler.pkl, target_scaler.pkl, metadata.txt}`: `X.shape = (120318, 7, 10)`, `Y.shape = (120318, 8)`.
  - `backend/datasets/raw/rainfall/Rainfall_ind2025_rfp25.grd`: IMD 0.25° daily gridded rainfall for India (135 × 129 grid, 365 days in 2025).
  - `backend/datasets/raw/temperature/temperature_2025.grd`: IMD 1.0° daily gridded temperature for India (31 × 31 grid, 365 days in 2025).
  - `backend/datasets/processed/climate/chhattisgarh_climate_2025.csv`: Merged 2025 IMD Chhattisgarh dataset (`37,595` rows).
  - `backend/datasets/processed/ai/`: Legacy v1 sequences (`X.shape = (36874, 7, 7)`, `Y.shape = (36874, 2)`).

### 1.2 Frontend (`frontend/`)
- **Stack:** React 19.2.8 + Vite 8.2.1 + Tailwind CSS v4 + Recharts 3.10.1 + Leaflet / Google Maps JS API (`ClimateMap` with automatic Leaflet fallback).
- **Routed Pages in `App.jsx` & `Sidebar.jsx` (11 tabs):**
  - `HomePage.jsx`, `DashboardPage.jsx`, `DistrictExplorerPage.jsx`, `ClimateHistoryPage.jsx`, `AIPredictionPage.jsx`, `FourteenDayWeatherPage.jsx`, `ScenarioAnalysisPage.jsx`, `TravelAssistantPage.jsx`, `ComparePage.jsx`, `AuthPage.jsx`, `AboutPage.jsx`.
- **Unrouted / Orphaned Pages in `frontend/src/pages/`:**
  - `AlertsPage.jsx`, `DigitalTwinPage.jsx`, `ReportsPage.jsx`, `VisualizationPage.jsx` exist on disk but are not wired into `App.jsx` or `Sidebar.jsx`.

---

## 2. Completed Functionality (Preserved)

1. 33-district geospatial metadata (`backend/data_locations.py` with aliases and `get_district_by_id`, plus `frontend/src/data/chhattisgarhGrid.js`).
2. Live Open-Meteo Forecast API client with 5-minute TTL cache, 429 retry, and automatic fallback to `historical_chhattisgarh.csv` (`backend/weather_service.py`).
3. Operational `ClimateLSTM` v2 autoregressive next-day and 7-day forecast endpoints (`/api/forecast`, `/ai/next-day/{district_id}`, `/predict`, `/predict/7days`).
4. IMD `.grd` preprocessing scripts (`backend/preprocessing/*`) and `chhattisgarh_climate_2025.csv`.
5. Working React 19 + Vite production build (`npm run build`) with dual-engine map (`GoogleClimateMap` + Leaflet fallback) and full 33-district UI.

---

## 3. Problems & Scientific Gaps Identified

### 3.1 Critical Data Leakage & Evaluation Flaws
1. **Scaler Leakage (`backend/scripts/prepare_training.py`):** `StandardScaler` (`feature_scaler.pkl`, `target_scaler.pkl`) is fit on the **entire** 10-year dataframe before train/test splitting.
2. **Temporal Leakage (`backend/scripts/train_lstm.py`, `backend/ai/train_lstm.py`, `backend/ai/evaluate.py`):** Uses `train_test_split(..., test_size=0.2, shuffle=True, random_state=42)` on overlapping 7-day sliding windows. Adjacent days share 6/7 of their input window, inflating apparent accuracy.
3. **Dataset Date-Range Discrepancy vs README:** `README.md` claims `1990–2024` and `120,550 rows`, whereas `historical_chhattisgarh.csv` actually spans **2016-09-13 to 2026-09-13** (10 years, 120,549 rows). Furthermore, `README.md` documents endpoints (`/api/digital-twin/state`, `/api/risk/extreme-events`, `/api/carbon/calculator`, `/api/auth/login`) and directory layouts (`backend/app/...`) that do not exist in the actual codebase.

### 3.2 Hardcoded / Heuristic Placeholders in `api/compat.py` & `frontend`
1. `GET /api/model-metrics` returns hardcoded `final_train_loss: 0.000912`, `final_val_loss: 0.000934`, and `training_history: []`, ignoring actual evaluation metrics. `frontend/src/data/chhattisgarhGrid.js` also contains `MODEL_METRICS_STATIC` and `TRAINING_HISTORY_DATA` static arrays.
2. `GET /api/districts` and `GET /api/compare` synthesize `sparkline_7day` and comparison curves using fixed multipliers (`variations = [0.0, -0.4, -0.7, ...]`, `rain_mults = [1.0, 1.25, 1.6, ...]`) instead of actual model outputs.
3. `POST /api/scenario` runs `ClimateLSTM`, discards its temperature and rainfall predictions (`target_temp = base_temp + t_delta`), and uses hardcoded `"Current Baseline": 30` for drought risk.
4. `compat.py` is a 950-line monolith while `backend/digital_twin/` and `backend/api/forecast.py` are empty 0-byte files.
5. `backend/venv` points to a non-local Python 3.13 installation (`C:\Users\khushi\...`), whereas the active host has `C:\Python314\python.exe` with PyTorch 2.11.0, `torch-geometric` 2.8.0, `xgboost` 3.2.0, `shap` 0.52.0, `scikit-learn` 1.9.0, `fastapi` 0.136.0, `pytest` 9.0.3.

### 3.3 Missing Research Components
1. **Multi-Source Data Fusion & QC:** No soil moisture (`soil_moisture_0_to_7cm_mean`, `soil_moisture_7_to_28cm_mean` from ERA5-Land), no satellite vegetation/NDVI (MODIS MOD13Q1 / NASA POWER), no systematic IMD 2025 cross-validation against ERA5/Open-Meteo, no historical NWP forecast archive (`previous-runs-api`), and no QC pipeline with provenance and quality flags.
2. **Spatio-Temporal Graph Modeling:** Districts are treated as independent rows; no 33-district adjacency graph (`A`) or Graph Neural Network (`ST-GNN + LSTM`) exists.
3. **Benchmarking Suite:** No baselines (Persistence, Seasonal Climatology, Random Forest, XGBoost, GRU) evaluated under an identical leakage-free chronological split.
4. **Probabilistic Uncertainty:** No P10/P50/P90 quantile prediction, conformal calibration, pinball loss, CRPS, PICP, or MPIW evaluation.
5. **Real Digital Twin Assimilation:** No Ensemble Kalman Filter (EnKF) state assimilation loop with state tracking, synchronization timestamps, and pre/post-assimilation skill comparison.
6. **Scientific Extreme-Event Risk Engine:** Current alerts use simple point thresholds (`temp >= 38`, `rain >= 15`). Missing IMD regional heatwave criteria, SPI-based meteorological drought, soil-moisture + NDVI agricultural drought, compound heat-drought index, and CSI/POD/FAR/F1 validation.
7. **Explainable AI:** No SHAP / Integrated Gradients / feature-group ablation pipeline.
8. **Reproducible Research Pipeline & Documentation:** Missing experiment runner, `/research/*.md` paper chapters, publication figures in `/research/figures/`, and automated test suite.

---

## 4. Files Requiring Modification or Creation

### Preserve & Upgrade
- `backend/main.py` — Register new modular routers while preserving all existing routes and `/predict`, `/predict/7days`, `/api/*` compatibility.
- `backend/api/compat.py` — Wire real model metrics, real uncertainty intervals, real scenario sensitivity engine, and real forecast sparklines while keeping every existing response key backward-compatible.
- `backend/weather_service.py` — Add retrieval timestamps, data provenance metadata, ERA5-Land soil moisture, and historical forecast archive support.
- `backend/digital_twin/` — Implement actual `climate_state.py`, `twin_engine.py`, `simulation.py`.
- `frontend/src/App.jsx`, `frontend/src/components/Layout/Sidebar.jsx`, `frontend/src/services/api.js` — Preserve all 11 existing pages and add/integrate Digital Twin assimilation, Research Analytics (benchmarks, ablations, explainability, uncertainty), Climate Risk (Heatwave/Drought/Compound), and expose `AlertsPage` / `DigitalTwinPage` cleanly.
- `README.md` — Align documentation with actual implemented system and measured results.

### New Modular Structure (`backend/`)
- `backend/data/`: Multi-source ingestion (`era5_land.py`, `imd_validation.py`, `satellite_ndvi.py`, `open_meteo_nwp.py`), QC & provenance (`quality_control.py`), spatial graph builder (`district_graph.py`).
- `backend/models/`: `baselines.py` (Persistence, SeasonalClimatology, RandomForest, XGBoost), `gru_model.py`, `st_gnn_lstm.py` (Graph Attention / Graph Conv + Temporal LSTM + Quantile heads), preserving `ai/model.py` (`ClimateLSTM`).
- `backend/training/`: Leakage-free chronological dataset builder & reproducible trainer (`chronological_pipeline.py`, `train_benchmarks.py`).
- `backend/uncertainty/`: Quantile pinball loss, split conformal prediction calibration, CRPS/PICP/MPIW metrics (`conformal.py`).
- `backend/assimilation/`: State-space formulation + Ensemble Kalman Filter (`enkf.py`) + digital twin state manager.
- `backend/risk/`: IMD heatwave detector, SPI meteorological drought, soil-moisture + NDVI agricultural drought, compound heat-drought risk & event verification (`extreme_events.py`).
- `backend/explainability/`: Global/local SHAP & gradient attribution + feature-group ablation (`shap_explainer.py`).
- `backend/simulation/`: Physically constrained multi-hazard what-if sensitivity engine (`scenario_engine.py`).
- `backend/evaluation/`: Experiment runner (`run_experiments.py`) executing Experiments 1–6 and saving CSV/JSON outputs.
- `backend/api/`: Clean endpoints for `/api/research/*`, `/api/digital-twin/*`, `/api/risk/*`, `/api/explainability/*`.
- `backend/tests/`: Comprehensive `pytest` suite covering APIs, graph construction, leakage-free splits, uncertainty, EnKF, risk metrics, and failure handling.

### Documentation & Research Outputs
- `/docs/PROJECT_AUDIT.md`, `/docs/DATA_DICTIONARY.md`, `/docs/DATA_SOURCES.md`, `/docs/IMPLEMENTATION_REPORT.md`
- `/research/` (all 10 research documents + `/research/results/` CSV/JSON + `/research/figures/` automated plots)

---

## 5. Implementation Strategy (Incremental & Non-Breaking)

1. **Phase 1 (Data & Graph Foundation):** Inspect & fuse ERA5-Land soil moisture (2016–2026 for 33 districts), NASA POWER / MODIS NDVI vegetation indicators, IMD 2025 `.grd` independent validation, and Open-Meteo NWP archive; run QC; construct 33-district spatial graph.
2. **Phase 2 (Leakage-Free Split & Models):** Verify chronological split (Train: `2016-09-13` to `2022-12-31`, Val/Calibration: `2023-01-01` to `2024-06-30`, Test: `2024-07-01` to `2026-09-13`, documenting why 1990–2017 is unavailable in the local archive and testing whether Open-Meteo ERA5-Land extends further back). Train Persistence, Climatology, RF, XGBoost, ClimateLSTM (retrained leakage-free on chronological split, while preserving original `saved_models_v2/climate_lstm_best.pth` intact!), GRU, and proposed `ST-GNN + LSTM` with multi-horizon (1, 3, 5, 7-day) & P10/P50/P90 quantile outputs + conformal calibration.
3. **Phase 3 (Digital Twin EnKF, Risk, XAI, Simulation):** Implement EnKF state assimilation, IMD heatwave + SPI/soil/NDVI drought + compound risk verification, SHAP/ablation explainability, and physically constrained what-if sensitivity engine.
4. **Phase 4 (Experiments 1–6 & Automated Figures):** Run all 6 reproducible experiments, export CSV/JSON artifacts, generate publication-quality figures into `/research/figures/`.
5. **Phase 5 (Backend API & Frontend Integration):** Expose research/twin/risk/XAI APIs without breaking any existing endpoints; upgrade frontend pages & add Research Analytics / Digital Twin / Risk dashboards; verify Vite build and full `pytest` suite.
6. **Phase 6 (Documentation & Final Report):** Author `/docs/DATA_DICTIONARY.md`, `/docs/DATA_SOURCES.md`, `/research/*.md` (using strictly measured outputs and verified real literature DOIs), update `README.md`, and write `/docs/IMPLEMENTATION_REPORT.md`.
