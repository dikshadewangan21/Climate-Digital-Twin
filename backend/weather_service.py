"""
Weather Data, Freshness & Resilient Caching Facade.

Delegates external requests to `services.weather_provider.OpenMeteoProvider`.
Guarantees that fallback historical records NEVER receive fabricated current dates,
and that every payload carries full freshness metadata (`source`, `data_type`,
`observed_at`, `retrieved_at_utc`, `valid_time`, `is_live`, `is_stale`,
`fallback_used`, `data_age_minutes`, `status`).
"""

from __future__ import annotations

import csv
import json
import time
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import requests  # retained for mockability in outage tests

from data_locations import DISTRICTS
from services.weather_provider import (
    CACHE_TTL_SECONDS,
    OpenMeteoProvider,
    build_freshness_metadata,
)

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
HISTORICAL_URL = "https://archive-api.open-meteo.com/v1/archive"
DAILY_VARS = OpenMeteoProvider.DAILY_VARS

CACHE_TTL = CACHE_TTL_SECONDS
FALLBACK_RETRY_TTL = 60.0  # retry external provider after 60s when fallback is active

_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_BATCH_CACHE: dict[str, tuple[float, dict[str, dict[str, Any]]]] = {}
_PROVIDER = OpenMeteoProvider()
PROVIDER = _PROVIDER

CSV_PATH = Path(__file__).resolve().parent / "datasets" / "historical_chhattisgarh.csv"
_CSV_DATA: dict[str, list[dict[str, Any]]] | None = None


