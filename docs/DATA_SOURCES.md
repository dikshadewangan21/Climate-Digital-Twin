# Data Sources, Access Protocols, Licensing & Scientific Distinctions

## 1. Scientific Distinction: Reanalysis vs. Direct Observation
ClimateTwin AI strictly separates **gridded reanalysis inputs** from **independent observation-based evaluation data**:
- **ECMWF ERA5 & ERA5-Land** (via Open-Meteo Archive API) and **NASA POWER** (MERRA-2/CERES) are *reanalysis/assimilated model-gridded products*. They provide spatially and temporally complete multi-variable coverage across all 33 Chhattisgarh districts from 2016 to 2026.
- **India Meteorological Department (IMD) Gridded Datasets** (`Rainfall_ind2025_rfp25.grd` at 0.25° and `temperature_2025.grd` at 1.0°) are *station-interpolated observational reference products* (Pai et al., 2014; Srivastava et al., 2009). They are **never** mixed into ERA5 training inputs for the 2016–2022 period and instead serve as an **independent 2025 cross-validation benchmark**.
- **Open-Meteo Live & Previous-Runs NWP APIs** provide real-time operational NWP analyses/forecasts and historical NWP forecasts for operational comparison; they are explicitly labeled as NWP model outputs rather than direct in-situ AWS measurements.

---

## 2. Integrated Sources

| Source | Endpoint / File | Variables | Resolution | Period | Auth / License |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Open-Meteo ERA5 Archive** | `backend/datasets/historical_chhattisgarh.csv` (`models=era5`) | Tmean, Tmax, Tmin, Precip, RH, Wind, Pressure, Cloud, Radiation, ET0 | ~0.25° (ERA5) | `2016-09-13` to `2026-09-13` | Public API / CC BY 4.0 |
| **Open-Meteo ERA5-Land** | `https://archive-api.open-meteo.com/v1/archive` (`models=era5_land`) | `soil_moisture_0_to_7cm_mean`, `soil_moisture_7_to_28cm_mean`, `soil_temperature_0_to_7cm_mean` | ~9 km (0.1°) | `2016-09-13` to `2026-09-13` | Public API / CC BY 4.0 (Copernicus C3S) |
| **NASA POWER v2 (AG)** | `https://power.larc.nasa.gov/api/temporal/daily/point` | `GWETTOP`, `GWETROOT`, `ALLSKY_SFC_SW_DWN` | 0.5° × 0.625° | `2016-09-13` to `2026-09-13` | Public NASA Open Data (no key required) |
| **IMD Gridded Rainfall (2025)** | `backend/datasets/raw/rainfall/Rainfall_ind2025_rfp25.grd` | Daily accumulated rainfall (08:30–08:30 IST) | 0.25° × 0.25° | `2025-01-01` to `2025-12-31` | IMD Gridded Data Archive |
| **IMD Gridded Temperature (2025)** | `backend/datasets/raw/temperature/temperature_2025.grd` | Daily maximum temperature ($T_{\max}$, mean 32.16°C) | 1.0° × 1.0° | `2025-01-01` to `2025-12-31` | IMD Gridded Data Archive |
| **Open-Meteo Forecast & Previous Runs** | `api.open-meteo.com` & `previous-runs-api.open-meteo.com` | Live weather, 7-day NWP, 2025 fair `previous_day1`/`previous_day3` hourly NWP forecasts | ~9–11 km | Live + 2025 archive | Public API / CC BY 4.0 |
| **ORNL DAAC MODIS MOD13Q1 v061** | `https://modis.ornl.gov/rst/api/v1/MOD13Q1` | `250m_16_days_NDVI` (`759` composites, 33 districts) | 250 m / 16-day | Optional / Cached (`2025`) | NASA EOSDIS / ORNL DAAC Public REST API |
| **Industrial Statutory Registries** | MoEFCC EC / CEA / Ministry of Coal / NTPC / SAIL / SECL / GEM | Capacity (MW/MTPA), coordinates, status, water source for 16 facilities | Point centroids | 2024–2025 | Public Government / Regulatory Disclosures |
| **CGWRD / CWC / CGWB Water Data** | `cgwrd.in`, `cwc.gov.in`, CGWB March 2024 | 5 basin catchments, 3 CWC reservoir FRL volumes, state groundwater extraction (`47.32%`) | Basin / State | March 2024 / Basin Norms | Official GoCG & Govt. of India Water Records |
| **Dept. of Agriculture CG / DES** | `data.desagri.gov.in`, `revenue.cg.nic.in` | State paddy area (~3.7–3.8 M ha) + 6 district benchmarks (full 33-district bifurcation APY flagged incomplete) | State / District refs | Published Ref Series | Official Agricultural Statistics |

---

## 3. Download Procedures & Optional Dataset Configuration
1. **ERA5-Land & NASA POWER:** Automatically downloaded and cached on first call by `backend/data/multi_source_fusion.py::build_fused_research_dataset()`.
2. **IMD 2025 `.grd` Files:** Binary float32 arrays stored locally in `backend/datasets/raw/{rainfall,temperature}/`. Extracted to 33 district centroids via bilinear interpolation in `backend/data/imd_validation.py`.
3. **Accumulation Period Alignment:** IMD rainfall ends at `08:30 IST` on the nominal date, whereas ERA5 daily sums cover `00:00–23:59 IST`. Evaluation explicitly tests `0d`, `-1d`, and `+1d` shifts; `+1d` alignment raises correlation from `r = 0.5345` to `r = 0.5511` and Rainy-Day CSI from `0.5399` to `0.5796`.
4. **MODIS MOD13Q1 NDVI (Optional):** Because ORNL DAAC restricts each REST request to 10 composite tiles (~10–15 s/request), MODIS downloading is optional and resumable (`backend/data/satellite_ndvi.py::fetch_modis_ndvi_window`). When MODIS cache is absent, agricultural drought assessment relies on ERA5-Land `0–28 cm` soil moisture and NASA POWER `GWETROOT` root-zone wetness without breaking any pipeline.
