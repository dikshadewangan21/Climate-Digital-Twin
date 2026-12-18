# Real-Time Climate Digital Twin Architecture

## System Dataflow Diagram

```mermaid
flowchart LR
    OM["Open-Meteo Forecast API<br/>(33-District Single HTTP Batch)"] -->|"Live Weather + Hourly NWP Soil (0-9cm)"| WP["weather_provider.py<br/>Retry / Exponential Backoff / Health DB"]
    OMA["Open-Meteo Archive API<br/>(ECMWF ERA5 & ERA5-Land)"] -->|"Periodic 0-7cm & 7-28cm Soil Moisture"| SM["soil_moisture_service.py<br/>(SoilMoistureObservation)"]

    WP -->|"15m TTL Cache"| WS["weather_service.py<br/>(Timestamped Fallback Guardrail)"]
    WS --> SCHED["sync_scheduler.py<br/>(DB SchedulerLock + 30m Lifespan Loop)"]
    SM --> SCHED

    SCHED -->|"7d Window + Persisted Soil"| VAL["enkf_validator.py<br/>(24h Trailing Mean + Outlier/Stale Gate)"]
    VAL -->|"Prior Forecast vs Validated 24h Obs"| ENKF["LocalizedEnKF (M=32, Gaspari-Cohn 180km)<br/>DigitalTwinManager"]
    ENKF -->|"Revised 1/3/5/7d CQR Forecast"| FV["forecast_verifier.py<br/>(ForecastRecord -> ForecastVerification)"]

    ENKF --> DB[("SQLite / PostgreSQL via SQLAlchemy<br/>+ Alembic 0001_digital_twin_tables")]
    FV --> DB
    WP -->|"ProviderHealthEvent"| DB

    DB --> API["FastAPI Routers<br/>(/api/sync/*, /api/digital-twin/*, /api/verification/*,<br/>/api/health/providers, /api/districts, /api/nexus/*)"]
    API --> UI["React Dashboard + Monitoring Panel<br/>(DataFreshnessBadge & Verified Realized Charts)"]
```

---

## Core Architectural Decisions & Scientific Safeguards

### 1. Single-HTTP 33-District Batch Provider Abstraction
- `backend/services/weather_provider.py` defines the `WeatherProvider` abstract interface and `OpenMeteoProvider` implementation.
- Rather than opening 33 parallel TCP connections on `/api/districts`, `/api/alerts`, or Digital Twin syncs, `fetch_all_districts_batch()` requests all 33 lat/lon coordinates in **one** HTTP POST/GET call with exponential backoff retries (`3` attempts), logging latency, HTTP code, sample `observed_at`, and failures into `provider_health_events`.

### 2. Persistent State & Multi-Worker Concurrency Control
- SQLAlchemy 2.0 ORM (`backend/db/models.py`) + Alembic migration (`0001_digital_twin_tables`) persist:
  - `scheduler_locks`: Distributed DB lease lock preventing concurrent sync execution across Uvicorn workers or overlapping manual triggers.
  - `sync_runs`: Full history of startup, scheduled, and manual synchronization jobs (trigger, districts updated/failed, latency, background vs analysis RMSE, soil observation date, error summaries).
  - `district_twin_snapshots`: All 33 districts' prior, 24h-aligned observed, updated analysis states, innovations, and posterior spreads — automatically restored across backend restarts via `load_persisted_twin_state()`.
  - `soil_moisture_observations`: Dual-track daily `0-7 cm` and `7-28 cm` observations (`ERA5-Land` reanalysis + depth-weighted `Open-Meteo IFS` hourly analysis).
  - `forecast_records` & `forecast_verifications`: Chronological multi-horizon forecasts and realized post-target accuracy records.

### 3. Fixing the `6.112°C` EnKF Observation Alignment Bug
- Previously, `api/research.py` placed instantaneous afternoon `current.temperature_2m` into `obs_latest[:, 2]` (daily mean `temperature_2m_mean`) and frozen September 2026 `soil_moisture_0_to_7cm_mean` (`0.421 m³/m³`) into `obs_latest[:, 6]`.
- `services/enkf_validator.py` now computes a genuine **trailing 24-hour hourly mean** (`trailing_24h_hourly_mean`) for `temperature_2m_mean` paired with matching IST daily extremes, enforces thermal bounds (`Tmin <= Tmean <= Tmax`), blocks fallback payloads from live assimilation, rejects duplicate/stale cycles, and gates physical/statistical innovation spikes (`|obs - prior| > threshold`) in `obs_mask`.

### 4. Realized 24-Hour Verification Loop
- Every forecast cycle saves `1, 3, 5, 7`-day predictions (`P10, P50, P90` intervals + point means) with creation date and `target_date`.
- `verify_due_forecasts()` strictly waits until `target_date < today_ist` (completed 24h calendar day — zero partial-day leakage!) and scores MAE, RMSE, Bias, Rainfall MAE, P10–P90 Empirical Coverage (PICP), Mean Interval Width (MPIW), seasonal splits, and extreme-event performance (`Tmax >= 40°C` / `Rain >= 64.5 mm`).
