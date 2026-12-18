# ClimateTwin AI — Digital Twin Architecture & Synchronization Flow

## 1. Closed-Loop Digital Twin Pipeline
ClimateTwin AI links real-world multi-source ingestion to persistent spatial state representation across all **33 districts of Chhattisgarh** via a continuous SQLite/SQLAlchemy state machine (`climatetwin_state.db`, Alembic migrations `0001–0003`):

```
[Open-Meteo Forecast & NWP Soil (15-min poll)] + [ERA5 / NASA POWER Baseline]
                         │
                         ▼ (Provenance Tagging + Temporal Alignment)
             [24h Daily-Mean Observation Operator]
                         │
                         ▼ (Localized EnKF: M=32, L=180km)
     [Persistent 33-District State + Snapshot History (SQLite WAL)]
                         │
            ┌────────────┴────────────┐
            ▼                         ▼
[ST-GNN+LSTM + CQR Forecasts]   [What-If Mitigation & Adaptation Simulators]
            │
            ▼ (Archival -> Elapsed Target Verification)
 [Realized Forecast Verification & Drift Monitor]
```

## 2. Core Components & Reliability Fixes
1. **Autonomous Background Scheduler (`backend/services/sync_scheduler.py`):**
   - Synchronizes all 33 districts automatically at startup and on a configurable `15-minute` cadence using a SQLite distributed leader lock (`scheduler_locks` table) so multi-worker deployments do not trigger duplicate concurrent sync cycles.
   - **Critical Bug Fix (Verified):** Previously `_scheduler_loop()` invoked `execute_sync_cycle("startup", False, True)` positionally against a keyword-only `*` signature, throwing `TypeError` on startup and scheduled ticks. Fixed to explicit keyword invocation (`trigger="startup", force_refresh=False, refresh_soil=True` and `trigger="scheduled", force_refresh=True, refresh_soil=True`) guarded by automated regression testing (`test_scheduler_loop_uses_valid_keyword_arguments`).
2. **Causal 24-Hour EnKF Observation Alignment:**
   - Instantaneous afternoon temperatures (e.g., 15:15 IST) are never directly compared against daily-mean state slots—eliminating the legacy `+6.112°C` spurious innovation spike. Instead, completed 24h daily aggregates and hourly NWP windows undergo innovation diagnostics and outlier screening before updating ensemble states (`M = 32`, Gaspari–Cohn localization `180 km`).
   - Across experimental verification (`SCIENTIFIC_MODEL_VALIDATION_REPORT.md`), causal assimilation reduced 1-day `Tmax` error by **`15.67%`**.
3. **Soil Moisture Persistence (`services/soil_moisture_service.py`):**
   - Replaces static frozen Sept-2026 baseline soil moisture with persistent database updates derived from Open-Meteo hourly soil moisture layers (`0–1 cm`, `1–3 cm`, `3–9 cm` NWP analysis, weighted to `0–7 cm`), retaining the last verified timestamp during outages.
4. **Honest Fallback & Provenance Engine:**
   - Failed external requests never forge current dates onto archived 2016–2026 historical observations (`weather_service._dataset_fallback()`). Every payload exposes `source`, `data_type`, `observed_at`, `retrieved_at_utc`, `is_live`, `is_stale`, `fallback_used`, and `reliability_grade` (`A–D`).
5. **Realized Forecast Archival & Verification Loop:**
   - All `/api/forecast/research` issuances persist target windows (`forecast_records`: `144` rows archived). Verification (`forecast_verifications`) populates strictly after target horizons (`+1d..+7d`) elapse and matched observations become available (`verify_due_forecasts()`), tracking MAE, RMSE, bias, Brier Score, rainfall-regime coverage, and seasonal drift (`DJF`, `MAM`, `JJAS`, `ON`).
