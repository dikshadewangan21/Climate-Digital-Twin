# ClimateTwin AI — Phase 0 Complete Limitations & Implementation Audit

**Audit Date:** 2026-12-19  
**Repository:** `https://github.com/dikshadewangan21/Climate-Digital-Twin` (`research-upgrade` / `main` @ `28eadb4`)  
**Scope:** Backend (`backend/`), Frontend (`frontend/src/`), Saved Models (`backend/saved_models_v2/`, `backend/saved_models_research/`), Persistent Digital Twin State (`climatetwin_state.db`), Research Artifacts (`research/results/`, `research/figures/`, `docs/`).

---

## 1. Executive Summary

Prior engineering cycles built a substantial foundation—including 33-district geospatial boundaries, Open-Meteo live & forecast ingestion, SQLite/SQLAlchemy Digital Twin persistence (Alembic migrations `0001`–`0003`), Modules 1–9 (Probabilistic Forecasts + Rainfall-Regime Calibration, Provenance, Mitigation Sandbox, Dynamic Compound Vulnerability, Mobility Corridors, Mann–Kendall/ETCCDI Trends, Historical Event Replay, Seasonal Drift Monitoring, Evidence Exporter), Phase 2 Nexus services, and a de-jargonized React + MapLibre 3D dashboard.

However, a deep audit of actual source files, SQLite state, saved checkpoints, and live startup behavior identified **one critical runtime synchronization bug** and **several unresolved scientific/research evaluation & documentation gaps** that must be fixed rather than assumed working.

---

## 2. Status Matrix: Solved vs. Partially Solved vs. Unresolved / Broken

| Area | Current Status | Evidence & Technical Assessment |
|---|---|---|
| **33-District Geospatial Platform & 3D Map** | **SOLVED** | Interactive MapLibre 3D terrain & Esri/OSM light cartographic maps covering all 33 Chhattisgarh districts (`ClimateMap3D.jsx`, `ClimateMap.jsx`). |
| **Historical Dataset Audit & QC** | **SOLVED (with disclosed gap)** | `fused_chhattisgarh_research.csv` verified at `120,549` rows across `33` districts (`2016-09-13` to `2026-09-13`). `uv_index_max` is `100%` missing and separated cleanly as optional (`master_research_results.json`). |
| **Leakage-Safe Chronological Split** | **SOLVED** | Purged 4-way split (`train_days=2104`, `val_days=352`, `calib_days=353`, `test_days=792`, `embargoed_boundary_days=39`); legacy `backend/scripts/prepare_training.py` preserved only as historical artifact. |
| **Causal EnKF Observation Alignment** | **SOLVED** | 24h observation alignment replaced instantaneous 15:15 IST injection, eliminating the `+6.112°C` artificial innovation spike (`SCIENTIFIC_MODEL_VALIDATION_REPORT.md` reports `-15.67%` 1-day Tmax MAE improvement). |
| **Autonomous Startup & Scheduled Digital Twin Sync** | **BROKEN (CRITICAL BUG)** | In `backend/services/sync_scheduler.py`, `execute_sync_cycle(trigger="manual", *, force_refresh=False, refresh_soil=True)` enforces keyword-only args (`*`), while `_scheduler_loop()` calls `execute_sync_cycle` positionally (`"startup", False, True` on L730 and `"scheduled", True, True` on L741). Live server logs prove every startup and scheduled run crashes with `TypeError: execute_sync_cycle() takes from 0 to 1 positional arguments but 3 were given`. `sync_runs` shows 18 rows (manual runs succeed; 0 startup/scheduled completions). |
| **Forecast Verification Feedback Loop** | **PARTIALLY SOLVED** | Alembic migrations `0001`–`0003` and persistence tables exist (`forecast_records: 144` rows), but `forecast_verifications` currently has `0` rows because autonomous background verification never runs while `_scheduler_loop()` crashes and live target windows must elapse. |
| **Extended Statistical Forecast Validation ($R^2$, MAPE, Seasonal, Dry-Spell)** | **UNRESOLVED / MISSING** | `master_research_results.json` (`exp1_model_comparison`) evaluates MAE, RMSE, bias, and heavy-rain CSI/POD/FAR, plus IMD 2025 benchmark (`n=12,045`, Tmax `MAE=1.154`, `r=0.9519`), **but omits $R^2$, MAPE (on strictly positive bounded fields), Seasonal breakdown (`DJF/MAM/JJAS/ON`) across all 7 models, and Dry-spell detection metrics**. |
| **Conformal Prediction (CQR) & Calibration** | **PARTIALLY SOLVED** | Overall P10–P90 coverage verified (`0.8084` calibrated vs `0.8083` uncalibrated; `MAM` summer drops to `0.7528`, `extreme_heat_tmax >= 38.4` is `0.7338`, and `heavy_rain_15mm` is `0.5611`—honestly disclosed). Regime-specific exceedance probability + Brier evaluation added in Module 1. |
| **Out-of-Distribution (OOD) Runtime Flagging** | **UNRESOLVED / MISSING** | `POST/GET /api/forecast/research` loads `feature_scaler.pkl` but does not evaluate z-score distance or `[p01, p99]` bounds against training-split feature distributions (`2016–2022`) to warn when live inputs fall outside validated conditions. |
| **Explainability (IG + TreeSHAP + Permutation Importance)** | **PARTIALLY SOLVED** | `backend/explainability/shap_explainer.py` implements Integrated Gradients, TreeSHAP, and feature-group masking ablation (`exp6`), **but lacks Permutation Feature Importance** measuring $\Delta\text{MAE} / \Delta\text{RMSE}$ directly on the locked test split. |
| **Modules 3–9 (Nexus, Mitigation, Mobility, Trends, Replay, Drift, Export)** | **SOLVED (with external data caveats)** | All modules implemented and backed by documented empirical formulas or archived datasets (`2016–2026` baseline clearly marked as not a 30-year WMO normal). Live CPCB continuous stack/AQI feeds and full district DES crop yields remain externally unavailable and are disclosed transparently. |
| **Dependency Manifest Completeness** | **UNRESOLVED** | `backend/requirements.txt` omits runtime-imported packages (`scipy`, `xgboost`, `shap`, `matplotlib`). |

