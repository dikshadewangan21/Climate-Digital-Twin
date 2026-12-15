# ClimateTwin AI: AI-Powered Digital Twin of India's Regional Climate System

> **High-Resolution Climate Intelligence, Spatio-Temporal Prediction, Risk Assessment, and What-If Scenario Simulation**

[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?style=flat&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![PyTorch](https://img.shields.io/badge/PyTorch-2.5+-EE4C2C?style=flat&logo=pytorch&logoColor=white)](https://pytorch.org)
[![React](https://img.shields.io/badge/React-18.3-61DAFB?style=flat&logo=react&logoColor=black)](https://react.dev)
[![Vite](https://img.shields.io/badge/Vite-8.0-646CFF?style=flat&logo=vite&logoColor=white)](https://vitejs.dev)
[![TailwindCSS](https://img.shields.io/badge/Tailwind_CSS-v4-38B2AC?style=flat&logo=tailwind-css&logoColor=white)](https://tailwindcss.com)
[![License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

---

## 📌 Overview

**ClimateTwin AI** is an advanced climate intelligence platform and digital twin of India's regional atmospheric systems, piloted across all **33 districts of Chhattisgarh**. 

Traditional weather reporting websites only present static, point-in-time forecasts without modeling cross-variable climate interactions or allowing exploratory hypothesis testing. ClimateTwin AI bridges this gap by coupling:
1. **Multivariate Spatio-Temporal Deep Learning (PyTorch LSTM)** to capture non-linear atmospheric dynamics.
2. **Interactive Digital Twin Engine** that maintains a live, synchronized digital model of district weather, soil moisture, and atmospheric state.
3. **Interactive Scenario Simulation (What-If Analysis)** enabling climate scientists, urban planners, and disaster management authorities to perturb temperature, rainfall, and humidity to observe projected impacts on heat waves, drought indices, and agricultural risks.

---

## 🎯 Problem Statement

Climate change intensifies extreme weather events—unprecedented heatwaves, erratic monsoon precipitation, and agricultural droughts. Decision makers face several key challenges:
- **Siloed Data**: Historical reanalysis observations, near-real-time satellite telemetry, and weather forecasts reside in disconnected repositories.
- **Lack of Counterfactual Simulation**: Existing meteorological portals tell you what is predicted, but cannot answer *what would happen if average temperature rises by 2.5°C alongside a 20% rainfall deficit?*
- **Delayed Risk Assessment**: Actionable warnings for heat index thresholds and compound extreme weather events frequently arrive too late for proactive mitigation.

ClimateTwin AI solves these challenges by unifying data ingestion, multivariate deep learning inference, risk indices, and counterfactual scenario modeling into an intuitive geospatial web cockpit.

---

## 🚀 Key Features

* **Real-Time Regional Digital Twin**: Live atmospheric state tracking across Chhattisgarh's 33 districts, continuously monitoring temperature, humidity, precipitation, wind speed, solar radiation, and calculated heat index.
* **7-Day Multivariate Deep Learning Forecast**: Auto-regressive multi-step forecast predicting 8 atmospheric and biophysical variables simultaneously.
* **Interactive What-If Scenario Simulator**: Perturb temperature ($\pm 5.0^\circ\text{C}$), precipitation ($\pm 50\%$), and relative humidity ($\pm 20\%$) to simulate ecological stress, drought severity, and heat index shifts in real-time.
* **Compound Extreme Event Risk Engine**: Quantifies heat wave probabilities, drought risk index, flood risk, and agricultural stress with color-coded severity tiers (Low, Moderate, High, Severe).
* **Carbon Calculator & Mitigation Estimator**: Estimates district-level and organizational carbon footprints with sector-wise breakdowns and actionable reduction pathways.
* **Interactive Geospatial Visualizations**: Google Maps platform integration with dynamic heatmaps, district polygon markers, weather layers, and fallback Leaflet tiles for zero-dependency offline exploration.
* **Model Transparency & Verification**: In-app performance dashboards detailing model loss curves (MSE, RMSE, MAE), feature correlations, and real-time backend API latency telemetry.

---

## 🏗️ System Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        MULTI-SOURCE CLIMATE INGESTION                       │
│  • Open-Meteo Forecast & Previous-Runs NWP API (live & 2025 NWP archive)    │
│  • ECMWF ERA5 Atmospheric Reanalysis (2016–2026, 120,549 rows, 33 dists)    │
│  • ECMWF ERA5-Land Soil Moisture (0–7 cm, 7–28 cm) & NASA POWER Wetness     │
│  • MODIS MOD13Q1 250m NDVI (2025) & Independent IMD 2025 Gridded (.grd)     │
└────────────────────────────────────┬────────────────────────────────────────┘
                                     │ QC, Provenance & 33-District Spatial Graph
                                     ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                        BACKEND (FastAPI + Python 3.14)                      │
│                                                                             │
│  ┌─────────────────────────┐ ┌───────────────────────┐ ┌─────────────────┐  │
│  │  ST-GNN + LSTM & CQR    │ │  Localized EnKF Twin  │ │ Risk, XAI & Sim │  │
│  │  • 4-Head GAT + 2L LSTM │ │  • 33x7 State Space   │ │ • IMD Heatwave  │  │
│  │  • 1/3/5/7-day Horizons │ │  • Gaspari-Cohn 180km │ │ • SPI & AgDrght │  │
│  │  • P10/P50/P90 Conformal│ │  • Causal Assimilation│ │ • IG & TreeSHAP │  │
│  └─────────────────────────┘ └───────────────────────┘ └─────────────────┘  │
│                                                                             │
│  FastAPI REST Layer (Legacy Compat + Research, Twin, Risk & XAI Endpoints)  │
└────────────────────────────────────┬────────────────────────────────────────┘
                                     │ JSON over HTTP
                                     ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                        FRONTEND (React 19 + Vite 8)                         │
│                                                                             │
│  • 14 Modules: Home, Dashboard, District Explorer, Climate History,         │
│    AI Forecast (P10/P50/P90), Digital Twin (EnKF), Climate Risk,            │
│    Research Analytics, 14-Day Weather, Scenario Lab, Travel, Compare, Auth  │
│  • Recharts Visualizations + Google Maps JS API / Leaflet OSM Fallback      │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 🧠 AI Models, Uncertainty & Experimental Benchmarks

ClimateTwin AI preserves the original **ClimateLSTM v2** (`backend/ai/model.py`, `saved_models_v2/climate_lstm_best.pth`) while introducing a leakage-free **Spatio-Temporal Graph Attention + LSTM (`STGNNLSTM`)** benchmarked against 6 baselines on an embargoed chronological test split (`2024-07-01` to `2026-09-13`, trained on `2016–2022`, calibrated on `2023–2024H1`):

| Model | Tmax MAE (°C) | Tmax RMSE (°C) | Rain MAE (mm) | Rain CSI (≥2.5mm) | Soil Moisture MAE |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Persistence | 1.8227 | 2.4443 | 5.5402 | 0.5573 | 0.0188 |
| Seasonal Climatology | 1.8218 | 2.3177 | 4.4945 | 0.6277 | 0.0322 |
| Random Forest | 1.6119 | 2.0973 | 4.4139 | 0.6348 | 0.0208 |
| XGBoost | 1.5490 | 2.0278 | 4.4533 | 0.6454 | **0.0174** |
| ClimateLSTM (Chronological) | 1.5149 | **2.0093** | 3.9767 | 0.6560 | 0.0176 |
| GRU | **1.5147** | 2.0105 | 4.0407 | **0.6578** | 0.0197 |
| **ST-GNN + LSTM (Proposed)** | 1.5309 | 2.0204 | **3.9668** | 0.6577 | **0.0174** |

- **Conformal Uncertainty (CQR):** `ST-GNN + LSTM` achieves **`81.49%` P10–P90 coverage** (target `80%`, `CRPS = 1.4034`).
- **Spatial Generalization (6 Held-Out Districts):** `ST-GNN + LSTM` improves $T_{\max}$ MAE over graph-free `LSTM` on all 6 unseen districts by **11.5%–17.7%**.
- **Digital Twin EnKF Assimilation:** Causal EnKF assimilation reduces 1-day $T_{\max}$ MAE from `1.3852°C` to **`1.1530°C` (`-16.76%`)**.
- **Independent IMD 2025 Validation ($n=12,045$):** ERA5 $T_{\max}$ aligns with IMD 1.0° $T_{\max}$ (`r = 0.9519`, `MAE = 1.154°C`); `+1d` accumulation alignment against IMD 0.25° rainfall raises CSI from `0.5399` to `0.5796`.

---

## 📊 Datasets & Data Pipeline

1. **Live & NWP Feeds:** Open-Meteo Forecast API and Previous-Runs NWP API (2025) with retrieval timestamps and local fallback.
2. **ERA5 & ERA5-Land Archive:** `backend/datasets/historical_chhattisgarh.csv` (`120,549` rows, `2016-09-13` to `2026-09-13`, 33 districts) fused with ERA5-Land `0–7 cm` / `7–28 cm` soil moisture and NASA POWER `GWETTOP`/`GWETROOT`.
3. **IMD 2025 Observational Validation:** `Rainfall_ind2025_rfp25.grd` (0.25°) and `temperature_2025.grd` (1.0°) processed via bilinear interpolation.
4. **MODIS MOD13Q1 v061 NDVI:** 2025 16-day 250m composites across all 33 districts (`759` observations, `r = 0.4087` with NASA `GWETROOT`).

---

## 📁 Project Structure

```text
Climate-Digital-Twin/
├── backend/
│   ├── ai/                    # Preserved ClimateLSTM v1/v2 model & scripts
│   ├── api/                   # compat.py, research.py, weather.py, climate.py, simulate.py, ai_predict.py, forecast.py, health.py, predict.py
│   ├── assimilation/          # Localized EnKF & DigitalTwinManager
│   ├── data/                  # district_graph.py, era5_land.py, imd_validation.py, satellite_ndvi.py, open_meteo_nwp.py, quality_control.py, multi_source_fusion.py
│   ├── datasets/              # historical_chhattisgarh.csv, IMD .grd raw/processed, graph/
│   ├── digital_twin/          # Twin state, simulation, and EnKF facades
│   ├── evaluation/            # run_experiments.py (Exp 1–6) & generate_figures.py
│   ├── explainability/        # Integrated Gradients, TreeSHAP & feature ablation
│   ├── models/                # Baselines, MultiHorizonGRU & STGNNLSTM
│   ├── risk/                  # IMD heatwave, SPI-30/90, agricultural drought & compound risk
│   ├── saved_models_v2/       # Preserved original v2 ClimateLSTM weights
│   ├── saved_models_research/ # Chronological checkpoints & CQR offsets
│   ├── simulation/            # Physically constrained counterfactual sensitivity engine
│   ├── tests/                 # pytest verification suite
│   ├── training/              # Leakage-free chronological pipeline
│   ├── uncertainty/           # CQR calibration, Pinball, CRPS, PICP, MPIW
│   ├── main.py                # FastAPI entrypoint
│   └── weather_service.py     # Open-Meteo live/historical client + provenance
├── frontend/                  # React 19 + Vite 8 + Tailwind CSS v4 + Recharts + Leaflet/Google Maps
├── research/                  # 10 research documents, results/ (CSV/JSON), figures/ (10 PNGs)
└── docs/                      # PROJECT_AUDIT.md, DATA_DICTIONARY.md, DATA_SOURCES.md, IMPLEMENTATION_REPORT.md
```

---

## 🛠️ Installation & Setup Guide

### System Prerequisites
- **Python**: Version `3.10` or higher
- **Node.js**: Version `18.x` or higher
- **npm**: Version `9.x` or higher
- **Git**: For version control

---

### Step 1: Clone the Repository

```bash
git clone https://github.com/dikshadewangan21/Climate-Digital-Twin.git
cd Climate-Digital-Twin
```

---

### Step 2: Backend Setup (Python FastAPI)

1. **Navigate to the backend folder**:
   ```bash
   cd backend
   ```

2. **Create and activate a virtual environment**:
   ```bash
   # Windows (PowerShell)
   python -m venv venv
   .\venv\Scripts\Activate.ps1

   # macOS / Linux
   python3 -m venv venv
   source venv/bin/activate
   ```

3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure Environment Variables**:
   Copy the `.env.example` file to `.env`:
   ```bash
   # Windows PowerShell
   Copy-Item .env.example .env

   # Linux/macOS
   cp .env.example .env
   ```
   *(The default settings in `.env.example` work out of the box for local development).*

5. **Start the FastAPI server**:
   ```bash
   python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
   ```

   The backend service will now be active at **`http://localhost:8000`**.  
   Interactive Swagger documentation is available at **`http://localhost:8000/docs`**.

---

### Step 3: Frontend Setup (React 18 + Vite)

1. **Open a new terminal and navigate to the frontend folder**:
   ```bash
   cd frontend
   ```

2. **Install Node dependencies**:
   ```bash
   npm install
   ```

3. **Configure Environment Variables**:
   Copy the frontend `.env.example` file:
   ```bash
   # Windows PowerShell
   Copy-Item .env.example .env

   # Linux/macOS
   cp .env.example .env
   ```

   *(Optional)* To enable Google Maps satellite layers and terrain mode, add your Google Maps JavaScript API key in `frontend/.env`:
   ```env
   VITE_GOOGLE_MAPS_API_KEY="your_google_maps_api_key_here"
   VITE_API_BASE_URL="http://localhost:8000"
   ```
   *Note: If no Google Maps API key is provided, the platform automatically falls back to Leaflet OpenStreetMap tiles without crashing.*

4. **Start the Vite development server**:
   ```bash
   npm run dev
   ```

   Open your browser and navigate to **`http://localhost:5173`**.

---

## 🔌 API Reference (FastAPI Endpoints)

### 1. System & Geospatial Compatibility Routes
| Method | Path | Description |
| :--- | :--- | :--- |
| `GET` | `/`, `/health` | Service status, uptime, and registered route inventory |
| `GET` | `/api/districts` | All 33 Chhattisgarh districts with live Open-Meteo conditions & sector impacts |
| `GET` | `/weather/locations`, `/weather/district/{id}` | District coordinates and 14-day timeline weather (`past 7 + next 7`) |
| `GET` | `/climate/history/{id}`, `/climate/summary/{id}` | Multi-year ERA5-Land historical daily data and climatological summaries |
| `GET` | `/api/compare`, `/api/report`, `/api/alerts`, `/api/pilot-info` | Multi-district comparison, executive briefs, statewide advisories, and pilot metadata |

### 2. Forecasting & Uncertainty
| Method | Path | Description |
| :--- | :--- | :--- |
| `GET` | `/api/forecast`, `/api/v2/forecast` | 7–14 day autoregressive ClimateLSTM v2 forecast |
| `GET` | `/ai/next-day/{district_id}`, `/predict`, `/predict/7days` | Preserved single-step and 7-day ClimateLSTM endpoints |
| `GET` | `/api/forecast/research` | 1, 3, 5, 7-day ST-GNN+LSTM / benchmark forecasts with CQR P10/P50/P90 intervals & heatwave probability |
| `GET` | `/api/model-metrics` | Measured test-split metrics and ST-GNN+LSTM training curves |

### 3. Digital Twin (EnKF), Risk, Explainability & Scenario Simulation
| Method | Path | Description |
| :--- | :--- | :--- |
| `GET` | `/api/digital-twin/state` | Live, ST-GNN+LSTM predicted, and EnKF-updated states across 33 districts |
| `POST` | `/api/digital-twin/assimilate` | Run Localized EnKF assimilation step and generate revised forecasts |
| `GET` | `/api/digital-twin/assimilation-eval` | Causal historical EnKF error-reduction evaluation (Experiment 4) |
| `GET` | `/api/risk/extreme-events` | IMD heatwave, SPI-30/90 meteorological drought, agricultural drought, compound risk & CSI/POD/FAR |
| `POST` | `/api/scenario`, `/simulate`, `/api/simulation/advanced` | Preserved and advanced multi-hazard What-If sensitivity simulations |
| `GET` | `/api/research/overview`, `/benchmarks`, `/uncertainty`, `/explainability`, `/graph` | Experiment 1–6 metrics, CQR validation, Integrated Gradients, TreeSHAP & 33-district spatial graph |

---

## 🧪 Reproducing Research Experiments, Figures & Tests

From `backend/`:
```bash
python -m evaluation.run_experiments    # Runs Experiments 1-6 -> research/results/
python -m evaluation.generate_figures   # Generates 10 figures -> research/figures/
```
From the repository root:
```bash
python -m pytest backend/tests/test_platform.py -v
```

---

## 🗺️ Interactive Maps & Geospatial Configuration

ClimateTwin AI incorporates a **dual-engine geospatial rendering layer**:

1. **Google Maps Platform (Default)**:
   - Uses `@googlemaps/js-api-loader` to dynamically mount interactive Google Maps.
   - Features custom stylized dark-mode map tiles, district boundary markers, and meteorological data overlays.
   - Supports switching between Road, Satellite, and Hybrid viewpoints.

2. **Leaflet OpenStreetMap (Automatic Resilient Fallback)**:
   - If `VITE_GOOGLE_MAPS_API_KEY` is not supplied, expired, or restricted by domain, the map module automatically mounts a **Leaflet OpenStreetMap** layer.
   - Eliminates blank screen errors and ensures all 33 district pins and tooltip popovers remain fully functional in any environment.

---

## 🔒 Authentication & Access Modes

To support both scientific publication review and restricted administrative usage:
- **Public Research Access Mode**: Guest visitors can freely explore all forecast graphs, run What-If simulations, calculate carbon budgets, and inspect district metrics without mandatory registration.
- **Session Authentication**: Includes JSON Web Token (JWT) based user session handling (`/api/auth/login`, `/api/auth/register`) for saving customized simulation parameters, alert thresholds, and district watchlists.

---

## ⚠️ Important Limitations

1. **Pilot Scope**: While the deep learning model architecture and data ingestion pipelines are engineered to scale nationally, the current high-resolution pilot dataset specifically targets the **33 districts of Chhattisgarh**.
2. **Reanalysis vs. Physical In-Situ Telemetry**: Forecast training utilizes ECMWF ERA5-Land reanalysis combined with Open-Meteo observations. Local microclimates (such as dense forest micro-canopies) may exhibit slight localized variations from regional grid centroid estimates.
3. **Exploratory Scenarios**: What-If scenario simulations provide non-linear directional projections based on statistical-physical relationships, designed for decision-support and planning rather than operational weather warnings.

---

## 🔮 Future Roadmap

- [ ] **National Expansion**: Ingestion of grid data covering all 28 states and 8 union territories of India.
- [ ] **ISRO Satellite Feeds**: Integration with **INSAT-3D/3DR** multispectral imagery and **MOSDAC** soil moisture radar datasets.
- [ ] **High-Resolution Urban Heat Modeling**: Sub-kilometer microclimate simulations for tier-1 municipal corporations (Raipur, Bilaspur, Durg-Bhilai).
- [ ] **Agricultural Yield Coupling**: Direct coupling of digital twin climate forecasts with crop simulation models (DSSAT / AquaCrop) to predict paddy and pulse harvest yields.
- [ ] **Automated Alert Webhooks**: SMS and WhatsApp weather anomaly alerts for regional disaster management agencies.

---

## 📄 License & Attribution

This project is licensed under the **MIT License** - see the [LICENSE](LICENSE) file for details.

- **Data Sources**: Open-Meteo Weather API & ECMWF ERA5-Land Reanalysis Dataset.
- **Research & Development**: Developed as part of the **ClimateTwin AI** initiative to advance AI-driven climate resilience and environmental digital twin systems.
