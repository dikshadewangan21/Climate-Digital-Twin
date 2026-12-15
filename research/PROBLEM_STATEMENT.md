# Problem Statement

Chhattisgarh spans three distinct agro-climatic and physiographic zones—the **Northern Hills** (Surguja, Jashpur, Balrampur, Korea), the **Central Mahanadi Plains** (Raipur, Durg, Bilaspur, Janjgir-Champa), and the **Bastar Plateau** (Bastar, Bijapur, Dantewada, Sukma)—where paddy-dominated rainfed agriculture and rural populations face intensifying pre-monsoon heatwaves, monsoon breaks, and compound heat-drought stress.

Despite advances in numerical weather prediction (NWP) and deep learning, current regional decision-support platforms suffer from five critical scientific gaps:

1. **Spatial Independence Assumption:** Treating each district independently ignores synoptic advection, monsoon trough propagation, and orographic gradients across adjacent districts, degrading performance particularly under sparse or held-out monitoring conditions.
2. **Deterministic Point Forecasts Without Calibrated Uncertainty:** Single-value predictions conceal forecast error growth from 1-day to 7-day lead times and fail to quantify extreme-threshold exceedance probabilities (e.g., $P(T_{\max} \ge 40^\circ\text{C})$).
3. **Open-Loop Forecasting Without State Assimilation:** Static ML models do not sequentially correct their internal state using incoming live meteorological observations, allowing prior drift to propagate into subsequent forecasts.
4. **Disconnected Data Modalities & Unverified Evaluation:** Reanalysis, soil moisture, satellite vegetation/wetness indices, and IMD station-gridded reference data are rarely harmonized with explicit accumulation-period alignment, quality flags, and leakage-free chronological splits.
5. **Opaque Black-Box Advisories:** Decision makers lack transparent attribution explaining *why* a district faces elevated temperature, rainfall deficit, or compound heat-drought risk.
