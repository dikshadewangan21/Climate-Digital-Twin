"""
Multi-Source Climate Data Fusion Pipeline for Chhattisgarh (33 Districts).

Combines:
  1. Preserved ERA5 Atmospheric Reanalysis (`historical_chhattisgarh.csv`, 2016-09-13..2026-09-13)
  2. ECMWF ERA5-Land Land-Surface Soil Moisture & Soil Temperature (`models=era5_land`)
  3. NASA POWER Satellite Agroclimatology (`GWETTOP`, `GWETROOT`, `ALLSKY_SFC_SW_DWN`)
  4. Optional MODIS MOD13Q1 250m 16-day NDVI (ORNL DAAC, when cached/available)
  5. Deterministic Quality Control (missingness, duplicates, physical bounds, thermal order, provenance)
  6. Independent IMD 2025 Gridded Rainfall (0.25 deg) & Temperature (1.0 deg) Cross-Validation
  7. Open-Meteo Previous Runs NWP 2025 Comparison
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from data.district_graph import DEFAULT_ELEVATIONS_M, PHYSIOGRAPHIC_ZONE, export_graph_artifacts
from data.era5_land import fetch_era5_land_soil_moisture, load_historical_atmospheric
from data.imd_validation import extract_imd_2025_districts, validate_against_imd
from data.open_meteo_nwp import fetch_historical_nwp_comparison
from data.quality_control import run_quality_control
from data.satellite_ndvi import compute_vegetation_indices, fetch_modis_ndvi_window, fetch_nasa_power_agro

BASE_DIR = Path(__file__).resolve().parents[1]
FUSED_CSV = BASE_DIR / "datasets" / "fused_chhattisgarh_research.csv"
QC_REPORT_JSON = BASE_DIR / "datasets" / "qc_report.json"
IMD_VAL_JSON = BASE_DIR / "datasets" / "imd_2025_validation.json"
GRAPH_DIR = BASE_DIR / "datasets" / "graph"


def build_fused_research_dataset(
    include_modis: bool = False,
    force_refresh: bool = False,
    train_end_date: str = "2022-06-30",
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """
    Build and quality-check the multi-source 33-district research dataset.
    Returns `(fused_df, metadata_summary)`.
    """
    if FUSED_CSV.exists() and QC_REPORT_JSON.exists() and not force_refresh:
        df = pd.read_csv(FUSED_CSV)
        qc = json.loads(QC_REPORT_JSON.read_text(encoding="utf-8"))
        return df, qc

    # 1. Load preserved ERA5 atmospheric archive
    atmos = load_historical_atmospheric()
    start_date = str(atmos["date"].min())
    end_date = str(atmos["date"].max())

    # 2. Fetch / load ERA5-Land soil moisture
    soil = fetch_era5_land_soil_moisture(start_date, end_date, force_refresh=force_refresh)
    soil_cols = [
        "district_id", "date",
        "soil_moisture_0_to_7cm_mean", "soil_moisture_7_to_28cm_mean",
        "soil_temperature_0_to_7cm_mean", "data_source_soil",
    ]
    soil_sub = soil[[c for c in soil_cols if c in soil.columns]].drop_duplicates(["district_id", "date"])

    # 3. Fetch / load NASA POWER satellite wetness
    nasa = fetch_nasa_power_agro(
        start_yyyymmdd=start_date.replace("-", ""),
        end_yyyymmdd=end_date.replace("-", ""),
        force_refresh=force_refresh,
    )
    nasa_sub = nasa[[
        "district_id", "date", "nasa_gwettop", "nasa_gwetroot", "nasa_sw_dwn",
        "data_source_satellite_soil",
    ]].drop_duplicates(["district_id", "date"])

    # 4. Merge multi-source feeds onto preserved atmospheric baseline
    fused = atmos.merge(soil_sub, on=["district_id", "date"], how="left")
    fused = fused.merge(nasa_sub, on=["district_id", "date"], how="left")

    # 5. Optional MODIS MOD13Q1 16-day NDVI (uses local cache if present, or fetches when enabled)
    modis_df = fetch_modis_ndvi_window() if include_modis else None
    if modis_df is None:
        modis_cache = BASE_DIR / "datasets" / "modis_ndvi_chhattisgarh.csv"
        if modis_cache.exists():
            modis_df = pd.read_csv(modis_cache)
    fused = compute_vegetation_indices(fused, modis_df, train_end_date=train_end_date)

    # 6. Static physiographic metadata & cyclical calendar features
    fused["elevation_m"] = fused["district_id"].map(DEFAULT_ELEVATIONS_M).fillna(320.0)
    fused["physiographic_zone"] = fused["district_id"].map(PHYSIOGRAPHIC_ZONE).fillna(2).astype(int)
    dt = pd.to_datetime(fused["date"])
    doy = dt.dt.dayofyear.astype(float)
    fused["doy_sin"] = np.sin(2.0 * np.pi * doy / 365.25)
    fused["doy_cos"] = np.cos(2.0 * np.pi * doy / 365.25)

    # 7. Run deterministic Quality Control
    required_cols = [
        "temperature_2m_mean", "temperature_2m_max", "temperature_2m_min",
        "precipitation_sum", "relative_humidity_2m_mean", "wind_speed_10m_mean",
        "surface_pressure_mean", "cloud_cover_mean",
        "shortwave_radiation_sum", "et0_fao_evapotranspiration",
        "soil_moisture_0_to_7cm_mean", "soil_moisture_7_to_28cm_mean",
    ]
    fused_clean, qc_report = run_quality_control(fused, required_cols=required_cols)

    # Drop legacy all-NaN column `uv_index_max` from modeling table while documenting it in QC report
    if "uv_index_max" in fused_clean.columns and fused_clean["uv_index_max"].isna().all():
        fused_clean = fused_clean.drop(columns=["uv_index_max"])

    fused_clean["fusion_version"] = "2.1-multisource"
    fused_clean["fusion_timestamp_utc"] = datetime.now(timezone.utc).isoformat()

    # 8. Persist fused dataset, QC report, spatial graph artifacts, and IMD 2025 validation
    FUSED_CSV.parent.mkdir(parents=True, exist_ok=True)
    fused_clean.to_csv(FUSED_CSV, index=False)

    graph_meta = export_graph_artifacts(GRAPH_DIR)
    imd_val = validate_against_imd(fused_clean)
    nwp_2025 = fetch_historical_nwp_comparison()

    qc_report["sources"] = {
        "atmospheric_reanalysis": "Open-Meteo ERA5 (historical_chhattisgarh.csv)",
        "land_surface_soil": "Open-Meteo ERA5-Land (soil_moisture_0_to_7cm_mean, 7_to_28cm_mean)",
        "satellite_agro": "NASA POWER v2 (GWETTOP, GWETROOT, ALLSKY_SFC_SW_DWN)",
        "satellite_ndvi": "MODIS MOD13Q1 v061 2025 (ORNL DAAC, 759 composites)" if modis_df is not None else "Not fetched (optional; NASA POWER GWETROOT active)",
        "independent_validation": "IMD 2025 Gridded Rainfall (0.25 deg) & Daily Tmax (1.0 deg)",
        "nwp_archive": "Open-Meteo Previous Runs API (2025 previous_day1 & previous_day3)" if nwp_2025 is not None else "Unavailable",
    }
    qc_report["spatial_graph"] = graph_meta["summary"]

    QC_REPORT_JSON.write_text(json.dumps(qc_report, indent=2), encoding="utf-8")
    IMD_VAL_JSON.write_text(json.dumps(imd_val, indent=2), encoding="utf-8")

    return fused_clean, qc_report
