# Agricultural Climate Stress in Chhattisgarh (`N2`)

## 1. Kharif Paddy Focus & Phenological Crop Calendar
Paddy (rice) covers roughly **3.7–3.8 million hectares** across Chhattisgarh, concentrated predominantly in the Kharif monsoon season across the Central Plains, Northern Hills, and Bastar Plateau. Season-averaged drought indices mask intra-seasonal vulnerabilities because water and thermal sensitivity shift sharply across phenology. We formulate a transparent **Crop-Stage-Aware Agricultural Climate Stress Index** across all 33 districts parameterized over five Kharif stages plus off-season baseline:

| Stage Key | Phenological Stage | Calendar Window | Critical Heat Threshold | Stage Weights ($w_{\text{rain}}, w_{\text{soil}}, w_{\text{heat}}, w_{\text{veg}}$) |
| :--- | :--- | :--- | :---: | :---: |
| `nursery_transplanting` | Nursery & Transplanting | Jun 15 – Jul 31 | $38.0^\circ\text{C}$ | `0.40, 0.35, 0.15, 0.10` |
| `vegetative` | Vegetative & Tillering | Aug 01 – Sep 15 | $36.0^\circ\text{C}$ | `0.25, 0.30, 0.15, 0.30` |
| `reproductive` | Reproductive (Panicle Initiation) | Sep 16 – Oct 10 | $35.0^\circ\text{C}$ | `0.25, 0.35, 0.20, 0.20` |
| `flowering` | Flowering & Anthesis | Oct 11 – Nov 05 | $35.0^\circ\text{C}$ | `0.15, 0.30, 0.35, 0.20` |
| `grain_filling` | Grain Filling & Maturity | Nov 06 – Dec 15 | $35.0^\circ\text{C}$ | `0.10, 0.35, 0.25, 0.30` |

Daily stage stress $S_{\text{stage},t} \in [0, 100]$ combines standardized 30-day rainfall deficit ($\text{SPI}_{30}$), ERA5-Land `0–28 cm` blended soil-moisture anomaly ($z_{SM}$), critical stage temperature exceedance + weekly $T_{\max}$ anomaly, and MODIS/satellite vegetation condition ($z_{\text{veg}}$).

## 2. Official Reference Benchmarks & Incomplete DES APY Disclosure
- **Integrated Official Reference Benchmarks:** Published state Kharif area (`~3.7–3.8 M ha`) and published reference metrics for `Mahasamund` (`2.70 L ha`), `Raigarh` (`2.05 L ha`), `Dhamtari` (`1.90 L ha`, `1,769 kg/ha`), `Durg` (`1.80 L ha`), `Janjgir-Champa` (`2.45 L ha`, `1,815 kg/ha`), and `Raipur` (post-bifurcation estimate note; undivided historical `>5.0 L ha`).
- **Transparent Incomplete-Data State:** Uniform post-2022 bifurcation 33-district annual Area–Production–Yield (APY) series from `data.desagri.gov.in` require portal form queries (`status: "incomplete_desagri_portal_required"`). Consistent with scientific integrity requirements, **zero synthetic yield values were created and `yield_forecasting_enabled = False`**.

## 3. Measured 33-District Kharif Stage Stress & MODIS MOD13Q1 2025 Summary (`nexus_exp2_agricultural_stress.csv`)
Evaluation over `2024-07-08` to `2026-09-13` demonstrates that aggregating across the full Kharif window yields comparatively mild seasonal averages (`7.44` to `19.52`) under healthy 2024–2025 monsoon totals, **while stage decomposition isolates acute early-season nursery/transplanting bottlenecks (`15.41–24.61`) and 90th-percentile Kharif stress tails (`up to 47.65`)**:

| Top Vulnerable Districts (2024–2026) | Kharif Mean Index | Kharif P90 Stress | Ag-Drought Freq | Nursery (Jun–Jul) | Reproductive (Sep–Oct) | Flowering (Oct–Nov) | MODIS 2025 Mean NDVI | MODIS 2025 VCI (%) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Sukma** | 19.52 | 45.58 | 0.1353 | **24.61** | 17.94 | 15.70 | 0.4689 | 53.5% |
| **Bijapur** | 17.32 | **47.65** | 0.1078 | 24.11 | 19.74 | 13.45 | 0.5813 | 58.8% |
| **Dantewada** | 16.13 | 40.89 | 0.0990 | 16.33 | **20.64** | 16.18 | 0.4995 | 60.7% |
| **Kondagaon** | 16.10 | 40.76 | 0.0877 | 23.68 | 14.21 | 14.32 | 0.3957 | 46.9% |
| **Narayanpur** | 15.82 | 38.48 | 0.0852 | 21.55 | 18.78 | 13.42 | 0.2991 | 46.0% |
| **Bastar** | 15.19 | 40.47 | 0.0915 | 18.94 | 16.32 | 15.67 | 0.5652 | 67.5% |
| **Gariaband** | 12.55 | 32.04 | 0.0576 | 21.67 | 10.54 | 10.22 | 0.3316 | 61.2% |
| **Dhamtari** | 11.79 | 27.11 | 0.0388 | 20.53 | 8.43 | 8.83 | 0.3323 | 54.3% |
