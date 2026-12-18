# Data Source & Provenance Registry — ClimateTwin AI

This registry documents every external weather, climate reanalysis, satellite vegetation, hydrological, industrial, and agricultural dataset used across **ClimateTwin AI**, including authentic provider access, update cadence, spatial resolution, licensing, and strict non-fabrication guardrails.

---

## 1. Real-Time & Near-Real-Time Weather Providers

| Provider | Endpoint / Documentation | Variables Integrated | Spatial / Temporal Resolution | Auth / Key | Refresh & Cache Policy |
|---|---|---|---|---|---|
| **Open-Meteo Forecast API** | `https://api.open-meteo.com/v1/forecast` ([open-meteo.com/en/docs](https://open-meteo.com/en/docs)) | `temperature_2m`, `relative_humidity_2m`, `precipitation`, `wind_speed_10m`, `pressure_msl`, `cloud_cover`, daily min/max/mean, `precipitation_sum`, `shortwave_radiation_sum`, `et0_fao_evapotranspiration`, hourly `temperature_2m`, hourly `soil_moisture_0_to_1cm / 1_to_3cm / 3_to_9cm` | 33 Chhattisgarh district coordinates (single batched HTTP request per cycle); hourly + current (`Asia/Kolkata`) | None (CC BY 4.0) | Autonomous background sync (`SYNC_INTERVAL_MINUTES=30`); 15-minute TTL cache (`WEATHER_CACHE_TTL_MINUTES=15`) |
| **Open-Meteo Historical / Archive API** | `https://archive-api.open-meteo.com/v1/archive` ([open-meteo.com/en/docs/historical-weather-api](https://open-meteo.com/en/docs/historical-weather-api)) | `models="era5"` for atmospheric climate history (`/climate/history/{id}`, `/climate/summary/{id}`); `models="era5_land"` for daily `soil_moisture_0_to_7cm_mean`, `soil_moisture_7_to_28cm_mean`, `soil_temperature_0_to_7cm_mean` | ~0.25° ERA5 atmospheric grid; ~0.1° (~9–11 km) ERA5-Land reanalysis; daily series with ~5–6 day publication latency | None (CC BY 4.0) | Periodic background refresh (minimum 6h interval) via `refresh_era5_land_soil_moisture()` |

> **Critical Correction:** `/climate/history/{id}` and `/climate/summary/{id}` query `models="era5"` and are explicitly labeled **Open-Meteo Archive API (ECMWF ERA5 Historical Reanalysis)** — never mislabeled as `ERA5-Land`.

---

## 2. Historical Benchmark & Satellite Reference Datasets

| Dataset | Local Artifact / Origin | Date Coverage | Purpose | Provenance & Limitations |
|---|---|---|---|---|
| **Fused 33-District Research Archive** | `backend/datasets/fused_chhattisgarh_research.csv` | `2016-09-13` to `2026-09-13` (120,549 daily records) | Model training/validation/test benchmark & static end-of-archive hazard baseline | Frozen research dataset; used as fallback ONLY with original timestamps (`fallback_used=True`, `is_live=False`), NEVER rewritten to current dates |
| **IMD Gridded Daily Rainfall** | `imdlib` NetCDF validation benchmark (2025 test year) | 2025 seasonal validation | Independent precipitation validation reference (`imd_2025_validation`) | Daily accumulation alignment documented in `docs/DATA_SOURCES.md` |
| **NASA MODIS MOD13Q1 NDVI** | NASA AppEEARS / ORNL DAAC MODIS MOD13Q1 v061 (`250m` 16-day composite) | 2025 composite window | Agricultural vegetative drought & Kharif paddy anomaly context | Periodic satellite product; tagged `PERIODIC DATA` with composite period preserved |
| **Soil Moisture Persistence Dual-Track** | SQLite table `soil_moisture_observations` | Periodic (`ERA5-Land` ~5–6d lag) + Hourly NWP (`0-7 cm` weighted depth average) | Replaces frozen `2026-09-13` `0.421 m³/m³` column cleanly across EnKF & current risk screening | Weighted average: $(1\cdot SM_{0\text{–}1} + 2\cdot SM_{1\text{–}3} + 4\cdot SM_{3\text{–}9}) / 7$; source (`ERA5-Land` vs `Open-Meteo IFS`) and exact `observed_date` always stored |

---

## 3. Phase 2 Multi-Sector Nexus Reference Sources (Official Benchmarks Only)

| Sector Module | Official Sources | Observed / Publication Period | Measured vs Model-Derived Classification |
|---|---|---|---|
| **Industrial Vulnerability** (`/api/nexus/industrial`) | CEA Thermal Registry, Ministry of Coal / SECL, SAIL / MoEFCC EC Disclosures, Global Energy Monitor | 2024–2025 installed capacities (`16` verified coal mines, thermal plants, steel, aluminium, DRI plants) | Coordinates & installed capacity: verified registry metadata. H-E-S-AC vulnerability scores: model-derived (`static_inventory_plus_historical`). Plant water intake / downtime: **not fabricated** (disclosed unavailable). |
| **Agricultural Stress** (`/api/nexus/agricultural`) | Dept. of Agriculture CG / DES Benchmarks + MODIS MOD13Q1 + Kharif Paddy Phenology Calendar | 2025 satellite composites & Kharif stage windows | Stage-specific climate stress index: model-derived. District crop-yield forecasting: **intentionally disabled** due to incomplete post-2022 33-district DES APY series. |
| **Shared Water Stress** (`/api/nexus/water-stress`) | CGWRD (5 Basins), CWC Reservoir FRL Live Storage (Hasdeo Bango, Gangrel, Tandula), CGWB Dynamic Groundwater Resources | **March 2024** CGWB Assessment (47.32% stage of extraction) | Official 2024 hydrologic benchmarks tagged `PERIODIC DATA` with explicit note: *not live 2026 piezometer/dam telemetry*. Demand-to-Supply ratios across 6 regimes: model proxies. |
| **Compound Risk & Adaptation** (`/api/nexus/compound-risk`, `/api/nexus/adaptation/simulate`) | Historical Joint Heat–Drought Tail Dependence (`LM`) + Counterfactual Sensitivity Simulator | Baseline `2026-09-13` + live weather overlay | Compound risk & adaptation reductions explicitly marked `HISTORICAL` / `SIMULATED` with $\pm 15\%$ parameter uncertainty envelope. |
