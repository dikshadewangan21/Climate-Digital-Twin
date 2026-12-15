"""
Open-Meteo Live Weather & Historical NWP Forecast Archive Client.

Fetches historical Open-Meteo operational NWP forecasts from
`https://previous-runs-api.open-meteo.com/v1/forecast` per district
for benchmarking ML forecasts against NWP baselines.
"""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import requests

from data_locations import DISTRICTS

BASE_DIR = Path(__file__).resolve().parents[1]
NWP_CACHE_CSV = BASE_DIR / "datasets" / "open_meteo_nwp_2025.csv"
PREV_RUNS_URL = "https://previous-runs-api.open-meteo.com/v1/forecast"


def fetch_historical_nwp_comparison(
    start_date: str = "2025-01-01",
    end_date: str = "2025-12-31",
    force_refresh: bool = False,
) -> pd.DataFrame | None:
    """
    Fetch historical Open-Meteo operational NWP forecasts (1-day lead via
    previous-runs API) per district. Returns None gracefully if unreachable.
    """
    if NWP_CACHE_CSV.exists() and not force_refresh:
        cached = pd.read_csv(NWP_CACHE_CSV)
        if not cached.empty and cached["district_id"].nunique() >= len(DISTRICTS):
            return cached

    retrieved_at = datetime.now(timezone.utc).isoformat()

    def _fetch_one(dist: dict[str, Any]) -> pd.DataFrame | None:
        params = {
            "latitude": dist["lat"],
            "longitude": dist["lon"],
            "start_date": start_date,
            "end_date": end_date,
            "daily": "temperature_2m_mean,temperature_2m_max,temperature_2m_min,precipitation_sum",
            "timezone": "Asia/Kolkata",
        }
        for attempt in range(3):
            try:
                resp = requests.get(PREV_RUNS_URL, params=params, timeout=20)
                if resp.status_code == 429:
                    time.sleep(2 * (attempt + 1))
                    continue
                resp.raise_for_status()
                daily = resp.json().get("daily", {})
                if not daily.get("time"):
                    return None
                df_d = pd.DataFrame(daily).rename(columns={
                    "time": "date",
                    "temperature_2m_mean": "nwp_temp_mean",
                    "temperature_2m_max": "nwp_temp_max",
                    "temperature_2m_min": "nwp_temp_min",
                    "precipitation_sum": "nwp_rain_sum",
                })
                df_d["district_id"] = dist["id"]
                df_d["nwp_retrieved_at_utc"] = retrieved_at
                df_d["nwp_source"] = "Open-Meteo Previous Runs NWP Archive"
                return df_d
            except Exception:
                time.sleep(1.5 * (attempt + 1))
        return None

    frames: list[pd.DataFrame] = []
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = [ex.submit(_fetch_one, d) for d in DISTRICTS]
        for fut in as_completed(futs):
            res = fut.result()
            if res is not None:
                frames.append(res)

    if not frames:
        return None

    result = pd.concat(frames, ignore_index=True).sort_values(["district_id", "date"]).reset_index(drop=True)
    NWP_CACHE_CSV.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(NWP_CACHE_CSV, index=False)
    return result
