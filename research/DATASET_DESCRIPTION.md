# Dataset Description

## 1. Multi-Source Fused Dataset (`fused_chhattisgarh_research.csv`)
- **Spatial Domain:** All 33 districts of Chhattisgarh, India ($18.39^\circ\text{N}$–$23.80^\circ\text{N}$, $80.83^\circ\text{E}$–$84.14^\circ\text{E}$; elevations $225\,\text{m}$–$782\,\text{m}$).
- **Temporal Domain:** `2016-09-13` to `2026-09-13` ($3,653$ consecutive daily records per district; $120,549$ total rows).
- **Dynamic Model Features ($F = 16$):**
  1. Atmospheric (`Open-Meteo ERA5`): `temperature_2m_mean`, `temperature_2m_max`, `temperature_2m_min`, `precipitation_sum`, `relative_humidity_2m_mean`, `wind_speed_10m_mean`, `surface_pressure_mean`, `cloud_cover_mean`, `shortwave_radiation_sum`, `et0_fao_evapotranspiration`.
  2. Land-Surface (`Open-Meteo ERA5-Land`): `soil_moisture_0_to_7cm_mean`, `soil_moisture_7_to_28cm_mean`, `soil_temperature_0_to_7cm_mean`.
  3. Satellite Agro-Hydrology (`NASA POWER v2`): `nasa_gwetroot` (root-zone wetness).
  4. Calendar Harmonics: `doy_sin`, `doy_cos`.
- **Prediction Targets ($D = 7$):** `temperature_2m_max`, `temperature_2m_min`, `temperature_2m_mean`, `precipitation_sum`, `relative_humidity_2m_mean`, `wind_speed_10m_mean`, `soil_moisture_0_to_7cm_mean`.

## 2. Quality Control Audit
Running `backend/data/quality_control.py` on the fused 120,549-row archive verified:
- **Duplicates Removed:** `0`
- **Incomplete Districts:** `0` (all 33 districts contain complete `3,653`-day coverage)
- **Spatial Outliers:** `0`
- **Thermal Consistency Violations ($T_{\min} > T_{\text{mean}}$ or $T_{\text{mean}} > T_{\max}$):** `0`
- **Legacy Absent Column:** `uv_index_max` was 100% missing (`120,549` NaNs) in the source CSV and excluded from modeling inputs.
- **Final QC Flag Distribution:** `120,549` rows flagged `PASS` (`100.0%`).

## 3. Independent Validation & Optional Satellite Data
- **IMD 2025 Gridded Reference:** `Rainfall_ind2025_rfp25.grd` ($0.25^\circ$, 365 days) and `temperature_2025.grd` ($1.0^\circ$, 365 days, identified as daily $T_{\max}$ with mean $32.16^\circ\text{C}$), bilinearly interpolated to the 33 district centroids ($n = 12,045$ pairs).
- **Open-Meteo Previous Runs NWP Archive (2025):** $11,315$ district-day operational NWP forecasts retrieved for 2025 ML-vs-NWP benchmarking.
- **MODIS MOD13Q1 v061:** Optional 250m 16-day NDVI enrichment via ORNL DAAC REST API.
