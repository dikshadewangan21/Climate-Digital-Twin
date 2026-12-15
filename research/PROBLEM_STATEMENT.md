# Problem Statement (Phase 2 Multi-Sector Scope)

Chhattisgarh spans three distinct agro-climatic zones—the **Northern Hills** (Surguja, Jashpur, Balrampur, Korea), the **Central Mahanadi Plains** (Raipur, Durg, Bilaspur, Janjgir-Champa, Dhamtari, Raigarh), and the **Bastar Plateau** (Bastar, Bijapur, Dantewada, Sukma)—supporting **3.7–3.8 million hectares of predominantly Kharif paddy cultivation** alongside India's densest concentration of pit-head coal mines, supercritical thermal power plants, and integrated steel complexes.

Current regional climate platforms suffer from six coupled research gaps:

1. **Spatial Independence Assumption in Weather Models:** Point-wise models ignore synoptic heat advection, monsoon trough movement, and cross-district moisture gradients across neighboring nodes.
2. **Validation–Calibration Data Reuse & Unfair NWP Comparisons:** Reusing early-stopping validation sets for conformal quantile calibration or comparing ML forecasts against day-0 reanalysis-matched NWP feeds obscures true uncertainty and lead-time skill.
3. **Open-Loop State Drift Without Assimilation Benchmarks:** Real-time forecast loops rarely assimilate incoming observations causally or benchmark sequential EnKF updates against simpler bias-correction baselines.
4. **Siloed Climate Risk Assessment Ignoring Industrial Exposure:** Standard meteorological advisories overlook the climate vulnerability of wet-cooled thermal plants, open-cast coal mines, and steel corridors (Korba, Bhilai/Durg, Raigarh, Raipur) exposed to intensifying $T_{\max} \ge 40^\circ\text{C}$ heatwaves and monsoon cloudbursts.
5. **Crop-Calendar Blind Agricultural Indices:** Season-averaged drought metrics fail to differentiate water-establishment sensitivity during nursery/transplanting (Jun–Jul) from extreme heat spikelet sterility during paddy flowering (Oct–Nov).
6. **Disconnected Industrial–Agricultural Water Competition:** Irrigation commands and heavy industry co-depend on the **Mahanadi (Hasdeo, Sheonath, Upper Mahanadi)** river systems (`1.13 BCM` documented industrial allocation vs. `>1.7 M ha` irrigation command), yet multi-sector compound risk and joint adaptation pathways remain unquantified in existing regional digital twins.
