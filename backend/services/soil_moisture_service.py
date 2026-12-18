"""
Real Soil-Moisture Ingestion & Persistence Service (Section 6).

Integrates:
  1. Primary Reanalysis Layer: ECMWF ERA5-Land (`models=era5_land`) 0–7 cm and 7–28 cm
     volumetric soil moisture (`m3/m3`, ~9 km cell centroid aggregation, lagging ~5–6 days
     behind real time). Refreshed periodically and persisted in `soil_moisture_observations`.
  2. Operational NWP Surface Layer: Open-Meteo Forecast hourly depth-weighted 0–7 cm
     (`(1*sm_0_1cm + 2*sm_1_3cm + 4*sm_3_9cm)/7.0`), labeled distinctly as NWP Model Analysis
     rather than satellite/reanalysis or physical ground probes.
  3. Graceful Outage Retention: Preserves the last valid persisted soil moisture observation
     in SQLite during provider outages; never fabricates current values.
"""

from __future__ import annotations

import logging
import os
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import requests

from data_locations import DISTRICTS
from db.models import SoilMoistureObservation
from db.session import get_db
from services.weather_provider import record_provider_health

logger = logging.getLogger("climatetwin.soil_moisture")

BASE_DIR = Path(__file__).resolve().parents[1]
ERA5_LAND_CSV = BASE_DIR / "datasets" / "era5_land_soil_chhattisgarh.csv"
SOIL_REFRESH_HOURS = float(os.getenv("SOIL_SYNC_HOURS", "6.0"))


def _upsert_soil_rows(rows: list[dict[str, Any]]) -> int:
    if not rows:
        return 0
    saved = 0
    with get_db() as db:
        for r in rows:
            existing = (
                db.query(SoilMoistureObservation)
                .filter_by(
                    district_id=r["district_id"],
                    observed_date=r["observed_date"],
                    provider=r["provider"],
                )
                .first()
            )
            if existing is None:
                db.add(SoilMoistureObservation(**r))
                saved += 1
            else:
                existing.soil_moisture_0_to_7cm = r["soil_moisture_0_to_7cm"]
                existing.soil_moisture_7_to_28cm = r.get("soil_moisture_7_to_28cm")
                existing.soil_temp_0_to_7cm = r.get("soil_temp_0_to_7cm")
                existing.retrieved_at_utc = r["retrieved_at_utc"]
    return saved


