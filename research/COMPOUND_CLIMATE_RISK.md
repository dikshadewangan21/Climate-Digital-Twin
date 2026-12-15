# Compound Multi-Sector Climate Risk Assessment (`N4`)

## 1. Beyond Arbitrary Percentage Addition
Naive multi-hazard scores sum unrelated indicators linearly, hiding conditional tail dependence where heat extremes co-occur with rainfall/soil deficits (**Zscheischler et al., 2018**, DOI `10.1038/s41558-018-0156-3`). Across 10 years (`2016–2026`, `120,549` daily district records), we first measure empirical joint heat–drought exceedance probability and **Tail Dependence Likelihood Multiplier**:

$$\text{LM}_i = \frac{P(H_i \cap D_i)}{P(H_i) \cdot P(D_i)}$$

where $H_i$ marks heat-excess / $\Delta T_{\max} \ge 2.5^\circ\text{C}$ and $D_i$ marks $\text{SPI}_{30} \le -0.8$ or $z_{\text{SM}} \le -0.8$. Rather than adding sector scores linearly, coupled agricultural, industrial, and shared water risks combine through a bounded **probabilistic Noisy-OR** formulation (`backend/nexus/compound_nexus_risk.py`).

## 2. Hydrological Pluvial Scope Guardrail
Meteorological heavy-rainfall exposure (`P(Rain >= 64.5 mm/day)`) is evaluated separately from reanalysis/satellite daily accumulations (`0.27%–0.96%` historical frequency) and **is NOT claimed as a hydrodynamic river-routing flood forecast**.

## 3. Measured Tail Dependence & Top Multi-Sector Hotspots (`nexus_exp4_compound_risk.csv`)
Across all 33 districts, observed joint heat–drought co-occurrence averages **`LM = 2.153x`** independent probability (peaking at **`LM = 2.406x`** in Raipur and `2.381x` in Janjgir-Champa), confirming strong physical land–atmosphere coupling.

| District | Basin | $P(\text{Heat}\cap\text{Dry})$ | Tail Mult. ($\text{LM}$) | Ind. Vuln | Ag. Stress | Combined Water Stress | Nexus Index | Risk Tier |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **Korba** | Mahanadi | 7.86% | 2.204× | 61.21 | 9.27 | **68.83** | **56.74** | Severe Multi-Sector Hotspot |
| **Durg** | Mahanadi | 6.98% | 2.273× | **64.29** | 8.77 | 40.93 | **51.57** | High Nexus Risk |
| **Bilaspur** | Mahanadi | 7.77% | 2.356× | 61.75 | 7.44 | 46.75 | **51.14** | High Nexus Risk |
| **Raipur** | Mahanadi | 7.12% | **2.406×** | 58.65 | 9.67 | 37.46 | **48.73** | High Nexus Risk |
| **Janjgir-Champa** | Mahanadi | **8.24%** | 2.381× | 59.59 | 7.65 | 39.79 | **48.03** | High Nexus Risk |
| **Sakti** | Mahanadi | 7.47% | 2.177× | 62.02 | 8.60 | 39.39 | **48.00** | High Nexus Risk |
| **Raigarh** | Mahanadi | 7.09% | 2.084× | 63.30 | 9.59 | 44.55 | **46.82** | High Nexus Risk |
| **Sukma** *(non-ind.)* | Godavari | 5.42% | 2.127× | — | **19.52** | 34.36 | 27.32 | Lower Exposure |

## 4. Sector Ablation Experiment (`nexus_exp4_sector_ablation.csv`)
| Configuration | 33-District Mean Score | Industrial Corridors Mean | Architectural Diagnostic |
| :--- | :---: | :---: | :--- |
| 1. Climate Hazard Only Baseline | 15.66 | 14.75 | Fails to distinguish Korba/Durg/Raigarh corridors from agrarian districts. |
| 2. Climate + Agriculture Only | 6.71 | 5.25 | Captures Kharif paddy vulnerability in Bastar/Sukma only. |
| 3. Climate + Shared Water Nexus Only | 14.77 | 16.38 | Detects basin pressure but misses thermal cooling vulnerability. |
| **4. Full Multi-Sector Noisy-OR Nexus** | **26.73** | **50.15** | Clearly separates dual industry–water–heat hotspots (`46.8–56.7`) from non-industrial districts (`<=27.3`). |
