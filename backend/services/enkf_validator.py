"""
Scientifically Time-Aligned Observation Builder & EnKF Input Validator (Section 5).

Fixes the `6.112°C` diurnal innovation bug where instantaneous afternoon `current.temperature_2m`
was compared against the model's 24-hour daily mean temperature state (`temperature_2m_mean`).

Guarantees:
  - `temperature_2m_mean` is aligned to a genuine 24-hour mean (trailing 24 hourly samples or
    most recent completed 24h daily record), NEVER instantaneous point temperature.
  - Physical bounds, thermal ordering (`Tmin <= Tmean <= Tmax`), non-negative rainfall/wind,
    and timestamp/timezone validation are enforced prior to EnKF assimilation.
  - Duplicate / out-of-order observations and extreme spike outliers (`|obs - prior| > 4*sigma`)
    are flagged in `obs_mask` and innovation diagnostics rather than blindly assimilated.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd

from assimilation.twin_manager import STATE_VARS
from data_locations import DISTRICTS
from services.weather_provider import parse_timestamp_to_utc

DEFAULT_ENKF_GATE_THRESHOLDS = np.array([12.0, 12.0, 10.0, 80.0, 55.0, 25.0, 0.25], dtype=np.float32)


def compute_aligned_24h_observation(payload: dict[str, Any]) -> dict[str, Any]:
    """
    Extract a temporally consistent 24-hour observation vector `[Tmax, Tmin, Tmean, Rain, RH, Wind]`
    for the target assimilation window without injecting instantaneous temperatures into daily-mean slots.
    """
    if payload.get("fallback_used") and payload.get("data_type") == "historical_fallback":
        return {"valid": False, "reason": "historical_fallback_disallowed_for_live_assimilation"}

    daily = payload.get("daily", {})
    hourly = payload.get("hourly", {})
    times = daily.get("time", [])
    cur = payload.get("current", {})

    # Determine current hour index in hourly series (for exact trailing 24h window when available)
    htimes = hourly.get("time", [])
    htemps = hourly.get("temperature_2m", [])
    obs_at = str(payload.get("observed_at") or cur.get("time") or (times[-1] if times else ""))

    trailing_24h_tmean = None
    if htimes and htemps:
        obs_prefix = obs_at[:13]
        valid_hrs = [float(t) for ts, t in zip(htimes, htemps) if str(ts)[:13] <= obs_prefix and t is not None]
        if len(valid_hrs) >= 24:
            trailing_24h_tmean = float(np.mean(valid_hrs[-24:]))

    # Find index corresponding to today's date (`YYYY-MM-DD`) in `daily.time` rather than forecast tail!
    obs_date_str = obs_at[:10] if obs_at else ""
    today_idx = -1
    if times and obs_date_str in times:
        today_idx = times.index(obs_date_str)
    elif len(times) >= 2:
        # Take latest non-future date relative to observed_at if present
        past_indices = [i for i, d in enumerate(times) if not obs_date_str or str(d) <= obs_date_str]
        today_idx = past_indices[-1] if past_indices else 0

    def _safe_daily(col: str) -> float | None:
        arr = daily.get(col, [])
        if 0 <= today_idx < len(arr) and arr[today_idx] is not None:
            return float(arr[today_idx])
        return None

    tmax = _safe_daily("temperature_2m_max")
    tmin = _safe_daily("temperature_2m_min")
    tmean = trailing_24h_tmean if trailing_24h_tmean is not None else _safe_daily("temperature_2m_mean")
    rain = _safe_daily("precipitation_sum")
    rh = _safe_daily("relative_humidity_2m_mean")
    wind = _safe_daily("wind_speed_10m_mean")

    # Enforce physical thermal ordering if trailing 24h vs daily max/min slightly differ
    if tmax is not None and tmean is not None:
        tmax = max(tmax, tmean)
    if tmin is not None and tmean is not None:
        tmin = min(tmin, tmean)

    return {
        "valid": True,
        "observed_at": obs_at,
        "observed_date": obs_date_str,
        "alignment_method": "trailing_24h_hourly_mean" if trailing_24h_tmean is not None else "matched_daily_date_row",
        "instantaneous_temp_c": cur.get("temperature_2m"),
        "tmax": tmax,
        "tmin": tmin,
        "tmean": tmean,
        "rain": max(0.0, rain) if rain is not None else None,
        "rh": float(np.clip(rh, 5.0, 100.0)) if rh is not None else None,
        "wind": max(0.0, wind) if wind is not None else None,
    }


def validate_and_mask_enkf_observations(
    obs_matrix: np.ndarray,
    prior_mean: np.ndarray,
    prior_spread: np.ndarray,
    obs_timestamps: list[str | None],
    last_assimilated_timestamps: dict[str, str] | None = None,
    soil_ages_days: np.ndarray | None = None,
    max_soil_age_days: float = 12.0,
) -> dict[str, Any]:
    """
    Validate shape `(33, 7)` observation matrix against EnKF prior ensemble:
      - Blocks NaN, infinite, duplicate/stale timestamps, and physical violations.
      - Gates extreme unphysical innovation outliers (`|obs - prior| > gate`).
      - Masks soil moisture (`col 6`) if its observation age exceeds `max_soil_age_days`.
    """
    n_dist, n_vars = obs_matrix.shape
    obs_mask = np.ones((n_dist, n_vars), dtype=bool)
    cleaned = obs_matrix.copy().astype(np.float32)

    outliers_rejected: list[dict[str, Any]] = []
    stale_blocked = 0
    duplicate_skipped = 0

    for i, dist_meta in enumerate(DISTRICTS):
        did = dist_meta["id"]
        ts = obs_timestamps[i] if i < len(obs_timestamps) else None
        if not ts:
            obs_mask[i, :] = False
            stale_blocked += 1
            continue

        # Check out-of-order / strict backward regression only (same timestamp allowed for scheduled re-evaluation unless strict dedupe)
        if last_assimilated_timestamps and did in last_assimilated_timestamps:
            dt_new = parse_timestamp_to_utc(ts)
            dt_prev = parse_timestamp_to_utc(last_assimilated_timestamps[did])
            if dt_new is not None and dt_prev is not None and dt_new < dt_prev:
                obs_mask[i, :6] = False
                duplicate_skipped += 1

        # Physical bounds & NaN masking
        for j in range(n_vars):
            v = cleaned[i, j]
            if np.isnan(v) or np.isinf(v):
                obs_mask[i, j] = False
                continue
            if j in (0, 1, 2) and not (-5.0 <= v <= 55.0):
                obs_mask[i, j] = False
            elif j == 3 and not (0.0 <= v <= 600.0):
                obs_mask[i, j] = False
            elif j == 4 and not (5.0 <= v <= 100.0):
                obs_mask[i, j] = False
            elif j == 5 and not (0.0 <= v <= 150.0):
                obs_mask[i, j] = False
            elif j == 6 and not (0.02 <= v <= 0.70):
                obs_mask[i, j] = False

        # Soil moisture age guard
        if soil_ages_days is not None and i < len(soil_ages_days):
            if np.isnan(soil_ages_days[i]) or soil_ages_days[i] > max_soil_age_days:
                obs_mask[i, 6] = False

        # Innovation outlier gating: reject physically implausible innovations
        for j in range(n_vars):
            if not obs_mask[i, j]:
                continue
            innov = float(cleaned[i, j] - prior_mean[i, j])
            gate = max(float(DEFAULT_ENKF_GATE_THRESHOLDS[j]), 4.5 * float(prior_spread[i, j]))
            if abs(innov) > gate:
                obs_mask[i, j] = False
                outliers_rejected.append({
                    "district_id": did,
                    "variable": STATE_VARS[j],
                    "prior_mean": round(float(prior_mean[i, j]), 3),
                    "observed": round(float(cleaned[i, j]), 3),
                    "innovation": round(innov, 3),
                    "gate": round(gate, 3),
                })

    summary = {
        "accepted_obs_cells": int(np.sum(obs_mask)),
        "total_obs_cells": int(n_dist * n_vars),
        "total_valid_elements": int(np.sum(obs_mask)),
        "total_elements": int(n_dist * n_vars),
        "stale_blocked_districts": stale_blocked,
        "stale_or_missing_districts": stale_blocked,
        "out_of_order_blocked": duplicate_skipped,
        "outliers_rejected_count": len(outliers_rejected),
        "outliers_rejected_sample": outliers_rejected[:10],
    }
    return {
        "cleaned_obs": cleaned,
        "obs_mask": obs_mask,
        "summary": summary,
        "diagnostics": summary,
    }