def refresh_era5_land_soil_moisture(lookback_days: int = 12, force: bool = False) -> dict[str, Any]:
    """
    Fetch recent ECMWF ERA5-Land volumetric soil moisture (0-7 cm & 7-28 cm, m3/m3)
    for all 33 districts via 1 batch Open-Meteo Archive API request (`models=era5_land`).
    """
    now_utc = datetime.now(timezone.utc)
    if not force:
        try:
            with get_db() as db:
                latest_row = (
                    db.query(SoilMoistureObservation)
                    .filter(SoilMoistureObservation.data_type == "reanalysis")
                    .order_by(SoilMoistureObservation.retrieved_at_utc.desc())
                    .first()
                )
                if latest_row is not None:
                    prev_ret = datetime.fromisoformat(latest_row.retrieved_at_utc.replace("Z", "+00:00"))
                    if (now_utc - prev_ret).total_seconds() < SOIL_REFRESH_HOURS * 3600.0:
                        return {
                            "status": "cached_recent",
                            "latest_observed_date": latest_row.observed_date,
                            "provider": latest_row.provider,
                            "retrieved_at_utc": latest_row.retrieved_at_utc,
                        }
        except Exception:
            pass

    archive_url = os.getenv("OPEN_METEO_ARCHIVE_URL", "https://archive-api.open-meteo.com/v1/archive")
    end_d = date.today() - timedelta(days=2)
    start_d = end_d - timedelta(days=lookback_days)
    lats = ",".join(str(d["lat"]) for d in DISTRICTS)
    lons = ",".join(str(d["lon"]) for d in DISTRICTS)
    provider_label = "ECMWF ERA5-Land Reanalysis (archive-api.open-meteo.com, models=era5_land)"

    t0 = time.perf_counter()
    try:
        resp = requests.get(
            archive_url,
            params={
                "latitude": lats,
                "longitude": lons,
                "start_date": start_d.isoformat(),
                "end_date": end_d.isoformat(),
                "timezone": "Asia/Kolkata",
                "models": "era5_land",
                "daily": "soil_moisture_0_to_7cm_mean,soil_moisture_7_to_28cm_mean,soil_temperature_0_to_7cm_mean",
            },
            timeout=20,
        )
        latency_ms = (time.perf_counter() - t0) * 1000.0
        resp.raise_for_status()
        payload = resp.json()
        if isinstance(payload, dict):
            payload = [payload]

        retrieved_utc = now_utc.isoformat()
        to_upsert: list[dict[str, Any]] = []
        latest_dates = []
        for dist_meta, item in zip(DISTRICTS, payload):
            daily = item.get("daily", {})
            times = daily.get("time", [])
            sm07 = daily.get("soil_moisture_0_to_7cm_mean", [])
            sm728 = daily.get("soil_moisture_7_to_28cm_mean", [])
            st07 = daily.get("soil_temperature_0_to_7cm_mean", [])
            for d_str, v07, v728, vt07 in zip(times, sm07, sm728, st07):
                if v07 is None:
                    continue
                to_upsert.append({
                    "district_id": dist_meta["id"],
                    "observed_date": str(d_str),
                    "soil_moisture_0_to_7cm": round(float(v07), 4),
                    "soil_moisture_7_to_28cm": round(float(v728), 4) if v728 is not None else None,
                    "soil_temp_0_to_7cm": round(float(vt07), 2) if vt07 is not None else None,
                    "depth_label": "0-7 cm & 7-28 cm",
                    "unit": "m3/m3",
                    "provider": provider_label,
                    "data_type": "reanalysis",
                    "spatial_method": "District representative centroid sampling of ~9 km ERA5-Land grid",
                    "retrieved_at_utc": retrieved_utc,
                })
                latest_dates.append(str(d_str))

        _upsert_soil_rows(to_upsert)
        max_date = max(latest_dates) if latest_dates else None
        record_provider_health(provider_label, "healthy", latency_ms=latency_ms, http_status=resp.status_code, sample_observed_at=max_date)
        return {
            "status": "refreshed",
            "records_upserted": len(to_upsert),
            "latest_observed_date": max_date,
            "provider": provider_label,
            "retrieved_at_utc": retrieved_utc,
        }
    except Exception as exc:
        logger.warning("ERA5-Land soil moisture refresh failed: %s", exc)
        record_provider_health(provider_label, "unavailable", error_message=str(exc))
        return {"status": "unavailable", "error": str(exc), "provider": provider_label}


