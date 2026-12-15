"""
Data Quality Control (QC), Provenance, and Validation Utilities.

Checks every climate record for:
  1. Missingness & NaN accounting (excluding known-absent fields like legacy uv_index_max)
  2. Duplicate (district_id, date) keys
  3. Physical range / outlier bounds tailored to Chhattisgarh climatology
  4. Cross-variable physical consistency (e.g., Tmin <= Tmean <= Tmax, RH in [0, 100], rain >= 0)
  5. Temporal completeness (contiguous daily calendar per district)
  6. Spatial alignment (valid coordinates inside Chhattisgarh bounding box)
  7. Standardized QC bitmask / categorical flags and structured QC audit reports
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd

# Physical & climatological bounds for Chhattisgarh daily weather
PHYSICAL_BOUNDS: dict[str, tuple[float, float]] = {
    "temperature_2m_mean": (-2.0, 50.0),
    "temperature_2m_max": (0.0, 52.0),
    "temperature_2m_min": (-5.0, 42.0),
    "precipitation_sum": (0.0, 500.0),
    "relative_humidity_2m_mean": (2.0, 100.0),
    "wind_speed_10m_mean": (0.0, 120.0),
    "wind_speed_10m_max": (0.0, 160.0),
    "surface_pressure_mean": (850.0, 1050.0),
    "cloud_cover_mean": (0.0, 100.0),
    "shortwave_radiation_sum": (0.0, 40.0),
    "et0_fao_evapotranspiration": (0.0, 20.0),
    "soil_moisture_0_to_7cm_mean": (0.0, 0.75),
    "soil_moisture_7_to_28cm_mean": (0.0, 0.75),
    "soil_temperature_0_to_7cm_mean": (0.0, 55.0),
    "ndvi": (-0.2, 1.0),
}

CG_BBOX = {"lat_min": 17.5, "lat_max": 24.5, "lon_min": 79.8, "lon_max": 84.8}


def run_quality_control(
    df: pd.DataFrame,
    date_col: str = "date",
    district_col: str = "district_id",
    required_cols: list[str] | None = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """
    Run deterministic QC checks on a multi-district daily climate DataFrame.

    Adds:
      - `qc_flag`: 'PASS', 'SUSPECT_IMPUTED', or 'FAIL'
      - `qc_notes`: semicolon-separated diagnostic tags (empty when PASS)
    Returns `(cleaned_df, qc_report)`.
    """
    work = df.copy()
    if date_col not in work.columns and "time" in work.columns:
        work[date_col] = work["time"]

    work[date_col] = pd.to_datetime(work[date_col]).dt.strftime("%Y-%m-%d")
    initial_rows = len(work)

    # 1. Duplicate check on (district_id, date)
    dup_mask = work.duplicated(subset=[district_col, date_col], keep="first")
    n_duplicates = int(dup_mask.sum())
    if n_duplicates > 0:
        work = work.loc[~dup_mask].copy()

    work = work.sort_values([district_col, date_col]).reset_index(drop=True)

    # 2. Spatial bounds check
    spatial_bad = pd.Series(False, index=work.index)
    if "latitude" in work.columns and "longitude" in work.columns:
        spatial_bad = (
            (work["latitude"] < CG_BBOX["lat_min"])
            | (work["latitude"] > CG_BBOX["lat_max"])
            | (work["longitude"] < CG_BBOX["lon_min"])
            | (work["longitude"] > CG_BBOX["lon_max"])
        )

    # 3. Missingness & physical range checks
    core_cols = required_cols or [
        c for c in [
            "temperature_2m_mean", "temperature_2m_max", "temperature_2m_min",
            "precipitation_sum", "relative_humidity_2m_mean", "wind_speed_10m_mean",
            "surface_pressure_mean", "cloud_cover_mean",
            "shortwave_radiation_sum", "et0_fao_evapotranspiration",
        ]
        if c in work.columns
    ]

    optional_cols = [
        c for c in ["uv_index_max", "modis_ndvi", "vci_pct", "ndvi_anomaly"]
        if c in work.columns and c not in core_cols
    ]

    missing_counts = {c: int(work[c].isna().sum()) for c in work.columns}
    missing_pct = {
        c: round(100.0 * float(work[c].isna().mean()), 2)
        for c in work.columns if work[c].isna().any()
    }
    outlier_counts: dict[str, int] = {}
    suspect_mask = pd.Series(False, index=work.index)
    notes = pd.Series("", index=work.index, dtype=object)

    for col, (lo, hi) in PHYSICAL_BOUNDS.items():
        if col not in work.columns:
            continue
        vals = pd.to_numeric(work[col], errors="coerce")
        out_mask = vals.notna() & ((vals < lo) | (vals > hi))
        n_out = int(out_mask.sum())
        outlier_counts[col] = n_out
        if n_out > 0:
            suspect_mask |= out_mask
            work.loc[out_mask, col] = np.clip(vals.loc[out_mask], lo, hi)
            notes.loc[out_mask] = notes.loc[out_mask] + f"clipped:{col};"

    # 4. Cross-variable thermal consistency: Tmin <= Tmean <= Tmax
    thermal_inconsistent = 0
    if {"temperature_2m_min", "temperature_2m_mean", "temperature_2m_max"}.issubset(work.columns):
        tmin = work["temperature_2m_min"]
        tmean = work["temperature_2m_mean"]
        tmax = work["temperature_2m_max"]
        bad_t = (tmin > tmean + 0.5) | (tmean > tmax + 0.5) | (tmin > tmax + 0.5)
        thermal_inconsistent = int(bad_t.sum())
        if thermal_inconsistent > 0:
            suspect_mask |= bad_t
            notes.loc[bad_t] = notes.loc[bad_t] + "thermal_order;"
            work.loc[bad_t, "temperature_2m_min"] = np.minimum(tmin[bad_t], tmean[bad_t])
            work.loc[bad_t, "temperature_2m_max"] = np.maximum(tmax[bad_t], tmean[bad_t])

    # 5. Missing value imputation ONLY on required modeling columns
    imputed_counts: dict[str, int] = {}
    for col in core_cols:
        na_mask = work[col].isna()
        n_na = int(na_mask.sum())
        imputed_counts[col] = n_na
        if n_na > 0:
            suspect_mask |= na_mask
            notes.loc[na_mask] = notes.loc[na_mask] + f"imputed:{col};"
            work[col] = work.groupby(district_col)[col].transform(
                lambda s: s.interpolate(method="linear", limit_direction="both")
            )

    # 6. Temporal continuity check per district
    date_dt = pd.to_datetime(work[date_col])
    min_d, max_d = date_dt.min(), date_dt.max()
    expected_days = int((max_d - min_d).days) + 1
    counts_per_dist = work.groupby(district_col)[date_col].nunique()
    incomplete_districts = {
        str(k): int(expected_days - v)
        for k, v in counts_per_dist.items()
        if int(v) != expected_days
    }

    fail_mask = spatial_bad | work[core_cols].isna().any(axis=1)
    opt_missing_mask = work[optional_cols].isna().any(axis=1) if optional_cols else pd.Series(False, index=work.index)
    work["qc_flag"] = np.where(
        fail_mask,
        "FAIL",
        np.where(
            suspect_mask,
            "SUSPECT_IMPUTED",
            np.where(opt_missing_mask, "PASS_CORE_ONLY", "PASS"),
        ),
    )
    work["qc_notes"] = notes.str.rstrip(";")

    report = {
        "qc_timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "initial_rows": initial_rows,
        "final_rows": len(work),
        "duplicates_removed": n_duplicates,
        "districts": int(work[district_col].nunique()),
        "date_range": {"start": str(min_d.date()), "end": str(max_d.date()), "expected_days": expected_days},
        "required_columns": core_cols,
        "optional_columns": optional_cols,
        "incomplete_districts": incomplete_districts,
        "spatial_outliers": int(spatial_bad.sum()),
        "thermal_order_corrections": thermal_inconsistent,
        "missing_counts_before_qc": {k: v for k, v in missing_counts.items() if v > 0},
        "missing_pct_before_qc": missing_pct,
        "physical_bound_outliers": {k: v for k, v in outlier_counts.items() if v > 0},
        "flag_distribution": {str(k): int(v) for k, v in work["qc_flag"].value_counts().items()},
    }
    return work, report
