"""
ERA5-Land Reanalysis & Local Historical Archive Loader.

Preserves `backend/datasets/historical_chhattisgarh.csv` as the authoritative
10-year atmospheric archive (2016-09-13 to 2026-09-13, 33 districts, 120,549 rows)
and enriches it with ECMWF ERA5-Land volumetric soil moisture and soil temperature
from the Open-Meteo Historical Archive API (`models=era5_land`).

Important Scientific Distinction:
  ERA5-Land is a land-surface reanalysis product (~9 km spatial grid), NOT direct
  in-situ weather station observation. It serves as the harmonized atmospheric +
  land-surface model input; independent ground-truth validation is performed
  against IMD gridded rainfall/temperature datasets.
"""

from __future__ import annotations

import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import requests

from data_locations import DISTRICTS

BASE_DIR = Path(__file__).resolve().parents[1]
HIST_CSV = BASE_DIR / "datasets" / "historical_chhattisgarh.csv"
SOIL_CACHE_CSV = BASE_DIR / "datasets" / "era5_land_soil_chhattisgarh.csv"
OPEN_METEO_ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"

SOIL_VARS = [
    "soil_moisture_0_to_7cm_mean",
    "soil_moisture_7_to_28cm_mean",
    "soil_temperature_0_to_7cm_mean",
]


def load_historical_atmospheric() -> pd.DataFrame:
    """Load the preserved `historical_chhattisgarh.csv` archive."""
    if not HIST_CSV.exists():
        raise FileNotFoundError(f"Authoritative dataset missing: {HIST_CSV}")
    df = pd.read_csv(HIST_CSV)
    if "date" not in df.columns and "time" in df.columns:
        df["date"] = df["time"]
    df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
    df["data_source_atmos"] = "Open-Meteo ERA5 Reanalysis"
    return df


def fetch_era5_land_soil_moisture(
    start_date: str,
    end_date: str,
    force_refresh: bool = False,
    batch_size: int = 11,
) -> pd.DataFrame:
    """
    Fetch ERA5-Land soil moisture & soil temperature for all 33 districts.
    Uses multi-coordinate batching (3 batches of 11 districts) and caches locally.
    """
    if SOIL_CACHE_CSV.exists() and not force_refresh:
        cached = pd.read_csv(SOIL_CACHE_CSV)
        if len(cached) >= 100000 and cached["district_id"].nunique() == len(DISTRICTS):
            return cached

    frames: list[pd.DataFrame] = []
    retrieved_at = datetime.now(timezone.utc).isoformat()

    for i in range(0, len(DISTRICTS), batch_size):
        chunk = DISTRICTS[i : i + batch_size]
        lats = ",".join(str(d["lat"]) for d in chunk)
        lons = ",".join(str(d["lon"]) for d in chunk)
        params = {
            "latitude": lats,
            "longitude": lons,
            "start_date": start_date,
            "end_date": end_date,
            "daily": ",".join(SOIL_VARS),
            "models": "era5_land",
            "timezone": "Asia/Kolkata",
        }
        payload = None
        for attempt in range(4):
            try:
                resp = requests.get(OPEN_METEO_ARCHIVE_URL, params=params, timeout=45)
                if resp.status_code == 429:
                    time.sleep(10 * (attempt + 1))
                    continue
                resp.raise_for_status()
                payload = resp.json()
                break
            except requests.RequestException:
                time.sleep(3 * (attempt + 1))

        if payload is None:
            raise RuntimeError(f"Failed ERA5-Land batch starting at district index {i}")

        items = payload if isinstance(payload, list) else [payload]
        for dist, item in zip(chunk, items):
            daily = item.get("daily", {})
            df_d = pd.DataFrame(daily)
            df_d = df_d.rename(columns={"time": "date"})
            df_d["district_id"] = dist["id"]
            df_d["elevation_m"] = item.get("elevation")
            df_d["soil_retrieved_at_utc"] = retrieved_at
            df_d["data_source_soil"] = "Open-Meteo ERA5-Land Reanalysis"
            frames.append(df_d)

        time.sleep(0.6)

    result = pd.concat(frames, ignore_index=True)
    SOIL_CACHE_CSV.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(SOIL_CACHE_CSV, index=False)
    return result
