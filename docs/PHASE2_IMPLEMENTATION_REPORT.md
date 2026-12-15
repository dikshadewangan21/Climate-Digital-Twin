# ClimateTwin AI — Phase 2 Implementation & Verification Report

**Branch:** `research-upgrade`  
**Date:** 2026-12-16  
**Final Verification:** `10/10` `pytest` passed (`test_platform.py`, `97.15s`), `oxlint` `0 errors`, `vite build` succeeded (`1.34s`), `14/14` research figures generated (`300 DPI`).

---

## 1. Existing Implementation Verified
Before adding Phase 2 modules, every claim in Phase 1 documentation was audited against code and artifacts (`docs/PHASE2_VERIFICATION_REPORT.md`):
- Preserved authoritative `backend/datasets/historical_chhattisgarh.csv` (`120,549` rows, `2016-09-13` to `2026-09-13`, `33` districts), legacy `saved_models_v2/climate_lstm_best.pth`, IMD 2025 `.grd` binaries, and all legacy FastAPI routes (`/predict`, `/predict/7days`, `/api/districts`, `/api/forecast`).
- Confirmed genuine MODIS MOD13Q1 2025 composites (`backend/datasets/modis_ndvi_chhattisgarh.csv`, `759` rows across `33` districts, `r = 0.4087` vs NASA POWER `GWETROOT`), `STGNNLSTM` spatial graph (`33` nodes, `132` undirected edges), and IMD 2025 `08:30 IST` `+1d` rainfall alignment (`CSI 0.5399 -> 0.5796`).

---

## 2. Scientific Validation Weaknesses Corrected
1. **Four-Way Purged Chronological Split (`chronological_pipeline.py` & `run_experiments.py`):** Replaced single `Val/Calib` reuse with four strictly disjoint splits separated by $\ge 8$-day input+target horizon embargoes: `Train` (`<=2022-06-30`, `2,104` origin days), `Validation` (`2022-07-08..2023-06-30`, early stopping only), `Calibration` (`2023-07-08..2024-06-30`, `11,649` samples reserved strictly for CQR), and locked `Test` (`2024-07-08..2026-09-13`, `792` origins).
2. **Honest Missingness QC (`quality_control.py`, `qc_report.json`):** Separated required core columns from optional metadata (`uv_index_max: 100.0%` missing, `modis_ndvi: 90.34%` absent outside 2025), updating `qc_flag` to `PASS_CORE_ONLY` (`120,549` rows) and refreshing `sources` metadata.
3. **Fair Operational NWP Comparison (`open_meteo_nwp.py`):** Replaced day-0 archive daily fetches with `hourly=temperature_2m_previous_day1,temperature_2m_previous_day3,precipitation_previous_day1,precipitation_previous_day3` aggregated daily (`open_meteo_nwp_2025_fair.csv`) for apples-to-apples 24h and 72h forecast comparisons (`n=12,045`).
4. **Multi-Seed Variance & Training Histories (`run_experiments.py`):** Executed `RandomForest`, `XGBoost`, `ClimateLSTM`, `GRU`, and `ST-GNN+LSTM` across 3 seeds (`[42, 101, 202]`), exporting `exp1_multiseed_runs.csv` and `exp1_multiseed_summary.csv` with `mean ± SD` and `95% CI` plus complete PyTorch loss histories.
5. **Seasonal & Extreme-Regime Uncertainty (`conformal.py`):** Added per-season (`DJF_Winter`, `MAM_Summer`, `JJAS_Monsoon`, `ON_PostMonsoon`), per-district, and extreme-regime (`extreme_heat_tmax >= 38.4°C`, `heavy_rain >= 15.0 mm/day`) coverage diagnostics.
6. **Causal EnKF vs. Rolling Bias Correction (`run_experiments.py`):** Added a causal 14-day EMA bias-correction baseline and paired 95% CIs on daily Tmax MAE improvements across 1, 3, 5, and 7-day leads.
7. **Official IMD Heatwave Separation (`run_experiments.py`):** Evaluated `Official_IMD_Heatwave` separately from `Heat_Excess_Event`, plus `Agricultural_Drought` and `Compound_Heat_Drought`, with district-level confusion breakdowns (`exp5_extreme_events_districts.csv`).
8. **Legacy Cleanup (`chhattisgarhGrid.js`, `README.md`, docs):** Removed unused static legacy metrics arrays in `frontend/src/data/chhattisgarhGrid.js`, updated `ResearchAnalyticsPage.jsx` for `lead_1d/lead_3d` fair NWP display, and synchronized public docs with actual 2016–2026 dataset coverage.

---

## 3. New Phase 2 Modules Built (`Chhattisgarh Climate–Industry–Agriculture Nexus`)
- `backend/nexus/industrial_vulnerability.py` + `_shared_risk_cache.py`: 16 verified industrial facilities across Korba, Bhilai/Durg, Raigarh, Raipur, Bilaspur, Janjgir-Champa, and Sakti evaluated via IPCC H-E-S-AC decomposition.
- `backend/nexus/agricultural_stress.py`: 33-district Kharif paddy phenology stress model across 5 crop calendar stages + MODIS MOD13Q1 2025 VCI/NDVI + documented incomplete-data registry (`yield_forecasting_enabled = False`).
- `backend/nexus/water_stress_nexus.py`: Maps 33 districts onto CGWRD's 5 river basins, CWC reservoir FRL live storage benchmarks (`Hasdeo Bango`, `Gangrel`, `Tandula`), and CGWB March 2024 groundwater resources across 6 hydro-climatic/demand regimes.
- `backend/nexus/compound_nexus_risk.py`: Empirical joint heat–drought tail dependence (`LM`) + probabilistic Noisy-OR multi-sector hotspot scoring.
- `backend/nexus/adaptation_simulator.py`: Interactive counterfactual sensitivity simulator testing irrigation efficiency (SRI/AWD) and industrial closed-loop ZLD recycling.
- `backend/api/nexus.py` & `frontend/src/pages/NexusPage.jsx`: Exposes `/api/nexus/{overview,industrial,agricultural,water-stress,compound-risk,adaptation/simulate,experiments}` and renders the 5-tab interactive **Industry–Agri Nexus** dashboard (including interactive Leaflet facility map, Recharts regime curves, and live policy sliders).

