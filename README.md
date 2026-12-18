# ClimateTwin AI — District-Level Climate Intelligence & Digital Twin for Chhattisgarh (33 Districts)

> **An uncertainty-aware, multi-sector climate-risk & mitigation decision-support framework** unifying real-time weather synchronization, spatio-temporal deep learning (`ST-GNN+LSTM` + Disjoint `CQR` + Causal `EnKF`), hydrological/agricultural/industrial nexus modeling, and interactive 3D geospatial visualization across all **33 districts of Chhattisgarh, India**.

[![Python 3.14](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat&logo=python&logoColor=white)](backend/requirements.txt)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?style=flat&logo=fastapi&logoColor=white)](backend/main.py)
[![PyTorch](https://img.shields.io/badge/PyTorch-2.5%2B-EE4C2C?style=flat&logo=pytorch&logoColor=white)](backend/requirements.txt)
[![React](https://img.shields.io/badge/React-19.2-61DAFB?style=flat&logo=react&logoColor=black)](frontend/package.json)
[![Vite](https://img.shields.io/badge/Vite-8.2-646CFF?style=flat&logo=vite&logoColor=white)](frontend/package.json)
[![MapLibre GL](https://img.shields.io/badge/MapLibre_GL-6.22-396CB2?style=flat&logo=maplibre&logoColor=white)](frontend/package.json)
[![Pytest](https://img.shields.io/badge/Tests-Pytest_Suite-0A9EDC?style=flat&logo=pytest&logoColor=white)](backend/tests)

> [!IMPORTANT]
> **Research & Decision-Support Prototype:** ClimateTwin AI is an academic research prototype and *not* an official operational government portal or warning agency (for official bulletins, refer to **IMD Mausam**, **NDMA SACHET**, or **Meghdoot**). All mitigation scenarios carry explicit `"Scenario Simulation — Not an Official Forecast"` disclosures, 2016–2026 statistical baselines represent a *recent-decade reference baseline* rather than a 30-year WMO Climatological Normal, and unavailable live telemetry (such as plant-level CPCB AQI feeds) is transparently flagged rather than fabricated.

---

## Why ClimateTwin AI? (Problem & Research Gap)

Conventional consumer weather apps provide deterministic point forecasts disconnected from downstream sector exposure, uncertainty bounds, and counterfactual planning. **ClimateTwin AI** bridges atmospheric prediction and regional policy decision-support:

| Capability Dimension | Conventional Weather Apps | ClimateTwin AI (33-District Digital Twin) |
| :--- | :--- | :--- |
| **Forecast Uncertainty** | Single deterministic temperature & rain values | **Calibrated `P10–P50–P90` CQR intervals** (`80.84%` overall PICP) + exceedance probabilities (`>15`, `>35`, `>64.5 mm`) |
| **Heavy-Rain Reliability** | Aggregated MAE hides tail misses | Explicit **rainfall-regime stratification** (Light / Moderate / Heavy / Very Heavy / IMD `>=64.5 mm`), **Brier Scores**, and regime PICP tracking |
| **Data Transparency** | Opaque upstream feeds; silent fallbacks | Per-response **Provenance & Data Quality Engine** (`source`, `data_type`, spatial resolution, age, `missing_pct`, Grades **A–D**) |
| **Industrial Mitigation** | None | **What-If Mitigation Sandbox** for Korba, Raigarh, Bhilai–Durg, and Raipur (Siltara/Urla) modeling UHI delta & heat-pollution stress |
| **Compound Risk** | Isolated heat or rain advisories | Configurable `Risk = f(Hazard, Exposure, Vulnerability, Coping Capacity)` matrix + **3 compound hazard detectors** |
| **Logistics & Transit** | Generic highway forecasts | **Chhattisgarh Corridor Risk Layer** scoring 5 industrial/freight trunks with hourly **24h IST Safe Travel Windows** |
| **State Synchronization** | Stateless HTTP polling | Autonomous **DB-locked background sync**, time-aligned **Localized EnKF assimilation** (`-15.67%` 1d $T_{\max}$ MAE), and persistent realized verification |

---

## System Architecture

```mermaid
flowchart LR
    subgraph Sources["Multi-Source Climate & Sector Data"]
        S1["Open-Meteo Live & Archive (ERA5 / ERA5-Land)"]
        S2["NASA POWER & MODIS MOD13Q1 NDVI"]
        S3["IMD 2025 Gridded (.grd) & Copernicus DEM"]
        S4["CEA / MoEFCC / CWC / CGWRD / CGWB 2024"]
    end

    subgraph Core["AI / Statistical & Assimilation Core"]
        C1["ST-GNN + LSTM (4-Head GAT + 2-Layer LSTM)"]
        C2["Disjoint CQR Calibration & Rain Tail CDF"]
        C3["Localized EnKF (Gaspari-Cohn 180 km)"]
        C4["Mann-Kendall / Sen's Slope / SPI / ETCCDI"]
        C5["Nexus H-E-V-CC & Noisy-OR Compound Risk"]
    end

    subgraph Backend["FastAPI Modular Services & Persistence"]
        B1["17 Modular Routers (backend/api/)"]
        B2["SQLAlchemy + Alembic (0001-0003) SQLite WAL"]
        B3["DB-Locked Sync Scheduler & Verification Loop"]
    end

    subgraph Frontend["React 19 + MapLibre 3D Decision-Support Portal"]
        F1["3D Climate Twin (MapLibre GL + Copernicus DEM)"]
        F2["Light Cartographic 2D Maps (Esri Street / Satellite)"]
        F3["GIGW Executive Portal, Recharts & Research Export"]
    end

    Sources --> Core
    Core --> Backend
    Backend -->|"JSON / CSV / Markdown"| Frontend
```

---

## Core Capabilities (Modules 1–9)

1. **Module 1 — Uncertainty-Aware Forecasting & Rainfall-Regime Verification** ([`rain_reliability.py`](backend/services/rain_reliability.py), [`forecast_verifier.py`](backend/services/forecast_verifier.py))  
   Outputs calibrated **P10, P50, and P90** prediction intervals plus monotonic heavy-rain exceedance probabilities (`>15 mm`, `>35 mm`, `>64.5 mm`) via piecewise-linear quantile interpolation (`0..P90`) joined with a shifted exponential upper-tail survival function (`>P90`). Evaluates **MAE, RMSE, Brier Score, and PICP** across Light, Moderate, Heavy, Very Heavy, and IMD Heavy (`>=64.5 mm`) regimes.
2. **Module 2 — Data Quality & Provenance Engine** ([`provenance_quality.py`](backend/services/provenance_quality.py), [`weather_provider.py`](backend/services/weather_provider.py))  
   Attaches standardized metadata (`source`, `data_type`, `spatial_resolution`, `last_updated`, `missing_pct`, `reliability_grade` **A–D**, `is_live`, `is_stale`, `fallback_used`) to API responses, powers a Provenance Drawer, and renders a toggleable 33-district **Data-Quality Overlay** on the 3D map.
3. **Module 3 — Industry–Climate–Mitigation Digital Twin Simulator** ([`mitigation_simulator.py`](backend/services/mitigation_simulator.py))  
   Interactive counterfactual What-If engine focused on **Korba**, **Raigarh**, **Bhilai–Durg**, and **Raipur (Siltara/Urla)**. Perturbs emission reduction (`0–50%`), green-belt cover (`0–30%`), and peak-hour industrial load shifts to estimate localized UHI delta, empirical AQI-proxy range, and Heat-Pollution Stress Index under a mandatory `"Scenario Simulation — Not an Official Forecast"` banner.
4. **Module 4 — Compound Climate Risk & Dynamic Vulnerability Matrix** ([`dynamic_vulnerability.py`](backend/services/dynamic_vulnerability.py))  
   Implements a configurable IPCC-style multi-factor risk model $Risk = f(\text{Hazard}, \text{Exposure}, \text{Vulnerability}, \text{Coping Capacity})$ with $\pm 20\%$ weight sensitivity analysis and three compound hazard detectors: *(i)* Extreme Heat + Emission/AQI Proxy, *(ii)* Heavy Rainfall + High Soil Moisture (pluvial screening), and *(iii)* Rainfall/Moisture Deficit + Heat Anomaly.
5. **Module 5 — Climate-Risk Mobility & Logistics Layer** ([`corridor_risk.py`](backend/services/corridor_risk.py))  
   Scores 5 major Chhattisgarh transit/freight corridors (`Raipur–Bilaspur–Korba`, `Raipur–Durg–Rajnandgaon`, `Raipur–Jagdalpur`, `Korba–Janjgir–Raigarh`, `Bilaspur–Ambikapur`) against live and 24-hour forecast hazards to produce **Route Disruption Risk Scores** and hourly **Safe Travel Windows (IST)**.
6. **Module 6 — Long-Term Climate Anomaly & Statistical Trend Engine** ([`climate_trends.py`](backend/services/climate_trends.py))  
   Computes per-district **Mann–Kendall trend tests** ($\tau$, $p$-value at $\alpha=0.05$), **Theil–Sen slopes**, **SPI-30 / SPI-90** drought trajectories, and **ETCCDI extreme indices** (`CDD`, `CWD`, `R20mm`, `R64.5mm`) over complete archive calendar years (`2017–2025`), explicitly disclosed as a recent-decade reference baseline.
7. **Module 7 — Historical Extreme Event Replay Engine** ([`event_replay.py`](backend/services/event_replay.py))  
   Catalogs real Chhattisgarh heatwave, heavy rainfall (`>=64.5 mm`), and severe dry-spell episodes strictly inside the unseen chronological Test split (`2024-07-08` to `2026-09-13`) and reconstructs causal day-by-day `+1d` `ST-GNN+LSTM` vs. observed trajectories, P10–P90 interval coverage, and compound risk flags.
8. **Module 8 — Seasonal Model Drift Monitor** ([`forecast_verifier.py`](backend/services/forecast_verifier.py))  
   Tracks rolling and seasonal forecast performance across **Winter (DJF)**, **Pre-Monsoon (MAM)**, **Monsoon (JJAS)**, and **Post-Monsoon (ON)** against MAE, RMSE, and minimum PICP thresholds.
9. **Module 9 — Publication-Ready Research Evidence Exporter** ([`research_exporter.py`](backend/services/research_exporter.py))  
   Compiles verified model benchmarks, rainfall-regime Brier/PICP tables, 33-district Mann–Kendall trends, vulnerability rankings, seasonal drift diagnostics, and scientific caveats into downloadable **`JSON`**, **`CSV`**, or **`Markdown`** research bundles.

---

## Verified Research Results & Benchmarks

All experimental metrics below are read directly from [`research/results/master_research_results.json`](research/results/master_research_results.json), [`research/results/rainfall_regime_calibration.json`](research/results/rainfall_regime_calibration.json), and [`research/results/nexus_experiments_results.json`](research/results/nexus_experiments_results.json).  
**Dataset & Leakage-Safe Split:** `120,549` daily records (`2016-09-13` to `2026-09-13`, `33` districts; `0` core missing values; `uv_index_max` `100%` missing excluded as optional). Chronologically partitioned with 7-day purge/embargo gaps (`39` embargoed boundary days): **Train** (`2016-09-19..2022-06-23`), **Val** (`2022-07-07..2023-06-23`), **Calib** (`2023-07-07..2024-06-23`), and locked **Test** (`2024-07-07..2026-09-06`).

### 1. Seven-Model Comparison (3-Seed Mean ± SD across Seeds `42, 101, 202`)

| Model | $T_{\max}$ MAE (°C) | $T_{\max}$ RMSE (°C) | $T_{\max}$ Skill Score | Rain MAE (mm) | Rain CSI ($\ge 2.5\text{ mm}$) | Soil Moisture MAE |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Persistence *(deterministic)* | `1.8222` | `2.4449` | `0.0000` | `5.5040` | `0.5561` | `0.0188` |
| Seasonal Climatology *(determ.)* | `1.8205` | `2.3194` | `0.1000` | `4.4405` | `0.6268` | `0.0327` |
| Random Forest *(3 seeds)* | `1.6207 ± 0.0021` | `2.1128` | `0.2532` | `4.4349` | `0.6351` | `0.0207` |
| XGBoost *(3 seeds)* | `1.5514 ± 0.0014` | `2.0353` | `0.3069` | `4.4358` | `0.6441` | `0.0175` |
| ClimateLSTM *(3 seeds)* | `1.5216 ± 0.0099` | `2.0172` | `0.3192` | **`3.9579`** | `0.6543` | **`0.0173`** |
| GRU *(3 seeds)* | **`1.5216 ± 0.0122`** | `2.0172` | `0.3192` | `4.0671` | **`0.6559`** | `0.0201` |
| **ST-GNN + LSTM (Proposed, 3 seeds)** | `1.5265 ± 0.0157` | **`2.0160`** | **`0.3201`** | `3.9775` | `0.6508` | `0.0177` |

### 2. Rainfall-Regime CQR Uncertainty & Brier Calibration (`n = 104,544` Locked Test Samples)

Calibrated exclusively on the disjoint `2023–2024` calibration split (Standard additive CQR achieves **`80.84%` aggregate multi-target P10–P90 coverage** vs `80%` target, `CRPS = 1.4156`, `MPIW = 6.6989`, and **`73.38%` coverage** during extreme heat $\ge 38.4^\circ\text{C}$):

| Precipitation Regime | Samples (`n`) | Share (%) | MAE (mm) | Bias (mm) | 80% PICP (%) | MPIW (mm) | Brier Score (`>Threshold`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **All Precipitation Samples** | `104,544` | `100.0%` | `3.980` | `-2.309` | `85.02%` | `10.639` | — |
| **Light (`< 2.5 mm`)** | `71,819` | `68.70%` | `0.988` | `+0.831` | `88.46%` | `4.767` | — |
| **Moderate (`2.5 – 15 mm`)** | `21,478` | `20.54%` | `3.567` | `-1.518` | `88.65%` | `21.708` | — |
| **Heavy (`>= 15 mm`)** | `11,247` | `10.76%` | `23.873` | `-23.873` | `56.11%` | `26.991` | `0.07511` (`>15 mm`) |
| **Very Heavy (`>= 35 mm`)** | `2,876` | `2.75%` | `49.999` | `-49.999` | `2.96%` | `28.696` | `0.02479` (`>35 mm`) |
| **IMD Heavy (`>= 64.5 mm`)** | `740` | `0.71%` | `84.348` | `-84.348` | `0.00%` | `29.221` | `0.00682` (`>64.5 mm`) |

> *Why heavy-rain under-coverage matters scientifically:* While aggregate precipitation PICP (`85.02%`) appears well-calibrated due to the `68.7%` light/dry majority, heavy convective downpours (`>=15 mm` and `>=64.5 mm`) experience systematic conditional under-coverage (`56.11%` down to `0.00%`). Surfacing this tail deficit alongside regime Brier scores motivates Module 1's exceedance probability dashboard rather than masking tail risk behind an aggregate metric.

### 3. Spatial Generalization, Causal EnKF, Fair NWP & Sector Nexus Highlights

- **Unmonitored-District Spatial Transfer (6 Held-Out Districts):** `ST-GNN+LSTM` improves $T_{\max}$ MAE over graph-free `LSTM` on all 6 masked districts (`Bastar`: `2.3572` vs `2.8729°C`, `Bijapur`: `2.7066` vs `3.0963°C`, `Durg`: `3.2303` vs `3.7946°C`, `Jashpur`: `2.9200` vs `3.3975°C`, `Raigarh`: `3.0150` vs `3.4769°C`, `Surguja`: `2.9775` vs `3.5564°C` — **`12.59%–17.95%` MAE reduction**).
- **Causal EnKF vs. EMA Bias Correction:** Localized EnKF reduces 1-day $T_{\max}$ MAE from `1.3907°C` to **`1.1728°C` (`-15.67%`)**, outperforming a causal 14-day EMA bias-correction baseline (`1.3485°C`), and cuts state-update $T_{\max}$ RMSE from `1.3305°C` to `0.2867°C`.
- **Fair 2025 NWP Comparison (`n = 12,045`):** Against Open-Meteo `previous_day1` and `previous_day3` operational runs, `ST-GNN+LSTM` and `ClimateLSTM` outperform NWP on 1-day (`3.319` / `3.273` vs `3.561 mm`) and 3-day (`3.667` / `3.633` vs `4.103 mm`) rainfall MAE, while NWP retains lower 3-day $T_{\max}$ MAE (`1.289°C` vs `1.613°C`).
- **IMD 2025 Gridded Validation (`n = 12,045`):** ERA5 vs. IMD `1.0°` Tmax yields `MAE = 1.154°C`, `r = 0.9519`; aligning IMD's `08:30 IST` accumulation window (`shift_+1d`) raises ERA5 vs. IMD `0.25°` rainy-day CSI from `0.5399` to `0.5796`.
- **Chhattisgarh Climate–Industry–Agriculture Nexus:** `16` verified industrial assets exhibit mean H-E-S-AC vulnerability **`61.62`** (max **`64.82`**); crop-stage Kharif paddy weighting increases peak-stage stress by **`+9.03` points** over uniform averaging (`r = 0.2936` vs. MODIS VCI); joint heat–drought tail dependence averages **`2.153x`** (max **`2.406x`**).

---

## Visual Showcase

> Drop exported browser screenshots into `docs/screenshots/` using the filenames below to render them directly in this repository:

| Showcase View | Preview Path | Key Capabilities Shown |
| :--- | :---: | :--- |
| **3D Climate Digital Twin** | ![3D Climate Map](docs/screenshots/01_3d_climate_map.png) | 33-district extrusions, Copernicus DEM relief, Esri light/satellite basemap, Data-Quality Overlay, 9 selectable layers |
| **Forecast Confidence Panel** | ![Forecast Confidence](docs/screenshots/02_forecast_confidence_panel.png) | Calibrated P10–P50–P90 bands, `>15 / >35 / >64.5 mm` exceedance probabilities, regime Brier & PICP cards |
| **Mitigation Digital Twin Sandbox** | ![Mitigation Sandbox](docs/screenshots/03_mitigation_sandbox.png) | Korba / Raigarh / Bhilai–Durg / Raipur sliders, UHI delta, before-vs-after AQI proxy & simulation disclosure |
| **Dynamic Vulnerability Matrix** | ![Vulnerability Matrix](docs/screenshots/04_dynamic_vulnerability_matrix.png) | Configurable H-E-V-CC weights, 33-district rankings, 3 compound hazard flags & factor attribution bars |
| **Historical Event Replay & Drift** | ![Event Replay](docs/screenshots/05_historical_event_replay.png) | Day-by-day 2024–2026 heatwave/flood replay, P10–P90 hit tracking, DJF/MAM/JJAS/ON seasonal drift & export |

---

## Tech Stack & Repository Layout

- **Backend:** Python `3.10+` (`3.14`), FastAPI `>=0.115`, Uvicorn, SQLAlchemy `>=2.0`, Alembic (`0001`–`0003`), PyTorch `>=2.5`, scikit-learn `>=1.5`, pandas `>=2.2`, numpy `>=1.26`, scipy
- **Frontend:** React `19.2`, Vite `8.2`, Tailwind CSS `v4`, MapLibre GL `6.22`, Leaflet `1.9.4` / `react-leaflet` `5.0`, Recharts `3.10`, Lucide React, `oxlint` `1.75`

```text
Climate-Digital-Twin/
├── backend/
│   ├── alembic/versions/      # 0001_digital_twin_tables, 0002_verification_baselines, 0003_rain_regime_brier
│   ├── api/                   # 17 FastAPI routers (compat, research, nexus, twin3d, provenance, mitigation, vulnerability, logistics, trends, replay, ...)
│   ├── assimilation/          # Localized EnKF & DigitalTwinManager
│   ├── data/                  # 33-district GeoJSON, Copernicus DEM, ERA5-Land, IMD 2025, MODIS NDVI, spatial graph
│   ├── datasets/              # historical_chhattisgarh.csv, fused_chhattisgarh_research.csv, modis_ndvi_chhattisgarh.csv, SQLite state DB
│   ├── db/                    # SQLAlchemy ORM models & session management
│   ├── evaluation/            # Experiment runners (Exp 1-6, Nexus N1-N5) & figure generators
│   ├── explainability/        # Integrated Gradients & TreeSHAP attribution
│   ├── models/                # STGNNLSTM, MultiHorizonGRU, ML & climatological baselines
│   ├── nexus/                 # Industrial, agricultural, shared water, compound risk, adaptation simulator
│   ├── risk/                  # IMD heatwave, SPI-30/90, drought & compound risk engines
│   ├── saved_models_research/ # Chronological PyTorch/joblib checkpoints & CQR offsets
│   ├── saved_models_v2/       # Preserved original ClimateLSTM v2 checkpoint & scalers
│   ├── services/              # Modules 1-9 services, sync_scheduler, weather_provider, soil_moisture_service
│   ├── tests/                 # 12 pytest test modules (test_module1..9, test_phase4_3d_reliability, test_platform, test_realtime_twin)
│   └── main.py                # FastAPI entrypoint & lifespan scheduler
├── frontend/
│   ├── src/
│   │   ├── components/        # DigitalTwin (ClimateMap3D, GoogleClimateMap), Provenance, Vulnerability, Research, GIGW layout
│   │   ├── pages/             # 21 dashboard & research views (Home, Dashboard, 3D Map, AI Predict, Risk, Nexus, Logistics, Analytics, ...)
│   │   └── services/api.js    # Centralized typed REST & download helpers
│   └── tests/
│       └── verify_frontend.mjs # 33-district GeoJSON, DEM, API contract, routing & build verification
├── research/
│   ├── results/               # master_research_results.json, rainfall_regime_calibration.json, nexus_experiments_results.json, CSVs
│   └── figures/               # Publication-ready PNG plots
└── docs/                      # Architecture, Data Source Registry, Audit, Test & Implementation Reports
```

---

## Quickstart (Local Setup & Verification)

### Prerequisites
- Python `3.10+`
- Node.js `18+` & `npm`

### 1. Backend Setup (FastAPI + Alembic + Uvicorn)

```bash
cd backend
python -m venv venv

# Windows PowerShell:
.\venv\Scripts\Activate.ps1
# macOS / Linux:
# source venv/bin/activate

pip install -r requirements.txt
pip install pytest httpx scipy xgboost shap  # optional/research & test extras if not in base env

# Windows PowerShell:
Copy-Item .env.example .env
# macOS / Linux:
# cp .env.example .env

python -m alembic upgrade head
python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

Backend API & interactive Swagger docs will be available at `http://127.0.0.1:8000` and `http://127.0.0.1:8000/docs`.

### 2. Frontend Setup (React + Vite)

```bash
cd frontend
npm install

# Windows PowerShell:
Copy-Item .env.example .env
# macOS / Linux:
# cp .env.example .env

npm run dev
```

Open `http://127.0.0.1:5173` in your browser. All 2D and 3D light cartographic maps (Esri World Street Map & World Imagery) work out of the box with no map API keys required.

### 3. Verification Suites

```bash
# Backend pytest suite (from backend/)
python -m pytest tests/ -v --tb=short

# Frontend lint, production build & structural checks (from frontend/)
npm run lint
npm run build
npm run test
```

---

## Key API Endpoints Summary

| Module / Domain | Method | Endpoint | Purpose |
| :--- | :---: | :--- | :--- |
| **System & Live Weather** | `GET` | `/health`, `/api/districts` | Service health & live/cached 33-district conditions + provenance |
| **Weather & Climate Archive** | `GET` | `/weather/district/{district_id}`, `/climate/history/{district_id}` | 14-day timeline & multi-year ERA5/ERA5-Land daily history |
| **3D Climate Digital Twin** | `GET` | `/api/twin3d/geojson`, `/api/twin3d/state`, `/api/twin3d/district/{district_id}` | 33-district GeoJSON, Copernicus DEM, 9 climate layers & timeline |
| **Module 1: Probabilistic & Rain** | `GET` | `/api/forecast/research`, `/api/verification/rainfall-regimes` | P10/P50/P90 CQR quantiles, `>15/>35/>64.5 mm` exceedance & Brier scores |
| **Forecast Verification Loop** | `GET` | `/api/verification/summary`, `/api/verification/history` | Realized 24h forecast accuracy vs. persistence & climatology baselines |
| **Module 2: Data Provenance** | `GET` | `/api/provenance/quality-summary` | 33-district Reliability Grades (`A–D`), missingness & dataset registry |
| **Module 3: Mitigation Twin** | `GET` / `POST` | `/api/simulate/mitigation/hubs`, `/api/simulate/mitigation` | Industrial hub metadata & What-If UHI/AQI/stress mitigation simulator |
| **Module 4: Dynamic Vulnerability** | `GET` / `POST` | `/api/risk/dynamic-vulnerability` | Custom `H/E/V/CC` risk matrix, sensitivity tests & 3 compound hazards |
| **Module 5: Mobility & Logistics** | `GET` | `/api/logistics/corridors` | 5 Chhattisgarh freight corridor disruption scores & Safe Travel Windows |
| **Module 6: Statistical Trends** | `GET` | `/api/analytics/trends/summary`, `/api/analytics/trends/{district_id}` | Mann–Kendall $\tau$/$p$-values, Sen's Slope, SPI-30/90 & ETCCDI indices |
| **Module 7: Extreme Event Replay** | `GET` | `/api/replay/events`, `/api/replay/event/{event_id}` | Causal 2024–2026 test-split heatwave, heavy rain & dry-spell replay |
| **Module 8: Seasonal Drift** | `GET` | `/api/verification/drift` | Rolling + `DJF / MAM / JJAS / ON` forecast MAE, RMSE & PICP drift monitor |
| **Module 9: Research Exporter** | `GET` | `/api/research/export-bundle?format=json\|csv\|markdown` | Downloadable manuscript-ready benchmarks, trends, rankings & caveats |
| **EnKF & Background Sync** | `GET` / `POST` | `/api/digital-twin/state`, `/api/digital-twin/assimilate`, `/api/sync/status`, `/api/sync/trigger` | 33-district EnKF state updates, assimilation eval & scheduler status |
| **Industry–Agri–Water Nexus** | `GET` / `POST` | `/api/nexus/overview`, `/industrial`, `/agricultural`, `/water-stress`, `/compound-risk`, `/adaptation/simulate` | 16 industrial facilities, Kharif paddy stress, 5-basin water & ZLD/SRI scenarios |

---

## Scientific Integrity, Limitations & Citation

- **Not an Official Weather Portal:** ClimateTwin AI is a research and decision-support prototype for Chhattisgarh. Do **not** rely on it in place of official advisories from **IMD Mausam**, **NDMA SACHET**, or **Meghdoot**.
- **Recent-Decade Baseline Disclosure:** Statistical normals and Mann–Kendall diagnostics span `2016-09-13` to `2026-09-13` (`2017–2025` full calendar years for annual ETCCDI totals), representing a **10-year recent-decade reference baseline**—*not* a 30-year WMO Climatological Normal.
- **Simulated Outputs vs. Forecasts:** Industrial mitigation (`Module 3`), climate perturbation (`/api/simulation/advanced`), and adaptation scenarios (`/api/nexus/adaptation/simulate`) are counterfactual sensitivity models explicitly labelled **`"Scenario Simulation — Not an Official Forecast"`**.
- **Transparent Data Gaps & Screening Caveats:**
  - Live plant-level CPCB AQI telemetry is unconfigured; industrial hub simulations disclose empirical capacity/wind proxies rather than fabricating station readings.
  - Upstream Open-Meteo historical archive column `uv_index_max` is `100%` missing (`120,549/120,549` rows) and excluded from core model features.
  - District-level crop-yield forecasting remains disabled (`yield_forecasting_enabled = False`) due to incomplete district DES APY series.
  - Heavy rainfall (`>64.5 mm`) and rainfall + soil-moisture waterlogging indicators represent **pluvial meteorological screening**, not hydrodynamic riverine floodplain inundation models.

### Citation

```bibtex
@software{climatetwin_ai_chhattisgarh_2026,
  title   = {ClimateTwin AI: Uncertainty-Aware Multi-Sector Climate Digital Twin for Chhattisgarh},
  author  = {Dewangan, Diksha and Contributors},
  year    = {2026},
  url     = {https://github.com/dikshadewangan21/Climate-Digital-Twin},
  note    = {Research prototype (branch: research-upgrade) integrating ST-GNN+LSTM, CQR, Localized EnKF, and Industry-Agriculture-Water Nexus analytics across 33 districts.}
}
```
