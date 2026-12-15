# Industrial–Agricultural Shared Water-Resource Nexus (`N3`)

## 1. Hydrological & Official Basin Provenance
Chhattisgarh's industrial thermal–steel–coal corridors coexist directly inside irrigated canal commands across **five CGWRD river basins** (`135,097.55 sq km`):
- **Mahanadi Basin (`56.15%`, `75,858.45 sq km`, 22 districts):** Average runoff `66.80 BCM`, utilizable surface water `50.00 BCM`, and **`1.13 BCM` documented large-industry surface allocation** alongside `>1.7 M ha` targeted irrigation command (source: CGWRD / Mahanadi Basin Compendium).
- **Godavari (`28.64%`, `38,694.02 sq km`, 6 districts)**, **Ganga/Son–Rihand (`13.62%`, `18,406.65 sq km`, 5 districts)**, **Brahmani (`1.03%`)**, and **Narmada (`0.55%`)**.

Three major **CWC-monitored FRL live reservoirs** buffer dual-sector allocations (`4.125 BCM` combined FRL live storage):
1. **Minimata (Hasdeo Bango):** `3.046 BCM` live / `3.42 BCM` gross (Korba, Janjgir-Champa, Sakti, Bilaspur Right Bank Canal + `7,050 MW` thermal plants).
2. **Ravishankar Sagar (Gangrel):** `0.767 BCM` live (Mahanadi Main Canal + Raipur/Durg feeder).
3. **Tandula:** `0.312 BCM` live (Balod/Durg irrigation + SAIL Bhilai Steel Plant feeder).

Statewide groundwater health from **CGWB (March 2024)**: `14.18 BCM` annual recharge, `12.92 BCM` extractable, `6.12 BCM` total extraction (**`47.32%` stage of extraction**; `120 Safe`, `21 Semi-Critical`, `5 Critical`, `0 Over-Exploited` across 146 blocks).

## 2. Verified Allocation vs. Modeled Pressure Proxy Distinction
Official CGWRD basin areas, CWC reservoir storages, CGWB 2024 groundwater extraction rates, and verified MW/MTPA capacity footprints are strictly factual inputs. By contrast, district Demand-to-Supply ($D/S$) stress scores (`0–100`) across regimes represent **normalized sectoral pressure proxies** calibrated to regional rainfall/soil-water availability and installed industrial/agricultural load weights—not statutory metered canal-gate rosters.

## 3. Measured 6-Regime Water Stress Results (`nexus_exp3_water_regimes.csv`)
| Hydro-Climatic & Sectoral Regime | 33-District Mean Stress | Industrial Corridors Mean Stress | Districts $\ge 60$ Score |
| :--- | :---: | :---: | :---: |
| **1. Normal Rainfall Baseline** | 26.00 | 29.99 | 0 |
| **2. Reduced Monsoon Rainfall (`-20%`)** | 34.30 | 39.24 | 0 |
| **3. High Agricultural Demand (`+20%`)** | 30.79 | 34.68 | 0 |
| **4. High Industrial Demand (`+25%`)** | 26.51 | 31.62 | 0 |
| **5. Combined Industry–Agriculture Pressure** | **39.13** | **45.39** | **1 (Korba: 68.83)** |
| **6. Improved Water Efficiency (Under Combined Stress)** | **29.19** (`-9.94`) | **33.53** (`-11.86`) | **0 (Korba: 49.90)** |

## 4. Key Dual-Sector Hotspots (`nexus_exp3_water_stress_districts.csv`)
- **Korba (`Hasdeo`, `7,050 MW`, `185 MTPA`):** Rises from `44.97` (normal) to **`68.83`** under Combined Pressure, dropping **`-18.93` pts to `49.90`** under joint SRI/AWD + ZLD efficiency.
- **Bilaspur (`2,980 MW`, Hasdeo RBC):** `30.85 -> 46.75 -> 34.48` (`-12.27` mitigation).
- **Raigarh (`Mand–Kelo`, `1,940 MW`, `35.4 MTPA`):** `29.44 -> 44.55 -> 32.92` (`-11.63` mitigation).
- **Sakti (`1,200 MW`), Durg (`574 MW CPP`, `7.0 MTPA`), Janjgir-Champa (`1,000 MW`):** Experience elevated combined Mahanadi/Hasdeo pressure (`39.39–40.93`) compared to non-industrial plateau basins (`29.28–34.36`).