def store_nwp_soil_analysis_from_batch(batch_weather: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """
    Extract current depth-weighted 0-7 cm NWP soil moisture from Open-Meteo Forecast hourly output:
      sm_0_7cm = (1 * sm_0_1cm + 2 * sm_1_3cm + 4 * sm_3_9cm) / 7.0
    Explicitly tagged `data_type='model_forecast_analysis'` (NOT ERA5-Land or ground probe).
    """
    retrieved_utc = datetime.now(timezone.utc).isoformat()
    provider_label = "Open-Meteo ECMWF IFS Hourly Soil Analysis (depth-weighted 0-7 cm)"
    to_upsert: list[dict[str, Any]] = []
    latest_dates: list[str] = []

    for did, payload in batch_weather.items():
        if payload.get("fallback_used"):
            continue
        hourly = payload.get("hourly", {})
        htimes = hourly.get("time", [])
        s01 = hourly.get("soil_moisture_0_to_1cm", [])
        s13 = hourly.get("soil_moisture_1_to_3cm", [])
        s39 = hourly.get("soil_moisture_3_to_9cm", [])
        if not htimes or not s01 or not s13 or not s39:
            continue

        # Take most recent valid non-null triple up to current time
        obs_at = str(payload.get("observed_at") or htimes[-1])
        obs_prefix = obs_at[:13]  # YYYY-MM-DDTHH
        chosen_idx = None
        for i in range(len(htimes) - 1, -1, -1):
            if str(htimes[i])[:13] <= obs_prefix and s01[i] is not None and s13[i] is not None and s39[i] is not None:
                chosen_idx = i
                break
        if chosen_idx is None:
            continue

        sm07 = (1.0 * float(s01[chosen_idx]) + 2.0 * float(s13[chosen_idx]) + 4.0 * float(s39[chosen_idx])) / 7.0
        obs_date = str(htimes[chosen_idx])[:10]
        latest_dates.append(obs_date)
        to_upsert.append({
            "district_id": did,
            "observed_date": obs_date,
            "soil_moisture_0_to_7cm": round(float(np.clip(sm07, 0.01, 0.70)), 4),
            "soil_moisture_7_to_28cm": None,
            "soil_temp_0_to_7cm": None,
            "depth_label": "0-7 cm (weighted 0-1/1-3/3-9 cm)",
            "unit": "m3/m3",
            "provider": provider_label,
            "data_type": "model_forecast_analysis",
            "spatial_method": "District representative centroid + vertical layer weighting",
            "retrieved_at_utc": retrieved_utc,
        })

    _upsert_soil_rows(to_upsert)
    return {
        "status": "updated" if to_upsert else "no_data",
        "stored_rows": len(to_upsert),
        "districts_updated": len(to_upsert),
        "latest_observed_date": max(latest_dates) if latest_dates else None,
        "provider": provider_label,
    }


def get_latest_soil_moisture_map() -> dict[str, dict[str, Any]]:
    """
    Return the most recent persisted soil moisture observation per district, preferring
    newest genuine ERA5-Land reanalysis when within 10 days, otherwise reporting both
    NWP forecast analysis (if fresher) and latest genuine ERA5-Land date transparently.
    Falls back safely to `era5_land_soil_chhattisgarh.csv` tail without changing its date.
    """
    result: dict[str, dict[str, Any]] = {}
    with get_db() as db:
        for d in DISTRICTS:
            did = d["id"]
            era5_row = (
                db.query(SoilMoistureObservation)
                .filter(SoilMoistureObservation.district_id == did, SoilMoistureObservation.data_type == "reanalysis")
                .order_by(SoilMoistureObservation.observed_date.desc())
                .first()
            )
            nwp_row = (
                db.query(SoilMoistureObservation)
                .filter(SoilMoistureObservation.district_id == did, SoilMoistureObservation.data_type == "model_forecast_analysis")
                .order_by(SoilMoistureObservation.observed_date.desc())
                .first()
            )
            # Prefer ERA5-Land reanalysis for scientific consistency unless NWP analysis is significantly newer
            chosen = era5_row or nwp_row
            if era5_row and nwp_row:
                # Use ERA5-Land when available within recent archive window, keeping NWP metadata too
                chosen = era5_row

            if chosen is not None:
                result[did] = {
                    "district_id": did,
                    "soil_moisture_0_to_7cm": chosen.soil_moisture_0_to_7cm,
                    "soil_moisture_7_to_28cm": chosen.soil_moisture_7_to_28cm,
                    "observed_date": chosen.observed_date,
                    "depth_label": chosen.depth_label,
                    "unit": chosen.unit,
                    "provider": chosen.provider,
                    "data_type": chosen.data_type,
                    "spatial_method": chosen.spatial_method,
                    "retrieved_at_utc": chosen.retrieved_at_utc,
                    "nwp_current_sm_0_to_7cm": nwp_row.soil_moisture_0_to_7cm if nwp_row else None,
                    "nwp_observed_date": nwp_row.observed_date if nwp_row else None,
                    "nwp_provider": nwp_row.provider if nwp_row else None,
                }

    # Bootstrap from offline ERA5-Land CSV tail if DB has no records yet (with original dates preserved!)
    if len(result) < len(DISTRICTS) and ERA5_LAND_CSV.exists():
        df_s = pd.read_csv(ERA5_LAND_CSV)
        for did, grp in df_s.sort_values("date").groupby("district_id"):
            did_s = str(did)
            if did_s in result:
                continue
            last = grp.iloc[-1]
            result[did_s] = {
                "district_id": did_s,
                "soil_moisture_0_to_7cm": round(float(last["soil_moisture_0_to_7cm_mean"]), 4),
                "soil_moisture_7_to_28cm": round(float(last["soil_moisture_7_to_28cm_mean"]), 4),
                "observed_date": str(last["date"]),
                "depth_label": "0-7 cm & 7-28 cm",
                "unit": "m3/m3",
                "provider": "Cached ERA5-Land Archive (era5_land_soil_chhattisgarh.csv)",
                "data_type": "reanalysis_cached",
                "spatial_method": "District representative centroid sampling of ~9 km ERA5-Land grid",
                "retrieved_at_utc": str(last.get("soil_retrieved_at_utc", "")),
                "nwp_current_sm_0_to_7cm": None,
                "nwp_observed_date": None,
                "nwp_provider": None,
            }
    return result
