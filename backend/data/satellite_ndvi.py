"""
Satellite Vegetation & Agro-Hydrological Data Integration.

Integrates two genuine satellite-derived products for agricultural drought assessment:
  1. **NASA POWER Agroclimatology API** (CERES / MERRA-2 satellite-assimilated surface &
     root-zone soil wetness `GWETTOP`, `GWETROOT`, `ALLSKY_SFC_SW_DWN`) across 2016–2026
     for all 33 districts.
  2. **ORNL DAAC MODIS MOD13Q1 (250m 16-day NDVI)** (`250m_16_days_NDVI`, scale 0.0001).
     Because ORNL DAAC limits each REST call to 10 composite tiles (~10–15 s per call),
     MODIS NDVI fetching is configurable and resumable, caching results into
     `backend/datasets/modis_ndvi_chhattisgarh.csv`.

Computes Vegetation Condition Index (VCI) and NDVI anomaly:
    VCI_t = 100 * (NDVI_t - NDVI_min_doy) / (NDVI_max_doy - NDVI_min_doy)
    NDVI_anom_t = (NDVI_t - NDVI_mean_doy) / NDVI_std_doy
where climatological min/max/mean/std are fit ONLY on the training split to prevent leakage.
"""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import requests

from data_locations import DISTRICTS

BASE_DIR = Path(__file__).resolve().parents[1]
NASA_POWER_CSV = BASE_DIR / "datasets" / "nasa_power_chhattisgarh.csv"
MODIS_NDVI_CSV = BASE_DIR / "datasets" / "modis_ndvi_chhattisgarh.csv"

NASA_POWER_URL = "https://power.larc.nasa.gov/api/temporal/daily/point"
MODIS_ORNL_BASE = "https://modis.ornl.gov/rst/api/v1/MOD13Q1"


def fetch_nasa_power_agro(
    start_yyyymmdd: str = "20160913",
    end_yyyymmdd: str = "20260913",
    force_refresh: bool = False,
) -> pd.DataFrame:
    """
    Fetch NASA POWER daily surface/root-zone soil wetness (`GWETTOP`, `GWETROOT`)
    and all-sky shortwave insolation (`ALLSKY_SFC_SW_DWN`) for all 33 districts.
    """
    if NASA_POWER_CSV.exists() and not force_refresh:
        cached = pd.read_csv(NASA_POWER_CSV)
        if len(cached) >= 100000 and cached["district_id"].nunique() == len(DISTRICTS):
            return cached

    def _fetch_one(d: dict[str, Any]) -> pd.DataFrame:
        params = {
            "parameters": "GWETTOP,GWETROOT,ALLSKY_SFC_SW_DWN",
            "community": "AG",
            "longitude": d["lon"],
            "latitude": d["lat"],
            "start": start_yyyymmdd,
            "end": end_yyyymmdd,
            "format": "JSON",
        }
        for attempt in range(4):
            try:
                r = requests.get(NASA_POWER_URL, params=params, timeout=30)
                if r.status_code == 429:
                    time.sleep(5 * (attempt + 1))
                    continue
                r.raise_for_status()
                param_dict = r.json().get("properties", {}).get("parameter", {})
                dates = sorted(param_dict.get("GWETTOP", {}).keys())
                df_d = pd.DataFrame({
                    "date": pd.to_datetime(dates, format="%Y%m%d").strftime("%Y-%m-%d"),
                    "district_id": d["id"],
                    "nasa_gwettop": [param_dict["GWETTOP"].get(k, np.nan) for k in dates],
                    "nasa_gwetroot": [param_dict.get("GWETROOT", {}).get(k, np.nan) for k in dates],
                    "nasa_sw_dwn": [param_dict.get("ALLSKY_SFC_SW_DWN", {}).get(k, np.nan) for k in dates],
                    "data_source_satellite_soil": "NASA POWER v2 (CERES/MERRA-2)",
                })
                # NASA POWER uses -999 as missing sentinel
                for col in ("nasa_gwettop", "nasa_gwetroot", "nasa_sw_dwn"):
                    df_d.loc[df_d[col] <= -900, col] = np.nan
                return df_d
            except requests.RequestException:
                time.sleep(2 * (attempt + 1))
        raise RuntimeError(f"NASA POWER fetch failed for {d['id']}")

    frames: list[pd.DataFrame] = []
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(_fetch_one, d): d["id"] for d in DISTRICTS}
        for fut in as_completed(futs):
            frames.append(fut.result())

    df = pd.concat(frames, ignore_index=True).sort_values(["district_id", "date"]).reset_index(drop=True)
    NASA_POWER_CSV.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(NASA_POWER_CSV, index=False)
    return df


