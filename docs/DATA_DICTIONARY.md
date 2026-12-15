# Data Dictionary — ClimateTwin AI (Chhattisgarh 33-District Research Platform)

## 1. Fused Daily Climate Dataset (`backend/datasets/fused_chhattisgarh_research.csv`)
**Coverage:** 33 Chhattisgarh districts × 3,653 consecutive days (`2016-09-13` to `2026-09-13`, 120,549 rows).

| Variable | Type | Unit | Source | Description |
| :--- | :--- | :--- | :--- | :--- |
| `date` | string | `YYYY-MM-DD` | Harmonized | Daily calendar date (`Asia/Kolkata`, IST) |
| `district_id` | string | — | `data_locations.py` | Canonical lowercase district slug (33 districts) |
| `district_name` | string | — | `data_locations.py` | Official district name |
| `latitude` | float | degrees N | `data_locations.py` | District representative centroid latitude (18.39°N–23.80°N) |
| `longitude` | float | degrees E | `data_locations.py` | District representative centroid longitude (80.83°E–84.14°E) |
| `elevation_m` | float | meters | SRTM / Open-Meteo DEM | District centroid elevation (225 m – 782 m) |
| `physiographic_zone` | int | `{1, 2, 3}` | Derived | 1 = Northern Hills, 2 = Central Plains, 3 = Bastar Plateau |
| `temperature_2m_mean` | float | °C | Open-Meteo ERA5 | Daily mean 2m air temperature |
| `temperature_2m_max` | float | °C | Open-Meteo ERA5 | Daily maximum 2m air temperature |
| `temperature_2m_min` | float | °C | Open-Meteo ERA5 | Daily minimum 2m air temperature |
| `apparent_temperature_mean` | float | °C | Open-Meteo ERA5 | Daily mean apparent temperature |
| `precipitation_sum` | float | mm/day | Open-Meteo ERA5 | Daily total precipitation |
| `relative_humidity_2m_mean` | float | % | Open-Meteo ERA5 | Daily mean 2m relative humidity |
| `wind_speed_10m_mean` | float | km/h | Open-Meteo ERA5 | Daily mean 10m wind speed |
| `wind_speed_10m_max` | float | km/h | Open-Meteo ERA5 | Daily maximum 10m wind speed |
| `wind_gusts_10m_max` | float | km/h | Open-Meteo ERA5 | Daily maximum 10m wind gusts |
| `surface_pressure_mean` | float | hPa | Open-Meteo ERA5 | Daily mean surface barometric pressure |
| `cloud_cover_mean` | float | % | Open-Meteo ERA5 | Daily mean total cloud cover |
| `shortwave_radiation_sum` | float | MJ/m²/day | Open-Meteo ERA5 | Daily total downward shortwave solar radiation |
| `et0_fao_evapotranspiration` | float | mm/day | Open-Meteo ERA5 | FAO-56 Penman-Monteith reference evapotranspiration |
| `weather_code` | int | WMO code | Open-Meteo ERA5 | WMO weather condition code |
| `soil_moisture_0_to_7cm_mean` | float | m³/m³ | ERA5-Land | Daily mean volumetric soil water (0–7 cm topsoil) |
| `soil_moisture_7_to_28cm_mean` | float | m³/m³ | ERA5-Land | Daily mean volumetric soil water (7–28 cm root zone) |
| `soil_temperature_0_to_7cm_mean` | float | °C | ERA5-Land | Daily mean soil temperature (0–7 cm layer) |
| `nasa_gwettop` | float | 0–1 wetness | NASA POWER v2 | Satellite-assimilated surface soil wetness (0–5 cm) |
| `nasa_gwetroot` | float | 0–1 wetness | NASA POWER v2 | Satellite-assimilated root-zone soil wetness (0–100 cm) |
| `nasa_sw_dwn` | float | MJ/m²/day | NASA POWER v2 | CERES all-sky surface shortwave downward irradiance |
| `rootzone_wetness_anom` | float | z-score | Derived (train-only) | District-month standardized `nasa_gwetroot` anomaly |
| `modis_ndvi` | float | ratio [-0.2, 1] | MODIS MOD13Q1 (opt.) | 250m 16-day NDVI interpolated when fetched |
| `vci_pct` | float | % [0, 100] | Derived (optional) | Vegetation Condition Index derived from MODIS NDVI |
| `uv_index_max` | float | UV index | ERA5 metadata (opt.) | `100%` missing (`NaN`) in upstream `historical_chhattisgarh.csv`; excluded from required features |
| `doy_sin`, `doy_cos` | float | [-1, 1] | Derived | Cyclical day-of-year harmonic encoding |
| `qc_flag` | string | enum | QC Pipeline | `PASS`, `PASS_CORE_ONLY`, `SUSPECT_IMPUTED`, or `FAIL` |
| `qc_notes` | string | tags | QC Pipeline | Diagnostic log of any clipping/imputation applied |
| `data_source_*` | string | provenance | QC Pipeline | Source attribution tags per subsystem |
| `fusion_timestamp_utc` | string | ISO-8601 UTC | QC Pipeline | Timestamp of multi-source fusion build |