def _load_csv_index() -> dict[str, list[dict[str, Any]]]:
    global _CSV_DATA
    if _CSV_DATA is not None:
        return _CSV_DATA
    _CSV_DATA = {}
    if not CSV_PATH.exists():
        return _CSV_DATA
    try:
        with open(CSV_PATH, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for r in reader:
                did = r.get("district_id", "").lower()
                if did not in _CSV_DATA:
                    _CSV_DATA[did] = []
                _CSV_DATA[did].append(r)
    except Exception:
        pass
    return _CSV_DATA


def _find_district_id(lat: float, lon: float) -> str:
    best_id = "raipur"
    min_dist = float("inf")
    for d in DISTRICTS:
        dist = (d["lat"] - lat) ** 2 + (d["lon"] - lon) ** 2
        if dist < min_dist:
            min_dist = dist
            best_id = d["id"]
    return best_id


def _dataset_fallback(lat: float, lon: float, past_days: int, forecast_days: int) -> dict[str, Any]:
    """
    Return last available genuine historical ERA5 record WITHOUT fabricating current dates.
    Explicitly marks payload with `is_live=False`, `is_stale=True`, `fallback_used=True`.
    """
    did = _find_district_id(lat, lon)
    index = _load_csv_index()
    records = index.get(did, [])
    if not records and index:
        records = next(iter(index.values()))

    needed = max(15, past_days + forecast_days + 1)
    sample = records[-needed:] if len(records) >= needed else records
    retrieved_utc = datetime.now(timezone.utc).isoformat()

    if not sample:
        fresh = build_freshness_metadata(
            source="Unavailable (Open-Meteo unreachable & local archive empty)",
            data_type="unavailable",
            observed_at=None,
            retrieved_at_utc=retrieved_utc,
            valid_time=None,
            is_live=False,
            is_stale=True,
            fallback_used=True,
            status="unavailable",
        )
        return {
            "latitude": lat,
            "longitude": lon,
            "timezone": "Asia/Kolkata",
            "data_source": fresh["source"],
            **fresh,
            "current": {"time": None},
            "daily": {"time": []},
        }

    # Preserve EXACT original archive observation dates — NEVER overwrite with date.today()
    times = [str(r.get("date") or r.get("time") or "") for r in sample]
    latest = sample[-1]
    actual_obs_date = times[-1]

    fresh = build_freshness_metadata(
        source="Local Historical Archive Fallback (historical_chhattisgarh.csv — Open-Meteo ERA5)",
        data_type="historical_fallback",
        observed_at=actual_obs_date,
        retrieved_at_utc=retrieved_utc,
        valid_time=actual_obs_date,
        is_live=False,
        is_stale=True,
        fallback_used=True,
        status="fallback_historical",
    )

    return {
        "latitude": lat,
        "longitude": lon,
        "timezone": "Asia/Kolkata",
        "data_source": fresh["source"],
        **fresh,
        "current": {
            "time": actual_obs_date,
            "temperature_2m": float(latest.get("temperature_2m_mean") or 0.0),
            "relative_humidity_2m": float(latest.get("relative_humidity_2m_mean") or 0.0),
            "apparent_temperature": float(latest.get("apparent_temperature_mean") or 0.0),
            "precipitation": float(latest.get("precipitation_sum") or 0.0),
            "rain": float(latest.get("precipitation_sum") or 0.0),
            "cloud_cover": float(latest.get("cloud_cover_mean") or 0.0),
            "pressure_msl": float(latest.get("surface_pressure_mean") or 1010.0),
            "wind_speed_10m": float(latest.get("wind_speed_10m_mean") or 0.0),
            "wind_direction_10m": 180.0,
            "wind_gusts_10m": float(latest.get("wind_gusts_10m_max") or 0.0),
        },
        "daily": {
            "time": times,
            "weather_code": [int(float(r.get("weather_code") or 1)) for r in sample],
            "temperature_2m_mean": [float(r.get("temperature_2m_mean") or 0.0) for r in sample],
            "temperature_2m_max": [float(r.get("temperature_2m_max") or 0.0) for r in sample],
            "temperature_2m_min": [float(r.get("temperature_2m_min") or 0.0) for r in sample],
            "apparent_temperature_mean": [float(r.get("apparent_temperature_mean") or 0.0) for r in sample],
            "precipitation_sum": [float(r.get("precipitation_sum") or 0.0) for r in sample],
            "precipitation_probability_max": [0 for _ in sample],
            "relative_humidity_2m_mean": [float(r.get("relative_humidity_2m_mean") or 0.0) for r in sample],
            "wind_speed_10m_mean": [float(r.get("wind_speed_10m_mean") or 0.0) for r in sample],
            "wind_speed_10m_max": [float(r.get("wind_speed_10m_max") or 0.0) for r in sample],
            "wind_gusts_10m_max": [float(r.get("wind_gusts_10m_max") or 0.0) for r in sample],
            "surface_pressure_mean": [float(r.get("surface_pressure_mean") or 1010.0) for r in sample],
            "cloud_cover_mean": [float(r.get("cloud_cover_mean") or 0.0) for r in sample],
            "shortwave_radiation_sum": [float(r.get("shortwave_radiation_sum") or 0.0) for r in sample],
            "et0_fao_evapotranspiration": [float(r.get("et0_fao_evapotranspiration") or 0.0) for r in sample],
        },
    }


def _stale_cached_copy(cached_val: dict[str, Any], err_msg: str) -> dict[str, Any]:
    """Return last genuine live response tagged explicitly as stale cached data during outage."""
    stale_copy = dict(cached_val)
    fresh = build_freshness_metadata(
        source=cached_val.get("source", OpenMeteoProvider.name),
        data_type="cached_live",
        observed_at=cached_val.get("observed_at"),
        retrieved_at_utc=cached_val.get("retrieved_at_utc"),
        valid_time=cached_val.get("valid_time"),
        is_live=False,
        is_stale=True,
        fallback_used=True,
        status="stale",
        extra={"provider_error": err_msg[:200]},
    )
    stale_copy.update(fresh)
    stale_copy["data_source"] = f"{fresh['source']} (Stale Cache)"
    return stale_copy


def _cached_live_copy(cached_val: dict[str, Any]) -> dict[str, Any]:
    """Annotate unexpired live cache hits transparently with current age & cached indicator."""
    copy_val = dict(cached_val)
    if cached_val.get("fallback_used"):
        return copy_val
    fresh = build_freshness_metadata(
        source=cached_val.get("source", OpenMeteoProvider.name),
        data_type="cached_live",
        observed_at=cached_val.get("observed_at"),
        retrieved_at_utc=cached_val.get("retrieved_at_utc"),
        valid_time=cached_val.get("valid_time"),
        is_live=True,
        is_stale=cached_val.get("is_stale"),
        fallback_used=False,
        status="cached",
        extra={"cached_response": True},
    )
    copy_val.update(fresh)
    copy_val["data_source"] = cached_val.get("data_source", fresh["source"])
    return copy_val


def _get(url: str, params: dict[str, Any]) -> dict[str, Any]:
    """Backward-compatible fetch with caching, live vs cached labeling, and non-fabricated fallback."""
    # Ensure tests patching `weather_service.requests.get` work identically through provider module
    import services.weather_provider as wp
    wp.requests = requests

    cache_key = f"{url}?{json.dumps(params, sort_keys=True)}"
    now = time.time()
    if cache_key in _CACHE:
        cached_time, cached_val = _CACHE[cache_key]
        ttl = FALLBACK_RETRY_TTL if cached_val.get("fallback_used") else CACHE_TTL
        if now - cached_time < ttl:
            return _cached_live_copy(cached_val)

    lat = float(params.get("latitude", 21.25))
    lon = float(params.get("longitude", 81.63))
    past = int(params.get("past_days", 7))
    fc = int(params.get("forecast_days", 8))

    try:
        if "archive" in url:
            model = str(params.get("models", "era5"))
            start = date.fromisoformat(str(params["start_date"]))
            end = date.fromisoformat(str(params["end_date"]))
            data = _PROVIDER.fetch_historical_reanalysis(lat, lon, start, end, model=model)
        else:
            include_hourly = "hourly" in params
            data = _PROVIDER.fetch_point(lat, lon, past_days=past, forecast_days=fc, include_hourly=include_hourly)
        _CACHE[cache_key] = (now, data)
        return data
    except Exception as exc:
        if cache_key in _CACHE and not _CACHE[cache_key][1].get("fallback_used"):
            return _stale_cached_copy(_CACHE[cache_key][1], str(exc))
        fb = _dataset_fallback(lat, lon, past, fc)
        _CACHE[cache_key] = (now, fb)
        return fb


def live_weather(lat: float, lon: float, past_days: int = 7, forecast_days: int = 8, include_hourly: bool = False) -> dict[str, Any]:
    params: dict[str, Any] = {
        "latitude": lat,
        "longitude": lon,
        "timezone": "Asia/Kolkata",
        "forecast_days": forecast_days,
        "past_days": past_days,
        "current": ",".join(OpenMeteoProvider.CURRENT_VARS),
        "daily": ",".join(DAILY_VARS),
    }
    if include_hourly:
        params["hourly"] = ",".join(OpenMeteoProvider.HOURLY_VARS)
    return _get(FORECAST_URL, params)


def live_weather_all_33(
    past_days: int = 7,
    forecast_days: int = 8,
    include_hourly: bool = True,
    force_refresh: bool = False,
) -> dict[str, dict[str, Any]]:
    """
    Fetch all 33 districts efficiently via a single Open-Meteo batch API call with caching
    and genuine per-district fallback (retaining archived dates, never forged today dates).
    """
    import services.weather_provider as wp
    wp.requests = requests

    bkey = f"batch33:p={past_days}:f={forecast_days}:h={include_hourly}"
    now = time.time()
    if not force_refresh and bkey in _BATCH_CACHE:
        cached_time, cached_map = _BATCH_CACHE[bkey]
        any_fb = any(v.get("fallback_used") for v in cached_map.values())
        ttl = FALLBACK_RETRY_TTL if any_fb else CACHE_TTL
        if now - cached_time < ttl:
            return {did: _cached_live_copy(val) for did, val in cached_map.items()}

    try:
        batch_map = _PROVIDER.fetch_all_districts_batch(
            past_days=past_days, forecast_days=forecast_days, include_hourly=include_hourly
        )
        _BATCH_CACHE[bkey] = (now, batch_map)
        return batch_map
    except Exception as exc:
        if bkey in _BATCH_CACHE:
            cached_map = _BATCH_CACHE[bkey][1]
            if not all(v.get("fallback_used") for v in cached_map.values()):
                return {did: _stale_cached_copy(val, str(exc)) for did, val in cached_map.items()}
        fb_map = {d["id"]: _dataset_fallback(d["lat"], d["lon"], past_days, forecast_days) for d in DISTRICTS}
        _BATCH_CACHE[bkey] = (now, fb_map)
        return fb_map


def historical_weather(lat: float, lon: float, start: date, end: date, model: str = "era5") -> dict[str, Any]:
    params = {
        "latitude": lat,
        "longitude": lon,
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "timezone": "Asia/Kolkata",
        "models": model,
        "daily": ",".join([
            "weather_code", "temperature_2m_mean", "temperature_2m_max", "temperature_2m_min",
            "apparent_temperature_mean", "precipitation_sum", "relative_humidity_2m_mean",
            "wind_speed_10m_mean", "wind_speed_10m_max", "wind_gusts_10m_max",
            "surface_pressure_mean", "cloud_cover_mean", "shortwave_radiation_sum",
            "et0_fao_evapotranspiration",
        ]),
    }
    return _get(HISTORICAL_URL, params)


def daily_rows(payload: dict[str, Any], location: dict[str, Any]) -> list[dict[str, Any]]:
    daily = payload.get("daily", {})
    times = daily.get("time", [])
    rows = []
    for i, day in enumerate(times):
        row = {
            "date": day,
            "district_id": location["id"],
            "district": location["name"],
            "latitude": location["lat"],
            "longitude": location["lon"],
        }
        for key, values in daily.items():
            if key == "time":
                continue
            row[key] = values[i] if i < len(values) else None
        rows.append(row)
    return rows
