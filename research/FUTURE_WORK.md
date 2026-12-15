# Future Work

1. **30-Year Climatology & Multi-Year IMD Archive:** Extend ERA5-Land and IMD gridded ingestion back to 1990–2026 to establish full 30-year WMO SPI/SPEI normals and multi-decadal extreme-event trend attribution.
2. **ISRO INSAT-3D/3DR & MOSDAC Soil Moisture Assimilation:** Assimilate sub-daily thermal infrared brightness temperatures and SCATSAT/SMAP soil moisture retrievals directly into the EnKF observation operator $\mathbf{H}$.
3. **Hydrodynamic Flood-Routing Coupling:** Couple predicted 1–7 day gridded precipitation and antecedent soil moisture with distributed hydrological models (e.g., VIC / HEC-RAS) in the Mahanadi and Indravati basins to produce true validated flood inundation forecasts.
4. **Probabilistic Rainfall Post-Processing (Zero-Inflated / Gamma-CQR):** Replace symmetric conformal intervals on skewed precipitation targets with asymmetric or two-part Gamma-hurdle conformal prediction to reduce interval width on dry days while preserving heavy-rain tail coverage.
5. **Crop-Yield Digital Twin Coupling:** Link district-level compound heat-drought trajectories and root-zone soil moisture anomalies directly with process-based crop models (DSSAT / AquaCrop) for Kharif paddy yield forecasting across Chhattisgarh.