---

## 2. Independent IMD 2025 Validation Dataset (`backend/datasets/imd_2025_districts.csv`)

| Variable | Type | Unit | Grid Resolution | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `imd_rainfall_mm` | float | mm/day | 0.25° × 0.25° | Bilinearly sampled from `Rainfall_ind2025_rfp25.grd` (08:30–08:30 IST) |
| `imd_temperature_c` | float | °C | 1.0° × 1.0° | Bilinearly sampled from `temperature_2025.grd` (identified as IMD Daily $T_{\max}$, mean 32.16°C) |

---

## 3. Spatial Graph Artifacts (`backend/datasets/graph/chhattisgarh_33_graph.npz`)

| Array | Shape | Description |
| :--- | :--- | :--- |
| `dist_km` | `(33, 33)` | Pairwise Haversine geodesic distance (km) |
| `adj_binary` | `(33, 33)` | Symmetric binary adjacency ($R = 115\,\text{km} \cup 4\text{-NN}$, 132 undirected edges) |
| `adj_weighted` | `(33, 33)` | Gaussian kernel edge weights ($\sigma = 83.63\,\text{km}$) |
| `adj_norm` | `(33, 33)` | Symmetrically normalized adjacency $\tilde{D}^{-1/2}(A + I)\tilde{D}^{-1/2}$ |
| `static_features` | `(33, 6)` | `[latitude_z, longitude_z, elevation_m_z, zone_north, zone_central, zone_bastar]` |

---

## 4. Phase 2 Multi-Sector Nexus Provenance Registries (`backend/nexus/`)

| Module / Asset | Records / Entities | Source & Coverage | Guardrail Status |
| :--- | :--- | :--- | :--- |
| `VERIFIED_FACILITIES` (`industrial_vulnerability.py`) | 16 verified facilities (Korba, Durg, Raigarh, Raipur, Bilaspur, Janjgir-Champa, Sakti) | MoEFCC EC, CEA, NTPC, SAIL, SECL, GEM | Zero fabricated plant water intake or downtime loss telemetry |
| `PUBLISHED_PADDY_BENCHMARKS` (`agricultural_stress.py`) | State area (`~3.7–3.8 M ha`) + 6 published district benchmarks | Dept. of Agriculture CG / DES refs | `yield_forecasting_enabled = False`; unretrieved 33-district post-2022 APY flagged incomplete |
| `CWC_CGWRD_RESERVOIRS` & `RIVER_BASIN_METADATA` (`water_stress_nexus.py`) | 3 major CWC FRL reservoirs (`4.125 BCM`), 5 CGWRD basins, CGWB March 2024 (`14.18 BCM` recharge, `47.32%` extraction) | CWC / CGWRD / CGWB 2024 | Verified allocations (`1.13 BCM`) separated strictly from modeled $D/S$ pressure proxies |
