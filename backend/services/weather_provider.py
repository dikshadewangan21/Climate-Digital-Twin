"""
Weather & Climate Provider Abstraction Layer (Open-Meteo Live, Batch 33-District, & Archive).

Implements:
  - Abstract `WeatherProvider` base class for extensible multi-provider integration
  - `OpenMeteoProvider` with batch coordinate support, exponential backoff, timeouts, and structured logging
  - Standardized freshness contract (`source`, `data_type`, `observed_at`, `retrieved_at_utc`,
    `valid_time`, `is_live`, `is_stale`, `fallback_used`, `data_age_minutes`, `status`)
  - Provider health persistence to `provider_health_events` SQLite table
"""

from __future__ import annotations

import logging
import os
import time
from abc import ABC, abstractmethod
from datetime import date, datetime, timedelta, timezone
from typing import Any

import requests

from data_locations import DISTRICTS

logger = logging.getLogger("climatetwin.provider")

IST_OFFSET = timezone(timedelta(hours=5, minutes=30))
STALE_LIVE_AGE_MINUTES = float(os.getenv("LIVE_STALE_MINUTES", "90.0"))
CACHE_TTL_SECONDS = float(os.getenv("WEATHER_CACHE_TTL_SECONDS", "300.0"))


def parse_timestamp_to_utc(ts_str: str | None) -> datetime | None:
    if not ts_str:
        return None
    s = str(ts_str).strip()
    try:
        if len(s) == 10:  # YYYY-MM-DD
            dt = datetime.fromisoformat(f"{s}T12:00:00").replace(tzinfo=IST_OFFSET)
            return dt.astimezone(timezone.utc)
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=IST_OFFSET)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None


def compute_age_minutes(observed_at: str | None, now_utc: datetime | None = None) -> float | None:
    dt = parse_timestamp_to_utc(observed_at)
    if dt is None:
        return None
    ref = now_utc or datetime.now(timezone.utc)
    return round(max(0.0, (ref - dt).total_seconds() / 60.0), 1)


def _infer_spatial_resolution(source: str, data_type: str) -> str:
    s = f"{source} {data_type}".lower()
    if "st-gnn" in s or "lstm" in s or "cqr" in s:
        return "33-district regional graph (~35 km district centroids)"
    if "era5-land" in s or "soil" in s:
        return "~9 km (0.1° ERA5-Land / IFS topsoil grid)"
    if "era5" in s or "historical_reanalysis" in s or "archive" in s:
        return "~28 km (0.25° ERA5 / Open-Meteo Archive)"
    if "modis" in s or "ndvi" in s or "vci" in s:
        return "250m–1 km MODIS / 33-district zonal mean"
    if "copernicus" in s or "dem" in s:
        return "90m Copernicus GLO-90 DEM"
    if "open-meteo" in s or "live" in s or "forecast" in s:
        return "~9–11 km (0.1° Open-Meteo / ECMWF IFS)"
    if "cgwb" in s or "cwc" in s or "cgwrd" in s:
        return "Basin & district hydrological benchmark"
    return "District centroid / regional grid"


def _compute_reliability_grade(
    *,
    data_type: str,
    is_live: bool,
    is_stale: bool,
    fallback_used: bool,
    missing_pct: float,
    status: str,
) -> str:
    dt = data_type.lower()
    st = status.lower()
    if dt in ("unavailable", "simulated") or st == "unavailable" or missing_pct >= 50.0:
        return "D"
    if is_live and not is_stale and not fallback_used and missing_pct <= 2.0:
        return "A"
    if (dt in ("forecast", "historical_observation", "historical_reanalysis", "periodic_reanalysis", "cached") or not fallback_used) and missing_pct <= 10.0 and not is_stale:
        return "B"
    if fallback_used or is_stale or missing_pct <= 25.0:
        return "C"
    return "D"