---

## 3. Root Causes & Prioritized Remediation Plan

1. **Priority 1 — Fix Digital Twin Autonomous Sync (`sync_scheduler.py` + Regression Test):**
   - Replace positional arguments in `_scheduler_loop()` (lines 730 and 741) with explicit keyword arguments (`trigger="startup", force_refresh=False, refresh_soil=True` and `trigger="scheduled", force_refresh=True, refresh_soil=True`).
   - Add automated regression test proving `_scheduler_loop()` calls `execute_sync_cycle` without `TypeError`.
   - Fix `backend/requirements.txt` by pinning missing runtime scientific dependencies.
2. **Priority 2 — Runtime Out-of-Distribution (OOD) Flagging (`/api/forecast/research`):**
   - Compute per-feature z-scores relative to `feature_scaler` (`mean_` and `scale_` fit strictly on `2016–2022` training split), flag inputs exceeding `|z| > 3.5`, and expose `ood_assessment` cleanly in the API and UI warning banner.
3. **Priority 3 — Complete Missing Scientific Validation & Permutation Explainability:**
   - Extend `backend/explainability/shap_explainer.py` with `compute_permutation_importance()` and wire it into `/api/research/explainability`.
   - Run leakage-free evaluation across the locked Test split (`2024-07-08` to `2026-09-13`) using saved checkpoints (`st_gnn_lstm_best.pth`, `climate_lstm_best.pth`, `gru_baseline.pth`, `xgboost_forecaster.pkl`, `Persistence`, `SeasonalClimatology`) to record **$R^2$, valid-domain MAPE, Seasonal MAE/RMSE (`DJF/MAM/JJAS/ON`), Dry-spell Precision/Recall/F1/CSI, and Permutation Importance** into `research/results/extended_validation_metrics.json` + CSVs + 300-DPI figures (`fig18`, `fig19`).
4. **Priority 4 — Complete Research Paper & Technical Documentation Package:**
   - Produce standalone peer-reviewable research documents (`RESEARCH_METHODOLOGY.md`, `DATA_PROVENANCE.md`, `MODEL_VALIDATION.md`, `UNCERTAINTY_ANALYSIS.md`, `DIGITAL_TWIN_ARCHITECTURE.md`, `CLIMATE_NEXUS_RESULTS.md`, `LIMITATIONS_AND_FUTURE_WORK.md`, `RESEARCH_RESULTS.md`, and `CLIMATETWIN_FINAL_RESEARCH_UPGRADE_REPORT.md`) grounded strictly in observed files and experiment outputs.