---

## 4. Actual Data Sources & Remaining Data Gaps
- **Climate & Reanalysis:** Open-Meteo ERA5 (`historical_chhattisgarh.csv`), ERA5-Land soil moisture (`0–28 cm`), NASA POWER v2 (`GWETTOP`, `GWETROOT`), MODIS MOD13Q1 v061 (`2025`), IMD `2025` `.grd` (`0.25°` rain / `1.0°` Tmax), and Open-Meteo Previous-Runs NWP (`previous_day1/previous_day3`).
- **Sectoral Provenance:** MoEFCC EC, CEA, Ministry of Coal (SECL), NTPC, SAIL, CSIDC, GEM, CGWRD (`135,097.55 sq km` across 5 basins; `1.13 BCM` Mahanadi industrial allocation), CWC reservoirs (`4.125 BCM` combined), and CGWB March 2024 (`14.18 BCM` recharge, `47.32%` stage of extraction).
- **Documented Missing Data & Limitations:**
  - Plant-level metered water consumption, turbine derating, and downtime logs are unavailable in public feeds (never fabricated).
  - Post-2022 bifurcated 33-district annual DES APY paddy yield tables require interactive portal retrieval (`data.desagri.gov.in`), so crop-yield forecasting remains disabled.
  - Heavy precipitation triggers (`>=64.5 mm/day`) remain pluvial exposure flags rather than hydrodynamic riverine flood models.

---

## 5. Summary of Verified Experimental Results
- **Forecasting (3-Seed Mean, Test `2024-07-08..2026-09-13`):** `ST-GNN+LSTM` achieves lowest multi-seed $T_{\max}$ RMSE (**`2.0160°C`** vs `2.0172°C` LSTM/GRU and `2.0353°C` XGBoost), highest $T_{\max}$ persistence skill (`0.3201`), lowest bias (`+0.0777°C`), `3.9775 mm` rain MAE, and `-12.59%` to `-17.95%` $T_{\max}$ MAE gain over graph-free `LSTM` on 6 masked out-of-sample stations.
- **Fair 2025 NWP ($n=12,045$):** `ST-GNN+LSTM` & `ClimateLSTM` beat operational Open-Meteo NWP on both 1d (`3.273–3.319` vs `3.561 mm`) and 3d (`3.633–3.667` vs `4.103 mm`) rainfall MAE, while `NWP prev3d` leads 72h $T_{\max}$ (`1.289°C` vs `1.613°C`).
- **Disjoint CQR Uncertainty:** `80.84%` overall P10–P90 test coverage (`CRPS = 1.4156`); drops to `73.38%` during extreme heat (`>=38.4°C`) and `56.11%` during heavy rain (`>=15 mm`).
- **Causal EnKF:** Cuts 1d $T_{\max}$ MAE from `1.3907°C` to **`1.1728°C` (`-15.67% ± 0.0269°C`)**, beating causal 14-day EMA bias correction (`1.3485°C`) across all horizons (`1d–7d`, $p < 0.05$).
- **Nexus `N1–N5`:** Industrial vulnerability scores span `57.50–64.82`; paddy nursery/transplanting stage peak averages `18.70` (`+9.03` pts over uniform weighting); Korba shared water stress reaches `68.83` under Combined Pressure (`49.90` with efficiency); empirical heat–drought tail dependence averages `2.153x`; multi-sector hotspots cluster in Korba (`56.74`), Durg (`51.57`), Bilaspur (`51.14`), Raipur (`48.73`), Janjgir-Champa (`48.03`), Sakti (`48.00`), and Raigarh (`46.82`).

---

## 6. Tests Executed & Status
| Verification Suite | Scope | Status |
| :--- | :--- | :---: |
| `C:\Python314\python.exe -m pytest -v tests/test_platform.py` | 10 unit + integration + FastAPI tests (graph, QC `PASS_CORE_ONLY`, 4-way purged splits, ST-GNN+LSTM, CQR, EnKF, extremes, all legacy + research + `/api/nexus/*` routes) | **10 / 10 PASSED** (`97.15s`) |
| `npm run lint` (`frontend/`) | `oxlint` static analysis across 40 files | **0 Errors** (`116` pre-existing warnings) |
| `npm run build` (`frontend/`) | Vite 8 production bundle | **PASSED** (`1.34s`) |
| `C:\Python314\python.exe -m evaluation.generate_figures` | Phase 1 + Phase 2 Nexus figures | **14 / 14 PNGs Generated** |

---

## 7. Remaining Work for Publication Readiness
1. Retrieve full post-2022 33-district DES APY annual paddy yield tables (`data.desagri.gov.in`) to enable supervised empirical crop-yield validation against Kharif stress trajectories.
2. Replace symmetric additive CQR intervals on precipitation with asymmetric / two-part hurdle conformal calibration to lift heavy-rain (`>=15 mm`) coverage from `56.11%` toward `80%`.
3. Acquire facility-level metered water consumption & generation derating disclosures (e.g., statutory CPCB / CEA plant telemetry) for empirical outage backtesting.
