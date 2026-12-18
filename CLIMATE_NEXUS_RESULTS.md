# ClimateTwin AI — Climate–Industry–Agriculture–Water Nexus Results

All results below summarize verified outputs recorded in [`research/results/nexus_experiments_results.json`](research/results/nexus_experiments_results.json) alongside Modules 3–5 interactive APIs. Outcomes represent **exposure-based and scenario-based estimates** derived from validated historical climate records (`2016–2026`), MODIS MOD13Q1 (2025), documented CGWRD basin statistics, and static official industrial inventories—not unverified real-time plant telemetry or crop yields.

---

## 1. Industrial Climate Vulnerability (`Exp N1`, `16` Verified Facilities)
- **Inventory Coverage:** `16` verified facilities across 7 districts (Korba: `8`, Raigarh: `3`, Bilaspur: `1`, Durg: `1`, Janjgir-Champa: `1`, Raipur: `1`, Sakti: `1`), sourced from CEA, Ministry of Coal / IBM, and Ministry of Steel registries.
- **Exposure Summary:** Mean facility Climate Vulnerability Index = **`61.62`**, Maximum = **`64.82`** (Raigarh industrial belt).
  - Priority corridor exposure (`95th percentile Tmax` / mean extreme hot days/yr): **Durg (`41.31°C`, `33.4` hot days/yr, mean vuln `64.29`)**, **Raigarh (`40.81°C`, `22.9` hot days/yr, mean vuln `63.30`)**, **Korba (`40.71°C`, `23.3` hot days/yr, mean vuln `61.21`)**, **Raipur (`40.60°C`, `24.7` hot days/yr, mean vuln `58.65`)**.
- **Provenance Boundary:** No plant-level water withdrawal, MW derating, or production loss is invented where telemetry is unavailable.

---

## 2. Crop-Stage-Aware Paddy Stress (`Exp N2`, 33 Districts)
Differentiating vulnerability weights across the Kharif paddy growth cycle reveals critical risk concentration invisible in uniform seasonal averages:

| Phenological Stage | Calendar Window | State Mean Stress | State Max Stress | Dominant Weight Drivers |
|---|---|---:|---:|---|
| **Nursery & Transplanting** | Jun 15 – Jul 31 | **`18.70`** | **`24.61`** | Rain deficit (`0.40`), Soil moisture (`0.35`) |
| **Vegetative & Tillering** | Aug 01 – Sep 15 | `9.19` | `18.48` | Soil moisture (`0.30`), Vegetation/NDVI (`0.30`) |
| **Reproductive (Panicle Init.)** | Sep 16 – Oct 10 | `8.09` | `20.64` | Soil moisture (`0.35`), Rain deficit (`0.25`) |
| **Flowering & Anthesis** | Oct 11 – Nov 05 | `6.68` | `16.18` | Heat stress (`0.35`), Soil moisture (`0.30`) |
| **Grain Filling & Maturity** | Nov 06 – Dec 15 | `6.33` | `17.28` | Soil moisture (`0.35`), Vegetation (`0.30`) |

- **Peak-Stage Amplification:** State mean Kharif stress is `10.79` (`uniform_stage_mean = 9.80`), while peak stage-sensitive stress reaches **`18.83`** (**`+9.03`** points higher amplification).
- **Independent Satellite Correlation:** Positive empirical alignment observed between modeled Kharif stress and independent MODIS 2025 Vegetation Condition Index (`r = 0.2936`, district-aggregated 16-day MOD13Q1).

---

## 3. Shared Industrial–Agricultural Water Stress (`Exp N3`)
Evaluated across 5 Chhattisgarh drainage basins (`Mahanadi: 22 districts, 56.15% state share, 66.8 BCM avg annual runoff, 50.0 BCM utilizable surface, 1.13 BCM documented industrial allocation`; `Godavari: 6 districts`; `Ganga/Son-Rihand: 5 districts`; plus minor `Brahmani` & `Narmada` boundary shares whose real sub-basin runoff allocations remain undisclosed/`null`):

| Hydrological / Demand Regime | State Mean Stress | Industrial Corridor Stress | Districts High Stress (`>= 60`) |
|---|---:|---:|---:|
| 1. Normal Rainfall Baseline | `26.00` | `29.99` | 0 |
| 2. Reduced Monsoon (`-20%`) | `34.30` | `39.24` | 0 |
| 3. High Agricultural Demand (`+20%`) | `30.79` | `34.68` | 0 |
| 4. High Industrial Demand (`+25%`) | `26.51` | `31.62` | 0 |
| 5. **Combined Industry + Agri Pressure** | **`39.13`** | **`45.39`** | **1** |
| 6. **Improved Water Efficiency** (25% SRI/AWD + 30% ZLD recycling) | **`29.19`** | **`33.53`** | **0** |

---

## 4. Compound Risk & Sector Ablation (`Exp N4`)
- **Top Multi-Sector Risk Hotspots (Noisy-OR Compound Nexus Index + Tail Dependence `LM`):**
  1. **Korba:** `56.74` (`Severe Multi-Sector Hotspot`, `LM = 2.204`)
  2. **Durg:** `51.57` (`High Nexus Risk`, `LM = 2.273`)
  3. **Bilaspur:** `51.14` (`High Nexus Risk`, `LM = 2.356`)
  4. **Raipur:** `48.73` (`High Nexus Risk`, `LM = 2.406`)
  5. **Janjgir-Champa:** `48.03` (`High Nexus Risk`, `LM = 2.381`)
- **Sector Ablation Finding:** Climate hazard alone scores `14.75` in industrial corridors (underestimating co-located water/power stress), whereas full multi-sector Noisy-OR Nexus scoring raises priority corridor compound risk identification to **`50.15`** (vs `26.73` state mean).

---

## 5. Adaptation & Mitigation Scenarios (`Exp N5` & Module 3 Sandbox)
Under severe compound climate shock (`+2.0°C`, `-20%` rainfall, `-15%` soil moisture, `S2_Severe_Compound_No_Adapt`):
- Unmitigated state compound risk reaches **`45.19`** (`75.52` in priority corridors).
- Agricultural irrigation efficiency alone (`+25%`, `S3`) drops state water stress from `35.64` to **`28.64`** and compound risk by `3.63` points (`41.56`).
- Industrial ZLD recycling (`+30%`, `S4`) reduces corridor compound risk from `75.52` to **`72.63`**.
- **Joint Agriculture + Industry Adaptation (`S5`):** Cuts state water stress to **`26.59`** and priority corridor compound risk to **`70.48`** (`-5.04` points corridor risk reduction; labeled strictly as *"Scenario Simulation — Not an Official Forecast"*).
