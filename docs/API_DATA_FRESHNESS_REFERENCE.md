# API Data Freshness & Provenance Reference

Every climate, weather, forecast, Digital Twin, risk, scenario, and Nexus endpoint exposes structured freshness metadata to prevent misleading labeling of archived, cached, simulated, or unavailable data.

## Standardized Freshness Contract

Every primary API payload emits (directly or under `data_freshness` / `input_freshness`):

| Field | Type | Description |
|---|---|---|
| `source` | `string` | Exact upstream provider or dataset name (e.g., `Open-Meteo Forecast API`, `Open-Meteo Archive API (ECMWF ERA5)`, `Historical Fallback (fused_chhattisgarh_research.csv)`). |
| `data_type` | `string` | Classification: `live_observation`, `forecast`, `historical_reanalysis`, `historical_fallback`, `historical_statistical_model`, `periodic_reference_and_model_proxy`, `periodic_satellite_and_historical`, `static_inventory_plus_historical`, `cached`, `simulated`, or `unavailable`. |
| `observed_at` | `string \| null` | Original meteorological observation timestamp/date (never forged to today during fallback). |
| `retrieved_at_utc` | `string \| null` | Exact UTC ISO-8601 retrieval timestamp when fetched from upstream provider. |
| `valid_time` | `string \| null` | Valid timestamp or forecast target range. |
| `is_live` | `boolean` | `true` strictly when recent non-fallback live observations (age <= 45 min) back the response. |
| `is_stale` | `boolean` | `true` when cached response exceeds freshness window or historical fallback was triggered. |
| `fallback_used` | `boolean` | `true` whenever upstream live provider failed and authentic historical fallback was used. |
| `data_age_minutes` | `number \| null` | Minutes elapsed since `observed_at`. |
| `status` | `string` | `ok`, `cached`, `stale`, `degraded`, or `unavailable`. |

---

## Endpoint Classification Matrix

| Endpoint | Primary Data Type | UI Badge Allowed | Freshness / Persistence Behavior |
|---|---|---|---|
| `GET /weather/district/{id}` & `/weather/point` | `live_observation` / `cached` / `historical_fallback` | `LIVE` / `CACHED` / `HISTORICAL` | 15m TTL cache; outages fall back strictly to historical tail (`<= 2026-09-13`) with `fallback_used=True`. |
| `GET /api/districts` & `GET /api/alerts` | `live_observation` (33-district HTTP batch) | `LIVE` / `CACHED` / `STALE` / `HISTORICAL` | Single batched HTTP fetch via `live_weather_all_33()` plus aggregate `data_freshness` counts (`live_districts`, `fallback_districts`). |
| `GET /climate/history/{id}` & `/climate/summary/{id}` | `historical_reanalysis` (`reanalysis_model="era5"`) | `HISTORICAL` | Explicitly labeled ECMWF ERA5 Historical Reanalysis (`is_live=False`). |
| `GET /api/forecast` & `GET /api/forecast/research` | `forecast` | `FORECAST` | ST-GNN+LSTM CQR multi-horizon quantiles (`1,3,5,7d`) archived to `forecast_records` for 24h realized verification. |
| `GET /api/digital-twin/state` | `live_observation` + `Localized EnKF` | `LIVE` / `CACHED` | Loads latest persisted `SyncRun` & 33 `DistrictTwinSnapshot` rows across server restarts. |
| `POST /api/digital-twin/assimilate` & `POST /api/sync/trigger` | Live 33-district EnKF Sync Cycle | `LIVE` / `STALE` | Acquires distributed `SchedulerLock`, runs batch Open-Meteo + soil moisture refresh + 24h-aligned EnKF + forecast verification. |
| `GET /api/sync/status` & `GET /api/health/providers` | Persistent Operational Telemetry | Monitoring Panel | Reports scheduler state, interval, last/next run UTC, provider latencies, HTTP codes, and failure counts. |
| `GET /api/verification/summary` & `/api/verification/history` | Realized 24h Model Verification | Verification Charts | Scores completed `target_date < today_ist` forecasts against Open-Meteo realized daily obs (MAE, RMSE, Bias, PICP, MPIW). |
| `GET /api/risk/extreme-events` | Split `historical_benchmark_snapshot` + `current_estimated_risk` | `HISTORICAL` + `PERIODIC DATA` | Clearly separates static `2026-09-13` SPI/NDVI/IMD benchmark from current Open-Meteo + soil-moisture hazard screening. |
| `POST /simulate`, `/api/scenario`, `/api/simulation/advanced` | `simulated` | `SIMULATED` | Hypothetical perturbation sensitivity outputs (`is_live=False`). |
| `GET /api/nexus/{overview,industrial,agricultural,water-stress,compound-risk}` | Static / Periodic / Historical + non-blocking live weather context | `HISTORICAL` / `PERIODIC DATA` | Distinguishes verified inventories/CGWB 2024 data from model proxies & live ambient atmospheric context. |
| `POST /api/nexus/adaptation/simulate` | `simulated` | `SIMULATED` | Counterfactual adaptation scenarios with $\pm 15\%$ structural parameter sensitivity band. |
