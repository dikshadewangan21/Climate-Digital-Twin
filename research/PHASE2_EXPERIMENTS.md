# Phase 2 Multi-Sector Nexus Experiments Summary (`N1–N5`)

Executed deterministically via `python -m evaluation.run_nexus_experiments`, exporting reproducible CSV/JSON artifacts into `research/results/nexus_exp*.csv` and `nexus_experiments_results.json`.

## Summary of Findings Across All 5 Nexus Experiments

1. **Experiment `N1` — Industrial Climate Vulnerability (`nexus_exp1_industrial_vulnerability.csv`):**
   - Across 16 verified coal, thermal, steel, aluminium, and DRI complexes, vulnerability scores span **`57.50` (`SECL Dipka`) to `64.82` (`NTPC Lara STPP`, Raigarh)** with corridor means peaking in **Durg (`64.29`, $T_{\max}$ P95 `41.31°C`, `33.4` hot days $\ge 40^\circ\text{C}$/yr)** and **Raigarh (`63.30`)**, while **Korba** concentrates the highest facility density (8 complexes, mean `61.21`).
2. **Experiment `N2` — Crop-Stage Paddy Stress (`nexus_exp2_agricultural_stress.csv`):**
   - State-mean Kharif stress (`10.79`) conceals early-season establishment stress in **Nursery & Transplanting (`18.70` state mean, `24.61` in Sukma)**—a **`+9.03`-point peak amplification** over uniform-stage averaging (`9.80`).
   - Verified positive correlation (`r = 0.2936` against 2025 MODIS MOD13Q1 VCI distribution across districts) while strictly preserving `yield_forecasting_enabled = False`.
3. **Experiment `N3` — Shared Water Stress Regimes (`nexus_exp3_water_regimes.csv`, `nexus_exp3_water_stress_districts.csv`):**
   - Combined `-20%` monsoon + `+20%` irrigation + `+25%` industrial demand elevates 33-district stress from `26.00` to `39.13` (`29.99 -> 45.39` in industrial corridors), pushing **Korba (Hasdeo, `7,050 MW`, `185 MTPA`) to `68.83`**. Joint SRI/AWD (`+25%`) + ZLD recycling (`+30%`) returns state stress to `29.19` and drops Korba by **`-18.93` points to `49.90`**.
4. **Experiment `N4` — Compound Probabilistic Risk & Sector Ablation (`nexus_exp4_compound_risk.csv`, `nexus_exp4_sector_ablation.csv`):**
   - Empirical heat–drought co-occurrence averages **`2.153×` (max `2.406×` in Raipur)** above independence.
   - Multi-sector Noisy-OR ablation sharply differentiates dual hotspots (`corridor_mean = 50.15` vs `14.75` for Climate-Hazard-Only), identifying **Korba (`56.74`), Durg (`51.57`), Bilaspur (`51.14`), Raipur (`48.73`), Janjgir-Champa (`48.03`), Sakti (`48.00`), and Raigarh (`46.82`)** as top integrated priorities.
5. **Experiment `N5` — Adaptation Counterfactuals (`nexus_exp5_adaptation_scenarios.csv`):**
   - Joint adaptation (`S5`) lowers severe-shock statewide water stress by `-9.05` pts (`35.64 -> 26.59`) and reduces priority-corridor compound risk from **`75.52` to `70.48`**.
