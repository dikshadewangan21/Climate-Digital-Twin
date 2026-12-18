# ClimateTwin AI — Data Provenance & Quality Registry

## 1. Primary Historical Fused Archive
- **File:** `backend/datasets/fused_chhattisgarh_research.csv` (paired with legacy reference `historical_chhattisgarh.csv`)
- **Verified Temporal Coverage:** `2016-09-13` to `2026-09-13` (**10-year recent-decade reference baseline** — explicitly **not** a 30-year WMO Climatological Normal).
- **Spatial Coverage:** `33` Chhattisgarh districts × `3,653` daily steps = **`120,549` total records**.
- **Required vs. Optional Feature Separation (QC Audit Fix):**
  - During earlier audits, a legacy quality report showed `100% PASS` while silently ignoring a completely empty `uv_index_max` column (`120,549 / 120,549` = `100.0%` missing).
  - The current QC pipeline explicitly separates required dynamic predictors (`16` model features including `temperature_2m_max/min/mean`, `precipitation_sum`, `relative_humidity_2m_mean`, `wind_speed_10m_mean`, `surface_pressure_mean`, `cloud_cover_mean`, `shortwave_radiation_sum`, `et0_fao_evapotranspiration`, `soil_moisture_0_to_7cm_mean`, `soil_moisture_7_to_28cm_mean`, `soil_temperature_0_to_7cm_mean`, `nasa_gwetroot`, `doy_sin`, `doy_cos`) from optional fields (`uv_index_max`).

## 2. Multi-Source Attribution & Refresh Cadence

| Dataset / Provider | Variables Used | Classification | Geographic / Temporal Resolution | Latency & Update Frequency | Verified Limitations |
|---|---|---|---|---|---|
| **Open-Meteo ERA5 / Reanalysis** | Historical daily/hourly temp, precip, RH, wind, pressure, cloud, radiation, ET0 | **Historical Reanalysis** | 33 district centroids (`~25–28 km` ERA5 grid) / Daily | Static archive (`2016-09-13`..`2026-09-13`) | Reanalysis is gridded model assimilation, not direct rain-gauge station telemetry |
| **Open-Meteo Forecast API** | Live current conditions + hourly/daily forecasts + NWP `0–1/1–3/3–9 cm` soil moisture | **Live Model Analysis & Forecast** | 33 district coordinates / Hourly–Daily | Real-time polling (`15 min` configurable scheduler interval) | Subject to upstream API availability; automatic honest fallback without date falsification |
| **ERA5-Land & NASA POWER (`nasa_gwetroot`)** | Root-zone wetness & soil moisture layers (`0–7 cm`, `7–28 cm`) | **Reanalysis / Satellite-Assimilated** | `~9 km` (ERA5-Land) / `~50 km` (POWER) | Daily historical archive + NWP soil persistence table | Never mislabeled as direct in-situ soil probes |
| **IMD 2025 Cross-Validation Archive** | Daily `Tmax`, `Tmin`, gridded `Rainfall` (`2025-01-01`..`2025-12-31`, `n=12,045`) | **Official Gridded Observation Benchmark** | `1.0°` temp / `0.25°` rain interpolated to 33 districts | Historical 2025 benchmark (`master_research_results.json`) | Cross-grid smoothing reduces point extreme peaks |
| **MODIS MOD13Q1 (2025)** | District NDVI / EVI vegetation condition (`modis_2025_vegetation_summary.json`) | **Periodic Satellite Product** | `250 m` aggregated by district / 16-day composite | Periodic (`16-day`), NOT live telemetry | Cloud contamination during peak monsoon months (JJAS) |
| **CEA / Ministry of Coal / IBM / MoS** | 16 verified industrial facilities (thermal plants, coal mines, steel/sponge iron) | **Static Facility Inventory** | Exact lat/lon (Korba, Raigarh, Durg, Raipur, Bilaspur, Janjgir-Champa, Sakti) | Periodic inventory (`nexus_experiments_results.json`) | Live CPCB CEMS stack telemetry & real plant water intake/downtime unavailable (`Data Unavailable`) |
| **CGWRD / CWC / CGWB / DES** | 5 river basin boundaries (Mahanadi, Godavari, Ganga, Brahmani, Narmada) & documented surface runoff | **Official Periodic Water Reference** | Basin-level & district approximations | Static/annual compendium | Sub-basin real-time reservoir inflows & industrial groundwater telemetry unavailable; only Mahanadi (`66.8 BCM` runoff, `50.0 BCM` utilizable, `1.13 BCM` ind. alloc.) has full documented allocations |

## 3. Live Provenance & Integrity Guarantees
- Every `/api/weather/*`, `/api/forecast/research`, and Nexus API endpoint attaches explicit provenance metadata (`source`, `data_type`, `observed_at`, `retrieved_at_utc`, `is_live`, `is_stale`, `fallback_used`, and Module 2 `reliability_grade` `A–D`).
- When Open-Meteo is unreachable, [`weather_service.py`](backend/weather_service.py) preserves original historical observation timestamps rather than rewriting dates to the current calendar day.
