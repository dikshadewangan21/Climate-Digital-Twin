# Phase 2 Verification & Scientific Audit Report

**Audit Date:** 2026-12-16  
**Audited Branch:** `research-upgrade` (commits `de3ad04`, `b4bd8ee`, `720ecd5`)

---

## 1. Verified Features (Confirmed Against Source Code & Disk Artifacts)
1. **Preserved Authoritative Assets:** `backend/datasets/historical_chhattisgarh.csv` (`120,549` rows, `2016-09-13` to `2026-09-13`, 33 districts), `backend/saved_models_v2/climate_lstm_best.pth`, `backend/datasets/raw/{rainfall/Rainfall_ind2025_rfp25.grd, temperature/temperature_2025.grd}`, and all 13 legacy/compatibility FastAPI endpoints work and return `200 OK`.
2. **Multi-Source Data Integration:** ERA5-Land soil moisture (`era5_land_soil_chhattisgarh.csv`), NASA POWER (`nasa_power_chhattisgarh.csv`), and MODIS MOD13Q1 2025 NDVI (`modis_ndvi_chhattisgarh.csv`, `759` composites across 33 districts, `r = 0.4087` vs `GWETROOT`) exist on disk and are genuine.
3. **33-District Spatial Graph & `STGNNLSTM`:** `backend/data/district_graph.py` (`33` nodes, `132` undirected edges) and `backend/models/st_gnn_lstm.py` (4-head GAT + 2L LSTM + non-crossing quantile heads) exist, train, and save real checkpoints in `backend/saved_models_research/`.
4. **IMD 2025 Validation Discovery:** Independent bilinear validation (`n = 12,045`) verified `temperature_2025.grd` is IMD Daily $T_{\max}$ (`r = 0.9519`, `MAE = 1.154°C`) and `+1d` accumulation alignment (`08:30 IST`) improves rainfall CSI from `0.5399` to `0.5796`.
5. **Frontend Build & Automated Figures:** `frontend` Vite build succeeds (`1.27 s`), 10 figures exist in `research/figures/`, and `backend/tests/test_platform.py` passes (`7/7`).

---

## 2. Unverified Claims, Reproducibility Bugs & Scientific Weaknesses Found

### 2.1 Validation & Calibration Split Reuse (Leakage Risk)
- **Finding:** In `backend/training/chronological_pipeline.py` and `backend/evaluation/run_experiments.py`, the `val` split (`2023-01-01` to `2024-06-23`, `540` days) was used **simultaneously** for early stopping / model selection **and** for fitting Conformalized Quantile Regression (`cqr_offsets.npy`).
- **Correction Required:** Separate into **four** chronologically disjoint splits with $\ge 7$-day embargo gaps: `Train` (`2016-09-13`–`2022-06-30`), `Validation` (tuning/early stopping only: `2022-07-08`–`2023-06-30`), `Calibration` (CQR only: `2023-07-08`–`2024-06-30`), and `Test` (`2024-07-08`–`2026-09-13`).

### 2.2 Misleading `100% PASS` QC Report & Stale Provenance Fields
- **Finding:** `backend/datasets/qc_report.json` reports `"flag_distribution": {"PASS": 120549}` even though `missing_counts_before_qc` records `uv_index_max: 120549` (100% missing) and `modis_ndvi: 120549` (100% missing in that run). Furthermore, `qc_report.json["sources"]` still listed `"satellite_ndvi": "Not fetched"` and `"nwp_archive": "Unavailable"` because it was not regenerated after MODIS and NWP caches were populated.
- **Correction Required:** Explicitly separate `required_cols` vs `optional_cols` in `quality_control.py`, distinguish `PASS_CORE_WITH_OPTIONAL_MISSING` / column-level completeness, drop/audit `uv_index_max` transparently, and regenerate `qc_report.json` with current MODIS & NWP provenance.

### 2.3 Unfair Open-Meteo NWP Comparison Protocol
- **Finding:** `backend/data/open_meteo_nwp.py` queried `previous-runs-api.open-meteo.com/v1/forecast` with `daily=temperature_2m_max,...` without `previous_day1` / `previous_day3` hourly archive parameters. In Open-Meteo's Previous Runs API, plain `daily` variables return the **day-0 best-available run**, NOT an actual 24h-ahead forecast issued at `t-1`! Thus `nwp_tmax_mae = 0.889°C` reported in `RESULTS_AND_DISCUSSION.md` was NOT a fair forecast-issuance comparison.
- **Correction Required:** Fetch genuine `hourly=temperature_2m_previous_day1,temperature_2m_previous_day3,precipitation_previous_day1,precipitation_previous_day3` and aggregate to daily 1-day-ahead and 3-day-ahead operational NWP forecasts.

### 2.4 Single-Seed Evaluation & Missing Training Histories
- **Finding:** `master_research_results.json` relied on a single seed (`SEED = 42`), leaving `climate_lstm_chronological` and `gru_baseline` training histories empty (`[]`) when checkpoints were reused, and provided no multi-seed variability / 95% confidence intervals.
- **Correction Required:** Run multi-seed evaluation (`seeds = [42, 101, 202]`), save training histories alongside checkpoints, and report `mean ± std` and 95% CIs. Also explain explicitly why `ST-GNN+LSTM` (`Pinball` median loss + joint quantile/spatial regularization) improves rainfall MAE, soil moisture, spatial transfer, and heat-event F1 while trailing `GRU`/`ClimateLSTM` slightly on aggregate $T_{\max}$ MAE.

### 2.5 EnKF Baseline & Causality Verification
- **Finding:** Experiment 4 compared EnKF only against unassimilated background, without comparing against a **simple bias-correction / rolling-nudging baseline**, and without reporting statistical uncertainty across days/districts.
- **Correction Required:** Add a causal `RollingBiasCorrection` baseline (exponentially weighted prior error correction using only $y_{\le t}$) and verify statistical significance / CIs of EnKF error reductions.

### 2.6 Extreme Events & Calibration Under Extremes
- **Finding:** Experiment 5 evaluated a combined `Heat_Excess_Event` (which included non-summer anomalies $\ge 3.5^\circ\text{C}$), conflating generic heat excess with **official IMD heatwave criteria** ($T_{\max} \ge 40^\circ\text{C}$ plains / $\ge 30^\circ\text{C}$ hills with $\Delta T_{\max} \ge 4.5^\circ\text{C}$, or $T_{\max} \ge 45^\circ\text{C}$). CQR coverage (`81.49%`) lacked seasonal, district-level, and **extreme-weather subset** validation.
- **Correction Required:** Evaluate official IMD heatwave detection separately from generic heat-excess events with full confusion matrices, POD, FAR, CSI, and district-wise breakdowns; report CQR PICP/MPIW by horizon, season, district, and extreme-heat/heavy-rain regimes.

### 2.7 Outdated Frontend Static Constants & Remaining Legacy Text
- **Finding:** `frontend/src/data/chhattisgarhGrid.js` still retains legacy static `MODEL_METRICS_STATIC` (`0.001911`, `0.001907`) and `TRAINING_HISTORY_DATA` arrays (`sequenceCount: 36874`), and `IMPLEMENTATION_REPORT.md` / `RESULTS_AND_DISCUSSION.md` cited single-seed and unfair day-0 NWP numbers.
- **Correction Required:** Clean up legacy constants in `chhattisgarhGrid.js` (or clearly deprecate/replace with `120549` archive metadata) and refresh all reports after Phase 2 fixes.
