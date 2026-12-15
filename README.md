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
│  • Open-Meteo Forecast & Previous-Runs NWP API (previous_day1/prev_day3)    │
│  • ECMWF ERA5 Atmospheric Reanalysis (2016–2026, 120,549 rows, 33 dists)    │
│  • ECMWF ERA5-Land Soil Moisture (0–7 cm, 7–28 cm) & NASA POWER Wetness     │
│  • MODIS MOD13Q1 250m NDVI (2025) & Independent IMD 2025 Gridded (.grd)     │
│  • Official Sectoral Assets: CEA / MoEFCC EC / CWC Reservoirs / CGWB 2024   │
└────────────────────────────────────┬────────────────────────────────────────┘
                                     │ QC (PASS_CORE_ONLY) & 33-District Graph
                                     ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                        BACKEND (FastAPI + Python 3.14)                      │
│                                                                             │
│  ┌──────────────────────┐ ┌─────────────────────┐ ┌──────────────────────┐  │
│  │  ST-GNN + LSTM & CQR │ │ Localized EnKF Twin │ │  Industry–Agri–Water │  │
│  │  • 4-Head GAT+2L LSTM│ │ • 33x7 State Space  │ │  • 16 Verified Plants│  │
│  │  • 1/3/5/7d Horizons │ │ • Gaspari-Cohn 180km│ │  • Kharif Paddy Stage│  │
│  │  • Disjoint CQR P10/90│ │ • vs EMA Bias-Corr │ │  • CGWRD 5-Basin D/S │  │
│  └──────────────────────┘ └─────────────────────┘ └──────────────────────┘  │
│                                                                             │
│  FastAPI REST Layer (Legacy Compat + Research + /api/nexus/* Endpoints)     │
└────────────────────────────────────┬────────────────────────────────────────┘
                                     │ JSON over HTTP
                                     ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                        FRONTEND (React 19 + Vite 8)                         │
│                                                                             │
│  • 15 Modules: Core Digital Twin + AI Forecast (P10/P50/P90) + EnKF +       │
│    Climate Risk + Industry–Agri Nexus (5 Explorers) + Research Analytics    │
│  • Recharts Visualizations + Leaflet / Google Maps Geospatial Layers        │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 🧠 AI Models, Phase 2 Multi-Seed Benchmarks & Sector Nexus

ClimateTwin AI preserves the original **ClimateLSTM v2** (`backend/ai/model.py`, `saved_models_v2/climate_lstm_best.pth`) while upgrading research evaluation to a **4-way purged chronological split** (`Train <=2022-06-30`, `Val 2022-07-08..2023-06-30`, disjoint `Calib 2023-07-08..2024-06-30`, `Test 2024-07-08..2026-09-13`) across seeds `[42, 101, 202]`:

| Model | $T_{\max}$ MAE (3-Seed Mean $\pm$ SD) | $T_{\max}$ RMSE (Mean) | $T_{\max}$ Skill Score | Rain MAE (Mean) | Rain CSI ($\ge 2.5\,\text{mm}$) | Soil M MAE |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Persistence *(deterministic)* | 1.8222 | 2.4449 | 0.0000 | 5.5040 | 0.5561 | 0.0188 |
| Seasonal Climatology *(determ.)* | 1.8205 | 2.3194 | 0.1000 | 4.4405 | 0.6268 | 0.0327 |
| Random Forest | 1.6207 ± 0.0021 | 2.1128 | 0.2532 | 4.4349 | 0.6351 | 0.0207 |
| XGBoost | 1.5514 ± 0.0014 | 2.0353 | 0.3069 | 4.4358 | 0.6441 | 0.0175 |
| ClimateLSTM (Chronological) | **1.5216 ± 0.0099** | 2.0172 | 0.3192 | **3.9579** | 0.6543 | **0.0173** |
| GRU | **1.5216 ± 0.0122** | 2.0172 | 0.3192 | 4.0671 | **0.6559** | 0.0201 |
| **ST-GNN + LSTM (Proposed)** | 1.5265 ± 0.0157 | **2.0160** | **0.3201** | 3.9775 | 0.6508 | 0.0177 |

- **Disjoint CQR Uncertainty:** Calibrated exclusively on `2023–2024` held-out calibration samples, achieving **`80.84%` overall P10–P90 coverage** (target `80%`, `CRPS = 1.4156`; `73.38%` during extreme heat $\ge 38.4^\circ\text{C}$, `56.11%` during heavy rain $\ge 15\,\text{mm}$).
- **Spatial Generalization (6 Masked Held-Out Districts):** `ST-GNN + LSTM` improves $T_{\max}$ MAE over graph-free `LSTM` on all 6 simulated unmonitored districts by **12.59%–17.95%**.
- **Causal EnKF vs. EMA Bias Correction:** Localized EnKF cuts 1-day $T_{\max}$ MAE from `1.3907°C` to **`1.1728°C` (`-15.67%`)**, significantly beating a causal 14-day EMA bias-correction baseline (`1.3485°C`, $\Delta = 0.1757 \pm 0.0279^\circ\text{C}$).
- **Fair 2025 NWP Comparison ($n=12,045$):** Against genuine `previous_day1` (`1.104°C`) and `previous_day3` (`1.289°C`) NWP runs, DL models outperform operational NWP on both 1-day (`3.273–3.319` vs `3.561 mm`) and 3-day (`3.633–3.667` vs `4.103 mm`) rainfall MAE.
- **Chhattisgarh Climate–Industry–Agriculture Nexus (`/api/nexus/*`):** Evaluates 16 verified coal, thermal, steel & DRI complexes (`57.50–64.82` vulnerability index), 33-district Kharif paddy phenological stress (`+9.03`-pt early nursery peak vs uniform averaging), 6-regime CGWRD/CWC/CGWB shared water pressure (**Korba `68.83` combined -> `49.90` with SRI/AWD + ZLD**), and Noisy-OR compound hotspots (`LM = 2.153x` joint heat-drought tail dependence).

---

## 📊 Datasets & Data Pipeline

1. **Live & Fair NWP Feeds:** Open-Meteo Forecast API and Previous-Runs NWP API (`previous_day1` & `previous_day3`, 2025) with retrieval timestamps and local fallback.
2. **ERA5 & ERA5-Land Archive:** `backend/datasets/historical_chhattisgarh.csv` (`120,549` rows, `2016-09-13` to `2026-09-13`, 33 districts) fused with ERA5-Land `0–7 cm` / `7–28 cm` soil moisture and NASA POWER `GWETTOP`/`GWETROOT` (`uv_index_max` `100%` missing documented transparently as optional under `PASS_CORE_ONLY`).
3. **IMD 2025 Observational Validation:** `Rainfall_ind2025_rfp25.grd` (0.25°) and `temperature_2025.grd` (1.0°) processed via bilinear interpolation (`08:30 IST` `+1d` rainfall shift raises CSI `0.5399 -> 0.5796`).
4. **MODIS MOD13Q1 v061 NDVI:** 2025 16-day 250m composites across all 33 districts (`759` observations, `r = 0.4087` with NASA `GWETROOT`).
5. **Sectoral Registry Provenance:** MoEFCC EC, CEA, Ministry of Coal / SECL, NTPC, SAIL, CWC reservoir FRL volumes, CGWRD 5 river basins, and CGWB March 2024 groundwater resources (`14.18 BCM` recharge, `47.32%` extraction); incomplete district DES APY yield tables explicitly disclosed (`yield_forecasting_enabled = False`).

---

## 📁 Project Structure

```text
Climate-Digital-Twin/
├── backend/
│   ├── ai/                    # Preserved ClimateLSTM v1/v2 model & scripts
│   ├── api/                   # compat.py, research.py, nexus.py, weather.py, climate.py, simulate.py, ai_predict.py, forecast.py, health.py, predict.py
│   ├── assimilation/          # Localized EnKF & DigitalTwinManager
│   ├── data/                  # district_graph.py, era5_land.py, imd_validation.py, satellite_ndvi.py, open_meteo_nwp.py, quality_control.py, multi_source_fusion.py
│   ├── datasets/              # historical_chhattisgarh.csv, modis_ndvi_chhattisgarh.csv, IMD .grd raw/processed, graph/
│   ├── digital_twin/          # Twin state, simulation, and EnKF facades
│   ├── evaluation/            # run_experiments.py (Exp 1–6), run_nexus_experiments.py (N1–N5), generate_figures.py
│   ├── explainability/        # Integrated Gradients, TreeSHAP & feature ablation
│   ├── models/                # Baselines, MultiHorizonGRU & STGNNLSTM
│   ├── nexus/                 # industrial_vulnerability.py, agricultural_stress.py, water_stress_nexus.py, compound_nexus_risk.py, adaptation_simulator.py
│   ├── risk/                  # IMD heatwave, SPI-30/90, agricultural drought & compound risk
│   ├── saved_models_v2/       # Preserved original v2 ClimateLSTM weights
│   ├── saved_models_research/ # Chronological checkpoints & CQR offsets
│   ├── simulation/            # Physically constrained counterfactual sensitivity engine
│   ├── tests/                 # pytest verification suite
│   ├── training/              # 4-way purged chronological pipeline
│   ├── uncertainty/           # CQR calibration, Pinball, CRPS, PICP, MPIW
│   ├── main.py                # FastAPI entrypoint
│   └── weather_service.py     # Open-Meteo live/historical client + provenance
├── frontend/                  # React 19 + Vite 8 + Tailwind CSS v4 + Recharts + Leaflet/Google Maps
├── research/                  # Phase 1 + Phase 2 Nexus docs, results/ (CSV/JSON), figures/ (14 PNGs)
└── docs/                      # PROJECT_AUDIT.md, PHASE2_VERIFICATION_REPORT.md, DATA_DICTIONARY.md, DATA_SOURCES.md, IMPLEMENTATION_REPORT.md, PHASE2_IMPLEMENTATION_REPORT.md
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
| `GET` | `/api/digital-twin/assimilation-eval` | Causal historical EnKF vs EMA bias-correction evaluation (Experiment 4) |
| `GET` | `/api/risk/extreme-events` | Official IMD heatwave, SPI-30/90 meteorological drought, agricultural drought, compound risk & CSI/POD/FAR |
| `POST` | `/api/scenario`, `/simulate`, `/api/simulation/advanced` | Preserved and advanced multi-hazard What-If sensitivity simulations |
| `GET` | `/api/research/overview`, `/benchmarks`, `/uncertainty`, `/explainability`, `/graph` | Experiment 1–6 multi-seed metrics, CQR validation, Integrated Gradients, TreeSHAP & 33-district spatial graph |
| `GET` | `/api/nexus/overview`, `/industrial`, `/agricultural`, `/water-stress`, `/compound-risk` | Phase 2 Chhattisgarh Industry–Agriculture–Water Nexus explorers & verified asset registries |
| `POST` | `/api/nexus/adaptation/simulate` | Counterfactual adaptation scenario analysis (irrigation efficiency & industrial ZLD recycling) |

---

## 🧪 Reproducing Research Experiments, Figures & Tests

From `backend/`:
```bash
python -m evaluation.run_experiments        # Runs Phase 2 Experiments 1–6 (3 seeds) -> research/results/
python -m evaluation.run_nexus_experiments  # Runs Nexus Experiments N1–N5 -> research/results/
python -m evaluation.generate_figures       # Generates 14 figures -> research/figures/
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