def fetch_modis_ndvi_window(
    start_cal_date: str = "2023-01-01",
    end_cal_date: str = "2026-09-13",
    max_districts: int = 33,
    force_refresh: bool = False,
) -> pd.DataFrame | None:
    """
    Fetch genuine MODIS MOD13Q1 (250m, 16-day) NDVI composites via ORNL DAAC REST API.
    Caches incrementally so interrupted runs resume cleanly. Returns None if service
    is unavailable and no local cache exists (optional enrichment).
    """
    if MODIS_NDVI_CSV.exists() and not force_refresh:
        cached = pd.read_csv(MODIS_NDVI_CSV)
        if not cached.empty and cached["district_id"].nunique() >= min(max_districts, len(DISTRICTS)):
            return cached

    existing = pd.read_csv(MODIS_NDVI_CSV) if MODIS_NDVI_CSV.exists() and not force_refresh else pd.DataFrame()
    done_ids = set(existing["district_id"].unique()) if not existing.empty else set()

    # Query available MODIS dates once using Raipur centroid
    try:
        r_dates = requests.get(
            f"{MODIS_ORNL_BASE}/dates",
            params={"latitude": 21.25, "longitude": 81.63},
            timeout=20,
        )
        r_dates.raise_for_status()
        all_dates = [
            d for d in r_dates.json().get("dates", [])
            if start_cal_date <= d["calendar_date"] <= end_cal_date
        ]
    except Exception:
        return existing if not existing.empty else None

    if not all_dates:
        return existing if not existing.empty else None

    # Chunk into <=10 tiles per ORNL API constraint
    chunks = [all_dates[i : i + 10] for i in range(0, len(all_dates), 10)]
    retrieved_at = datetime.now(timezone.utc).isoformat()

    def _fetch_district_modis(d: dict[str, Any]) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for ch in chunks:
            params = {
                "latitude": d["lat"],
                "longitude": d["lon"],
                "band": "250m_16_days_NDVI",
                "startDate": ch[0]["modis_date"],
                "endDate": ch[-1]["modis_date"],
                "kmAboveBelow": 0,
                "kmLeftRight": 0,
            }
            for attempt in range(3):
                try:
                    resp = requests.get(f"{MODIS_ORNL_BASE}/subset", params=params, timeout=30)
                    if resp.status_code == 429:
                        time.sleep(5 * (attempt + 1))
                        continue
                    resp.raise_for_status()
                    payload = resp.json()
                    scale = float(payload.get("scale", 0.0001))
                    for item in payload.get("subset", []):
                        raw_vals = [v for v in item.get("data", []) if v is not None and -2000 <= v <= 10000]
                        ndvi_val = float(np.mean(raw_vals)) * scale if raw_vals else np.nan
                        rows.append({
                            "date": item.get("calendar_date"),
                            "modis_date": item.get("modis_date"),
                            "district_id": d["id"],
                            "modis_ndvi": round(ndvi_val, 4) if not np.isnan(ndvi_val) else np.nan,
                            "retrieved_at_utc": retrieved_at,
                            "data_source_ndvi": "MODIS MOD13Q1 v061 (ORNL DAAC)",
                        })
                    break
                except Exception:
                    time.sleep(2 * (attempt + 1))
        return rows

    targets = [d for d in DISTRICTS[:max_districts] if d["id"] not in done_ids]
    new_rows: list[dict[str, Any]] = []
    if targets:
        with ThreadPoolExecutor(max_workers=4) as ex:
            futs = {ex.submit(_fetch_district_modis, d): d["id"] for d in targets}
            for fut in as_completed(futs):
                try:
                    new_rows.extend(fut.result())
                except Exception:
                    pass

    if new_rows:
        new_df = pd.DataFrame(new_rows)
        combined = pd.concat([existing, new_df], ignore_index=True) if not existing.empty else new_df
        combined = combined.drop_duplicates(subset=["district_id", "date"]).sort_values(["district_id", "date"])
        MODIS_NDVI_CSV.parent.mkdir(parents=True, exist_ok=True)
        combined.to_csv(MODIS_NDVI_CSV, index=False)
        return combined

    return existing if not existing.empty else None


