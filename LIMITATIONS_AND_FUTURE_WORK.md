# ClimateTwin AI — Limitations & Future Work

## 1. Climatological Baseline Scope (Not a 30-Year WMO Normal)
- The historical dataset (`fused_chhattisgarh_research.csv`) spans **10 years (`2016-09-13` to `2026-09-13`, `120,549` rows across 33 districts)**.
- Per WMO standards (requiring 30-year climatological reference periods such as 1991–2020), trend tests (`Mann–Kendall`, `Sen's Slope`), `SPI-30/90`, and ETCCDI extreme indices (`CDD`, `CWD`, `R64.5mm`) computed here represent a **recent-decade reference baseline** and are explicitly disclosed as such across APIs, frontend callouts, and exported research packs.

## 2. Observational & Institutional Telemetry Gaps
1. **Missing `uv_index_max` Column:** `100%` missing (`120,549 / 120,549`) in the fused historical archive; permanently separated as an optional field so model inputs never depend on empty columns.
2. **Reanalysis vs. In-Situ Gauges:** Historical training leverages Open-Meteo ERA5 / NASA POWER gridded reanalysis rather than dense automated rain-gauge station networks. While validated against IMD 2025 gridded observations (`Tmax MAE = 1.154°C`, `r = 0.9519`), convective sub-grid thunderstorms are smoothed.
3. **Industrial CPCB / Telemetry Unavailability:** Continuous Emission Monitoring System (CEMS) stack feeds, actual plant cooling water intake, and plant downtime are not publicly available via open APIs. Module 3 (`Mitigation Sandbox`) relies on transparent empirical scenario formulas clearly marked `"Scenario Simulation — Not an Official Forecast"`.
4. **Basin Hydrological & District Yield Data:** Only the Mahanadi basin (`56.15%` state area) has full official `CGWRD` runoff/allocation figures documented; sub-basin industrial/groundwater extractions in Godavari, Ganga, Brahmani, and Narmada basins remain incomplete (`null`), and sub-district DES crop yields require external state agricultural statistical integration for future yield-loss forecasting.
5. **Soil Moisture Depth & Resolution:** Live soil moisture relies on Open-Meteo NWP `0–1/1–3/3–9 cm` analysis (`~9–25 km`) persisted to SQLite rather than physical in-situ dielectric sensors.

## 3. Modeling & Uncertainty Limitations
1. **Official IMD Heatwave Recall Deficit:** Due to extreme rarity (`163` positive events out of `26,136` district-horizon instances, `0.62%` prevalence) and strict two-day `+4.5°C` departure criteria, point `+1d` F1 for official IMD heatwaves is low (`0.1284` ST-GNN+LSTM; `0.2213` ClimateLSTM), whereas broader heat-excess and compound heat–drought risk F1 reaches `0.6518–0.6748`.
2. **Heavy Rainfall Conformal Under-Coverage:** While aggregate CQR coverage hits `80.84%`, heavy rain events (`>= 15 mm`) exhibit `56.11%` coverage and `>= 64.5 mm` cloudbursts drop to `0.00%` due to extreme convective under-prediction bias (`-84.35 mm`). Probabilistic exceedance thresholds (`>15`, `>35`, `>64.5 mm`) mitigate deterministic blind spots, but extreme tail calibration requires non-additive / quantile-multiplicative or distributional extremes (`EVT / GPD`) in Phase 3.
3. **Real-Time Verification Accumulation:** Although all forecast persistence and verification tables are operational (`144` archived forecast rows), `0` realized production `forecast_verifications` have completed their elapsed target windows (`+1..+7d`) asynchronously until scheduled cycles accumulate post-fix.

## 4. Future Research Priorities
1. **Zero-Inflated & Extreme-Value Rainfall Calibration:** Replace homoscedastic/additive CQR offsets for precipitation with Gamma-Tweedie or Generalized Pareto Distribution (GPD) tail-aware conformal scores.
2. **Live Realized Verification Harvest:** Run the fixed autonomous background scheduler continuously across a full 30-to-90 day operational cycle to publish empirical out-of-sample live verification curves.
3. **Station & Basin API Federation:** Integrate CPCB continuous AQI/SO2/PM2.5 telemetry, CWC live reservoir gauge APIs, and district DES annual Kharif yield tables as authorized machine-readable feeds become open.
