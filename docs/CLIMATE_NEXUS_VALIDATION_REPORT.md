# Climate Nexus Validation & Provenance Report

**Date:** 2026-12-18  
**Modules Validated:** `backend/nexus/{industrial_vulnerability, agricultural_stress, water_stress_nexus, compound_nexus_risk, adaptation_simulator}.py`  
**Results Source:** `research/results/nexus_experiments_results.json` & `test_phase4_3d_reliability.py`

---

## 1. Provenance & Observed vs Model-Derived Classification

| Nexus Module | Verified Real Evidence Used | Model-Derived / Estimated Component | Intentionally Not Fabricated (Unavailable) |
|---|---|---|---|
| **A. Industrial Vulnerability** | 16 public registry facilities (`CEA/NTPC/CSPGCL/SAIL/SECL/MoEFCC EC`), coordinates, installed capacities, Copernicus DEM GLO-90 `elevation_m`, 2016–2026 climate hazard frequencies | IPCC H-E-S-AC vulnerability score (`mean 61.62`, `max 64.82` in Raigarh corridor; Durg `64.29`, Korba mean `61.21` across 8 sites) | Live plant water withdrawal telemetry, cooling-tower blowdown, generator derating, downtime |
| **B. Agricultural Paddy Stress** | 759 NASA MODIS MOD13Q1 2025 16-day NDVI composites (23 seasonal steps), Kharif paddy 5-stage phenology calendar, 2017–2025 district climate trends, 6 published DES crop benchmarks | Stage-weighted Kharif Stress Index (`Nursery & Transplanting` peaks at `18.70` vs `6.33` grain-filling; `r = 0.2936` vs MODIS VCI) | Uniform 33-district post-2022 DES APY annual yield series (`yield_forecasting_enabled = False`) |
| **C. Shared Water Nexus** | CGWRD 5 Basins (`Mahanadi 56.15%`, `Godavari 28.64%`, `Ganga 13.62%`), CWC Reservoir live storage benchmarks (`4.125 BCM`), CGWB **March 2024** assessment (`47.32%` stage of extraction) | 6 counterfactual demand/monsoon stress regimes (`26.0` normal -> `39.13` combined pressure -> `29.19` efficiency) | Live 2026 CGWB piezometer levels or daily CWC dam outflow feeds (honestly tagged `PERIODIC DATA`) |
| **D. Compound Nexus Risk** | Empirical heat-drought tail dependence (`mean LM = 2.153x`, `max LM = 2.406x` in Raipur), historical joint hazard frequencies | Probabilistic Noisy-OR coupling index (`Korba 56.74`, `Durg 51.57`, `Bilaspur 51.14`, `Raipur 48.73`, `Janjgir-Champa 48.03`) | Heavy rain flags (`>=64.5 mm/day`) are pluvial exposure only, not calibrated riverine flood routing |
| **E. Adaptation Simulator** | Baseline 2026-09-13 archive + counterfactual equations with `±15%` structural sensitivity envelope | `S2` unmitigated severe stress (`45.19` state / `75.52` corridor) vs `S5` joint SRI/AWD (`25%`) + ZLD (`30%`) (`40.33` / `70.48`, `-4.24` reduction) | Counterfactual projections explicitly labeled `SIMULATED` — never claimed as empirical measurements |

---

## 2. Sector Ablation Evidence (`nexus_experiments_results.json`)

- **Climate Hazard Only:** `15.66` state mean / `14.75` corridor mean
- **Climate + Agriculture Only:** `6.71` state / `5.25` corridor
- **Climate + Shared Water Only:** `14.77` state / `16.38` corridor
- **Full Multi-Sector Noisy-OR Nexus:** **`26.73` state / `50.15` priority corridor** (`+35.4` pt separation isolating dual industrial-agricultural hotspots such as Korba, Durg, Bilaspur, Raipur, and Janjgir-Champa).