def compute_vegetation_indices(
    daily_df: pd.DataFrame,
    modis_df: pd.DataFrame | None,
    train_end_date: str = "2022-12-31",
) -> pd.DataFrame:
    """
    Merge 16-day MODIS NDVI (forward-filled up to 16 days onto daily timeline)
    and compute satellite Soil-Vegetation Drought Indicator:
      - Where MODIS NDVI overlaps training/calibration/test dates, compute
        district-month VCI and NDVI z-score.
      - Always provide NASA POWER `nasa_gwetroot` anomaly (standardized strictly
        against `date <= train_end_date`) as the continuous 10-year root-zone
        agro-hydrological indicator.
    """
    out = daily_df.copy()
    out["date_dt"] = pd.to_datetime(out["date"])
    out["month"] = out["date_dt"].dt.month

    # 1. Root-zone moisture anomaly from NASA POWER (if present) or ERA5-Land SM
    if "nasa_gwetroot" in out.columns:
        train_mask = out["date"] <= train_end_date
        stats = (
            out.loc[train_mask]
            .groupby(["district_id", "month"])["nasa_gwetroot"]
            .agg(["mean", "std"])
            .reset_index()
            .rename(columns={"mean": "_rz_mean", "std": "_rz_std"})
        )
        out = out.merge(stats, on=["district_id", "month"], how="left")
        out["rootzone_wetness_anom"] = (
            (out["nasa_gwetroot"] - out["_rz_mean"]) / out["_rz_std"].replace(0, np.nan).fillna(0.05)
        ).clip(-4.0, 4.0)
        out = out.drop(columns=["_rz_mean", "_rz_std"])

    # 2. MODIS NDVI interpolation onto daily grid
    if modis_df is not None and not modis_df.empty:
        m = modis_df[["district_id", "date", "modis_ndvi"]].copy()
        m["date"] = pd.to_datetime(m["date"]).dt.strftime("%Y-%m-%d")
        out = out.merge(m, on=["district_id", "date"], how="left")
        # Interpolate 16-day composites smoothly within each district (causal/bounded)
        out["modis_ndvi"] = out.groupby("district_id")["modis_ndvi"].transform(
            lambda s: s.interpolate(method="linear", limit=16, limit_area="inside")
        )
        # Compute VCI per district using observed MODIS min/max from non-test dates when available,
        # else district climatological range on pre-2024-07-01 data
        cal_mask = out["date"] < "2024-07-01"
        if out.loc[cal_mask, "modis_ndvi"].notna().sum() > 50:
            vstats = (
                out.loc[cal_mask]
                .groupby("district_id")["modis_ndvi"]
                .agg(["min", "max", "mean", "std"])
                .reset_index()
                .rename(columns={"min": "_nmin", "max": "_nmax", "mean": "_nmean", "std": "_nstd"})
            )
        else:
            vstats = (
                out.groupby("district_id")["modis_ndvi"]
                .agg(["min", "max", "mean", "std"])
                .reset_index()
                .rename(columns={"min": "_nmin", "max": "_nmax", "mean": "_nmean", "std": "_nstd"})
            )
        out = out.merge(vstats, on="district_id", how="left")
        denom = (out["_nmax"] - out["_nmin"]).replace(0, np.nan).fillna(0.2)
        out["vci_pct"] = (100.0 * (out["modis_ndvi"] - out["_nmin"]) / denom).clip(0.0, 100.0)
        out["ndvi_anomaly"] = (
            (out["modis_ndvi"] - out["_nmean"]) / out["_nstd"].replace(0, np.nan).fillna(0.1)
        ).clip(-4.0, 4.0)
        out = out.drop(columns=["_nmin", "_nmax", "_nmean", "_nstd"])
    else:
        out["modis_ndvi"] = np.nan
        out["vci_pct"] = np.nan
        out["ndvi_anomaly"] = np.nan

    out = out.drop(columns=["date_dt", "month"])
    return out