def build_freshness_metadata(
    *,
    source: str,
    data_type: str,
    observed_at: str | None,
    retrieved_at_utc: str | None,
    valid_time: str | None,
    is_live: bool,
    fallback_used: bool = False,
    status: str | None = None,
    is_stale: bool | None = None,
    spatial_resolution: str | None = None,
    missing_pct: float | None = None,
    reliability_grade: str | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    age_min = compute_age_minutes(observed_at)
    computed_stale = (
        is_stale
        if is_stale is not None
        else (fallback_used or (age_min is not None and age_min > STALE_LIVE_AGE_MINUTES and is_live))
    )
    resolved_status = status or (
        "fallback_historical" if fallback_used else
        "stale" if computed_stale else
        "live" if is_live else
        data_type
    )
    effective_live = bool(is_live and not fallback_used and not computed_stale)
    resolved_missing_pct = round(max(0.0, min(100.0, float(missing_pct if missing_pct is not None else (0.0 if resolved_status != "unavailable" else 100.0)))), 2)
    resolved_res = spatial_resolution or _infer_spatial_resolution(source, data_type)
    resolved_last_updated = retrieved_at_utc or observed_at or datetime.now(timezone.utc).isoformat()
    resolved_grade = reliability_grade or _compute_reliability_grade(
        data_type=data_type,
        is_live=effective_live,
        is_stale=bool(computed_stale),
        fallback_used=bool(fallback_used),
        missing_pct=resolved_missing_pct,
        status=resolved_status,
    )
    meta = {
        "source": source,
        "data_type": data_type,
        "observed_at": observed_at,
        "retrieved_at_utc": retrieved_at_utc,
        "valid_time": valid_time,
        "is_live": effective_live,
        "is_stale": bool(computed_stale),
        "fallback_used": bool(fallback_used),
        "data_age_minutes": age_min,
        "status": resolved_status,
        "spatial_resolution": resolved_res,
        "last_updated": resolved_last_updated,
        "missing_pct": resolved_missing_pct,
        "reliability_grade": resolved_grade,
    }
    if extra:
        meta.update(extra)
    return meta


def record_provider_health(
    provider_name: str,
    status: str,
    latency_ms: float | None = None,
    http_status: int | None = None,
    sample_observed_at: str | None = None,
    error_message: str | None = None,
) -> None:
    """Persist provider health telemetry safely without breaking request paths."""
    try:
        from db.models import ProviderHealthEvent
        from db.session import get_db

        with get_db() as db:
            db.add(ProviderHealthEvent(
                provider_name=provider_name,
                checked_at_utc=datetime.now(timezone.utc).isoformat(),
                status=status,
                latency_ms=round(latency_ms, 2) if latency_ms is not None else None,
                http_status=http_status,
                sample_observed_at=sample_observed_at,
                error_message=error_message[:500] if error_message else None,
            ))
    except Exception as exc:
        logger.debug("Provider health DB logging skipped: %s", exc)


class WeatherProvider(ABC):
    name: str

    @abstractmethod
    def fetch_point_weather(
        self,
        lat: float,
        lon: float,
        past_days: int = 7,
        forecast_days: int = 8,
    ) -> dict[str, Any]:
        ...

    @abstractmethod
    def fetch_all_districts_batch(
        self,
        past_days: int = 7,
        forecast_days: int = 8,
    ) -> dict[str, dict[str, Any]]:
        ...

    @abstractmethod
    def fetch_historical_reanalysis(
        self,
        lat: float,
        lon: float,
        start: date,
        end: date,
        model: str = "era5",
    ) -> dict[str, Any]:
        ...


class OpenMeteoProvider(WeatherProvider):
    """Concrete WeatherProvider backed by Open-Meteo Forecast & Archive APIs."""

    name = "Open-Meteo Forecast API (api.open-meteo.com)"

    DAILY_VARS = [
        "weather_code",
        "temperature_2m_mean",
        "temperature_2m_max",
        "temperature_2m_min",
        "apparent_temperature_mean",
        "precipitation_sum",
        "precipitation_probability_max",
        "relative_humidity_2m_mean",
        "wind_speed_10m_mean",
        "wind_speed_10m_max",
        "wind_gusts_10m_max",
        "surface_pressure_mean",
        "cloud_cover_mean",
        "shortwave_radiation_sum",
        "et0_fao_evapotranspiration",
    ]

    CURRENT_VARS = [
        "temperature_2m",
        "relative_humidity_2m",
        "apparent_temperature",
        "precipitation",
        "rain",
        "cloud_cover",
        "pressure_msl",
        "wind_speed_10m",
        "wind_direction_10m",
        "wind_gusts_10m",
    ]

    HOURLY_VARS = [
        "temperature_2m",
        "soil_moisture_0_to_1cm",
        "soil_moisture_1_to_3cm",
        "soil_moisture_3_to_9cm",
    ]

    def __init__(self, timeout: float = 15.0, max_retries: int = 3):
        self.forecast_url = os.getenv("OPEN_METEO_FORECAST_URL", "https://api.open-meteo.com/v1/forecast")
        self.archive_url = os.getenv("OPEN_METEO_ARCHIVE_URL", "https://archive-api.open-meteo.com/v1/archive")
        self.timeout = timeout
        self.max_retries = max_retries

    def _request_json(self, url: str, params: dict[str, Any], provider_label: str) -> tuple[Any, float]:
        last_exc: Exception | None = None
        last_http: int | None = None
        for attempt in range(self.max_retries):
            t0 = time.perf_counter()
            try:
                resp = requests.get(url, params=params, timeout=self.timeout)
                latency_ms = (time.perf_counter() - t0) * 1000.0
                last_http = resp.status_code
                if resp.status_code == 429 and attempt < self.max_retries - 1:
                    time.sleep(1.0 * (2 ** attempt))
                    continue
                resp.raise_for_status()
                payload = resp.json()
                sample_obs = None
                if isinstance(payload, list) and payload:
                    sample_obs = payload[0].get("current", {}).get("time") or (payload[0].get("daily", {}).get("time") or [None])[-1]
                elif isinstance(payload, dict):
                    sample_obs = payload.get("current", {}).get("time") or (payload.get("daily", {}).get("time") or [None])[-1]
                record_provider_health(provider_label, "healthy", latency_ms=latency_ms, http_status=resp.status_code, sample_observed_at=sample_obs)
                return payload, latency_ms
            except Exception as exc:
                latency_ms = (time.perf_counter() - t0) * 1000.0
                last_exc = exc
                logger.warning("%s request attempt %d failed: %s", provider_label, attempt + 1, exc)
                if attempt < self.max_retries - 1:
                    time.sleep(0.75 * (2 ** attempt))
        record_provider_health(
            provider_label,
            "unavailable",
            http_status=last_http,
            error_message=str(last_exc) if last_exc else "Unknown provider error",
        )
        assert last_exc is not None
        raise last_exc

    def fetch_point_weather(
        self,
        lat: float,
        lon: float,
        past_days: int = 7,
        forecast_days: int = 8,
        include_hourly: bool = False,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {
            "latitude": lat,
            "longitude": lon,
            "timezone": "Asia/Kolkata",
            "forecast_days": forecast_days,
            "past_days": past_days,
            "current": ",".join(self.CURRENT_VARS),
            "daily": ",".join(self.DAILY_VARS),
        }
        if include_hourly:
            params["hourly"] = ",".join(self.HOURLY_VARS)
        data, latency_ms = self._request_json(self.forecast_url, params, self.name)
        retrieved = datetime.now(timezone.utc).isoformat()
        obs_at = data.get("current", {}).get("time") or (data.get("daily", {}).get("time") or [None])[-1]
        daily_times = data.get("daily", {}).get("time") or []
        valid_time = obs_at or (daily_times[-1] if daily_times else None)
        fresh = build_freshness_metadata(
            source=self.name,
            data_type="live_observation",
            observed_at=obs_at,
            retrieved_at_utc=retrieved,
            valid_time=valid_time,
            is_live=True,
            fallback_used=False,
            extra={"provider_latency_ms": round(latency_ms, 1)},
        )
        data.update(fresh)
        data["data_source"] = fresh["source"]
        return data

    fetch_point = fetch_point_weather

    def fetch_all_districts_batch(
        self,
        past_days: int = 7,
        forecast_days: int = 8,
        include_hourly: bool = True,
    ) -> dict[str, dict[str, Any]]:
        """Fetch current, hourly, and daily data for all 33 Chhattisgarh districts in 1 batch call."""
        lats = ",".join(str(d["lat"]) for d in DISTRICTS)
        lons = ",".join(str(d["lon"]) for d in DISTRICTS)
        params: dict[str, Any] = {
            "latitude": lats,
            "longitude": lons,
            "timezone": "Asia/Kolkata",
            "forecast_days": forecast_days,
            "past_days": past_days,
            "current": ",".join(self.CURRENT_VARS),
            "daily": ",".join(self.DAILY_VARS),
        }
        if include_hourly:
            params["hourly"] = ",".join(self.HOURLY_VARS)

        raw_list, latency_ms = self._request_json(self.forecast_url, params, f"{self.name} (Batch-33)")
        if isinstance(raw_list, dict):
            raw_list = [raw_list]
        if len(raw_list) != len(DISTRICTS):
            raise RuntimeError(f"Expected 33 district payloads from Open-Meteo batch API, got {len(raw_list)}")

        retrieved = datetime.now(timezone.utc).isoformat()
        results: dict[str, dict[str, Any]] = {}
        for dist_meta, item in zip(DISTRICTS, raw_list):
            obs_at = item.get("current", {}).get("time") or (item.get("daily", {}).get("time") or [None])[-1]
            fresh = build_freshness_metadata(
                source=self.name,
                data_type="live_observation",
                observed_at=obs_at,
                retrieved_at_utc=retrieved,
                valid_time=obs_at,
                is_live=True,
                fallback_used=False,
                extra={"provider_latency_ms": round(latency_ms, 1), "batch_mode": True},
            )
            item.update(fresh)
            item["data_source"] = fresh["source"]
            results[dist_meta["id"]] = item
        return results

    def fetch_historical_reanalysis(
        self,
        lat: float,
        lon: float,
        start: date,
        end: date,
        model: str = "era5",
    ) -> dict[str, Any]:
        is_land = model == "era5_land"
        src_name = (
            "Open-Meteo ERA5-Land Historical Reanalysis (archive-api.open-meteo.com, models=era5_land)"
            if is_land else
            "Open-Meteo ERA5 Historical Reanalysis (archive-api.open-meteo.com, models=era5)"
        )
        daily_cols = (
            ["soil_moisture_0_to_7cm_mean", "soil_moisture_7_to_28cm_mean", "soil_temperature_0_to_7cm_mean"]
            if is_land else
            [
                "weather_code", "temperature_2m_mean", "temperature_2m_max", "temperature_2m_min",
                "apparent_temperature_mean", "precipitation_sum", "relative_humidity_2m_mean",
                "wind_speed_10m_mean", "wind_speed_10m_max", "wind_gusts_10m_max",
                "surface_pressure_mean", "cloud_cover_mean", "shortwave_radiation_sum",
                "et0_fao_evapotranspiration",
            ]
        )
        params = {
            "latitude": lat,
            "longitude": lon,
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "timezone": "Asia/Kolkata",
            "models": model,
            "daily": ",".join(daily_cols),
        }
        data, latency_ms = self._request_json(self.archive_url, params, src_name)
        retrieved = datetime.now(timezone.utc).isoformat()
        times = data.get("daily", {}).get("time") or []
        obs_at = times[-1] if times else end.isoformat()
        fresh = build_freshness_metadata(
            source=src_name,
            data_type="historical_reanalysis",
            observed_at=obs_at,
            retrieved_at_utc=retrieved,
            valid_time=obs_at,
            is_live=False,
            is_stale=False,
            fallback_used=False,
            status="historical_reanalysis",
            extra={"provider_latency_ms": round(latency_ms, 1), "reanalysis_model": model},
        )
        data.update(fresh)
        data["data_source"] = src_name
        return data
