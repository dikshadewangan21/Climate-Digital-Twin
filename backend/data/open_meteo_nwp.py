"""
Open-Meteo Live Weather & Historical NWP Forecast Archive Client (Fair Lead Protocol).

Fetches authentic 1-day-ahead (`previous_day1`) and 3-day-ahead (`previous_day3`)
historical NWP forecasts from `https://previous-runs-api.open-meteo.com/v1/forecast`
via hourly forecast-run variables aggregated to daily (IST), ensuring a fair
forecast-issuance comparison against ML models rather than day-0 best-match runs.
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
NWP_CACHE_CSV = BASE_DIR / "datasets" / "open_meteo_nwp_2025_fair.csv"
PREV_RUNS_URL = "https://previous-runs-api.open-meteo.com/v1/forecast"


def fetch_historical_nwp_comparison(
    start_date: str = "2025-01-01",
    end_date: str = "2025-12-31",
    force_refresh: bool = False,
) -> pd.DataFrame | None:
    """
    Fetch authentic 1-day-ahead (`previous_day1`) and 3-day-ahead (`previous_day3`)
    operational NWP forecasts aggregated from hourly previous-runs archives.
    Returns None gracefully if unreachable.
    """
    if NWP_CACHE_CSV.exists() and not force_refresh:
        cached = pd.read_csv(NWP_CACHE_CSV)
        if not cached.empty and "nwp_tmax_prev1d" in cached.columns and cached["district_id"].nunique() >= len(DISTRICTS):
            return cached

    retrieved_at = datetime.now(timezone.utc).isoformat()

    def _fetch_one(dist: dict[str, Any]) -> pd.DataFrame | None:
        params = {
            "latitude": dist["lat"],
            "longitude": dist["lon"],
            "start_date": start_date,
            "end_date": end_date,
            "hourly": ",".join([
                "temperature_2m_previous_day1",
                "temperature_2m_previous_day3",
                "precipitation_previous_day1",
                "precipitation_previous_day3",
            ]),
            "timezone": "Asia/Kolkata",
        }
        for attempt in range(3):
            try:
                resp = requests.get(PREV_RUNS_URL, params=params, timeout=30)
                if resp.status_code == 429:
                    time.sleep(2.5 * (attempt + 1))
                    continue
                resp.raise_for_status()
                hourly = resp.json().get("hourly", {})
                if not hourly.get("time"):
                    return None
                df_h = pd.DataFrame(hourly)
                df_h["date"] = pd.to_datetime(df_h["time"]).dt.strftime("%Y-%m-%d")
                df_d = df_h.groupby("date", as_index=False).agg(
                    nwp_tmax_prev1d=("temperature_2m_previous_day1", "max"),
                    nwp_tmean_prev1d=("temperature_2m_previous_day1", "mean"),
                    nwp_rain_prev1d=("precipitation_previous_day1", "sum"),
                    nwp_tmax_prev3d=("temperature_2m_previous_day3", "max"),
                    nwp_rain_prev3d=("precipitation_previous_day3", "sum"),
                )
                df_d["district_id"] = dist["id"]
                df_d["nwp_retrieved_at_utc"] = retrieved_at
                df_d["nwp_source"] = "Open-Meteo Previous Runs NWP (previous_day1 & previous_day3)"
                return df_d
            except Exception:
                time.sleep(1.5 * (attempt + 1))
        return None

    frames: list[pd.DataFrame] = []
    with ThreadPoolExecutor(max_workers=5) as ex:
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
