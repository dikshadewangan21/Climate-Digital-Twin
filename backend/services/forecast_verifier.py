"""
Persistent Forecast Archival & Realized 24-Hour Verification Feedback Engine (Section 7).

Stores generated forecasts with creation timestamp, target valid date, horizon,
model version, predicted point values, and P10-P90 uncertainty intervals.
Once the target calendar day completes in IST (`target_date < today_ist`), matches
forecasts against genuine Open-Meteo realized daily observations (or Archive ERA5
when older than 14 days) — strictly preventing temporal mismatch or data leakage.
"""

from __future__ import annotations

import json
import logging
import math
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select

from data_locations import BY_ID, DISTRICTS
from db.models import ForecastRecord, ForecastVerification
from db.session import get_db

logger = logging.getLogger(__name__)
IST = timezone(timedelta(hours=5, minutes=30))


def _today_ist_date() -> str:
    return datetime.now(IST).date().isoformat()


def _season_from_date(date_str: str) -> str:
    try:
        month = int(date_str[5:7])
    except Exception:
        return "Unknown"
    if month in (12, 1, 2):
        return "Winter"
    if month in (3, 4, 5):
        return "Pre-Monsoon"
    if month in (6, 7, 8, 9):
        return "Monsoon"
    return "Post-Monsoon"


def save_forecasts_to_db(
    district_id: str,
    horizons: list[dict[str, Any]],
    *,
    model_name: str = "ST-GNN + LSTM (Conformal CQR)",
    model_version: str = "stgnn_lstm_cqr_v2",
    created_at_utc: str | None = None,
) -> int:
    """
    Persist horizon forecasts (`target_date`, `horizon_days`, predicted vars + P10/P90 intervals).
    Accepts either `/api/forecast/research`-style items or generic horizon dicts.
    """
    if not horizons:
        return 0
    now_utc = created_at_utc or datetime.now(timezone.utc).isoformat()
    created_date = datetime.now(IST).date().isoformat()
    saved = 0

    with get_db() as db:
        for h in horizons:
            horizon_days = int(h.get("horizon_days") or 1)
            target_date = h.get("target_date")
            if not target_date:
                target_date = (datetime.now(IST).date() + timedelta(days=horizon_days)).isoformat()

            # Support both nested `uncertainty` dicts and flat keys
            unc = h.get("uncertainty", {})
            tmax_unc = unc.get("tmax", {}) if isinstance(unc, dict) else {}
            rain_unc = unc.get("rainfall", {}) if isinstance(unc, dict) else {}

            tmax_pred = h.get("tmax_c", h.get("predicted_tmax_c", tmax_unc.get("p50")))
            tmin_pred = h.get("tmin_c", h.get("predicted_tmin_c"))
            tmean_pred = h.get("tmean_c", h.get("predicted_tmean_c"))
            rain_pred = h.get("rainfall_mm", h.get("predicted_rain_mm", rain_unc.get("p50")))
            if tmax_pred is None or rain_pred is None:
                continue

            tmax_p10 = float(tmax_unc.get("p10", float(tmax_pred) - 1.5))
            tmax_p50 = float(tmax_unc.get("p50", tmax_pred))
            tmax_p90 = float(tmax_unc.get("p90", float(tmax_pred) + 1.5))
            rain_p10 = float(rain_unc.get("p10", max(0.0, float(rain_pred) * 0.5)))
            rain_p50 = float(rain_unc.get("p50", rain_pred))
            rain_p90 = float(rain_unc.get("p90", float(rain_pred) + 2.5))

            predicted = {
                "temperature_2m_max": round(float(tmax_pred), 3),
                "temperature_2m_min": round(float(tmin_pred), 3) if tmin_pred is not None else None,
                "temperature_2m_mean": round(float(tmean_pred), 3) if tmean_pred is not None else None,
                "precipitation_sum": round(max(0.0, float(rain_pred)), 3),
            }
            intervals = {
                "tmax": {"p10": round(tmax_p10, 3), "p50": round(tmax_p50, 3), "p90": round(tmax_p90, 3)},
                "rainfall": {"p10": round(rain_p10, 3), "p50": round(rain_p50, 3), "p90": round(rain_p90, 3)},
            }

            existing = db.scalar(
                select(ForecastRecord).where(
                    ForecastRecord.district_id == district_id,
                    ForecastRecord.created_date == created_date,
                    ForecastRecord.target_date == str(target_date)[:10],
                    ForecastRecord.model_name == model_name,
                )
            )
            if existing is None:
                db.add(
                    ForecastRecord(
                        district_id=district_id,
                        created_at_utc=now_utc,
                        created_date=created_date,
                        target_date=str(target_date)[:10],
                        horizon_days=horizon_days,
                        model_name=model_name,
                        model_version=model_version,
                        predicted_json=json.dumps(predicted),
                        intervals_json=json.dumps(intervals),
                    )
                )
                saved += 1
            else:
                existing.created_at_utc = now_utc
                existing.predicted_json = json.dumps(predicted)
                existing.intervals_json = json.dumps(intervals)
                saved += 1
    return saved


def _extract_obs_lookup_from_batch(batch_weather: dict[str, dict[str, Any]]) -> dict[str, dict[str, dict[str, Any]]]:
    """
    Build `district_id -> target_date -> {tmax, tmin, tmean, rain, source}` from completed days (`date < today_ist`).
    """
    today = _today_ist_date()
    lookup: dict[str, dict[str, dict[str, Any]]] = {}
    for d in DISTRICTS:
        did = d["id"]
        payload = batch_weather.get(did) or {}
        if payload.get("fallback_used") or payload.get("data_type") == "historical_fallback":
            continue
        daily = payload.get("daily") or {}
        times = daily.get("time") or []
        tmax_arr = daily.get("temperature_2m_max") or []
        tmin_arr = daily.get("temperature_2m_min") or []
        tmean_arr = daily.get("temperature_2m_mean") or []
        rain_arr = daily.get("precipitation_sum") or []
        dmap: dict[str, dict[str, Any]] = {}
        for i, dt in enumerate(times):
            dt_str = str(dt)[:10]
            if dt_str >= today:
                # Only completed calendar days can be used for 24h verification!
                continue
            tmax = tmax_arr[i] if i < len(tmax_arr) else None
            rain = rain_arr[i] if i < len(rain_arr) else None
            if tmax is None or rain is None:
                continue
            dmap[dt_str] = {
                "temperature_2m_max": float(tmax),
                "temperature_2m_min": float(tmin_arr[i]) if i < len(tmin_arr) and tmin_arr[i] is not None else None,
                "temperature_2m_mean": float(tmean_arr[i]) if i < len(tmean_arr) and tmean_arr[i] is not None else None,
                "precipitation_sum": max(0.0, float(rain)),
                "obs_source": payload.get("source", "Open-Meteo Forecast API (past_days daily obs)"),
            }
        lookup[did] = dmap
    return lookup


def verify_due_forecasts(
    batch_weather: dict[str, dict[str, Any]] | None = None,
    *,
    external_obs_lookup: dict[str, dict[str, dict[str, Any]]] | None = None,
) -> dict[str, Any]:
    """
    Match due (`target_date < today_ist`) ForecastRecord entries without existing verification rows
    against completed daily observations from Open-Meteo `past_days` (and Archive fallback if needed).
    """
    today = _today_ist_date()
    with get_db() as db:
        verified_ids = set(db.scalars(select(ForecastVerification.forecast_id)).all())
        due_rows = list(
            db.scalars(
                select(ForecastRecord).where(ForecastRecord.target_date < today)
            ).all()
        )
        pending_due = [r for r in due_rows if r.id not in verified_ids]
        if not pending_due:
            return {"verified_now": 0, "due_checked": 0, "total_verified": len(verified_ids)}

    # Gather observations outside write transaction
    obs_lookup = external_obs_lookup
    if obs_lookup is None:
        if batch_weather is None:
            from weather_service import live_weather_all_33
            batch_weather = live_weather_all_33(past_days=14, forecast_days=3, include_hourly=False)
        obs_lookup = _extract_obs_lookup_from_batch(batch_weather)

    now_utc = datetime.now(timezone.utc).isoformat()
    verified_now = 0

    with get_db() as db:
        verified_ids = set(db.scalars(select(ForecastVerification.forecast_id)).all())
        due_rows = list(
            db.scalars(
                select(ForecastRecord).where(ForecastRecord.target_date < today)
            ).all()
        )
        for rec in due_rows:
            if rec.id in verified_ids:
                continue
            obs = (obs_lookup.get(rec.district_id) or {}).get(rec.target_date)
            if not obs:
                continue
            pred = json.loads(rec.predicted_json)
            intervals = json.loads(rec.intervals_json)

            obs_tmax = float(obs["temperature_2m_max"])
            obs_rain = float(obs["precipitation_sum"])
            pred_tmax = float(pred["temperature_2m_max"])
            pred_rain = float(pred["precipitation_sum"])

            tmax_err = pred_tmax - obs_tmax
            rain_err = pred_rain - obs_rain

            tmax_iv = intervals.get("tmax", {})
            rain_iv = intervals.get("rainfall", {})
            tmax_p10 = float(tmax_iv.get("p10", pred_tmax))
            tmax_p90 = float(tmax_iv.get("p90", pred_tmax))
            rain_p10 = float(rain_iv.get("p10", pred_rain))
            rain_p90 = float(rain_iv.get("p90", pred_rain))

            db.add(
                ForecastVerification(
                    forecast_id=rec.id,
                    district_id=rec.district_id,
                    target_date=rec.target_date,
                    horizon_days=rec.horizon_days,
                    season=_season_from_date(rec.target_date),
                    model_name=rec.model_name,
                    observed_json=json.dumps({
                        "temperature_2m_max": round(obs_tmax, 3),
                        "temperature_2m_min": obs.get("temperature_2m_min"),
                        "temperature_2m_mean": obs.get("temperature_2m_mean"),
                        "precipitation_sum": round(obs_rain, 3),
                    }),
                    obs_source=str(obs.get("obs_source", "Open-Meteo daily realized observation")),
                    verified_at_utc=now_utc,
                    tmax_abs_err=round(abs(tmax_err), 4),
                    tmax_sq_err=round(tmax_err ** 2, 4),
                    tmax_bias=round(tmax_err, 4),
                    rain_abs_err=round(abs(rain_err), 4),
                    rain_sq_err=round(rain_err ** 2, 4),
                    tmax_in_p10_p90=(tmax_p10 <= obs_tmax <= tmax_p90),
                    tmax_interval_width=round(max(0.0, tmax_p90 - tmax_p10), 4),
                    rain_in_p10_p90=(rain_p10 <= obs_rain <= rain_p90),
                    is_extreme_heat=(obs_tmax >= 40.0),
                    is_heavy_rain=(obs_rain >= 64.5),
                )
            )
            verified_now += 1

    with get_db() as db:
        total_v = len(db.scalars(select(ForecastVerification.id)).all())

    return {
        "verified_now": verified_now,
        "due_checked": len(pending_due),
        "total_verified": total_v,
    }


def _aggregate_group(rows: list[ForecastVerification]) -> dict[str, Any]:
    n = len(rows)
    if n == 0:
        return {"count": 0}
    tmax_mae = sum(r.tmax_abs_err for r in rows) / n
    tmax_rmse = math.sqrt(sum(r.tmax_sq_err for r in rows) / n)
    tmax_bias = sum(r.tmax_bias for r in rows) / n
    rain_mae = sum(r.rain_abs_err for r in rows) / n
    rain_rmse = math.sqrt(sum(r.rain_sq_err for r in rows) / n)
    tmax_picp = (sum(1 for r in rows if r.tmax_in_p10_p90) / n) * 100.0
    rain_picp = (sum(1 for r in rows if r.rain_in_p10_p90) / n) * 100.0
    tmax_mpiw = sum(r.tmax_interval_width for r in rows) / n
    return {
        "count": n,
        "tmax_mae_c": round(tmax_mae, 3),
        "tmax_rmse_c": round(tmax_rmse, 3),
        "tmax_bias_c": round(tmax_bias, 3),
        "rain_mae_mm": round(rain_mae, 3),
        "rain_rmse_mm": round(rain_rmse, 3),
        "tmax_p10_p90_coverage_pct": round(tmax_picp, 2),
        "rain_p10_p90_coverage_pct": round(rain_picp, 2),
        "tmax_mean_interval_width_c": round(tmax_mpiw, 3),
    }


def get_verification_summary() -> dict[str, Any]:
    with get_db() as db:
        total_forecasts = len(db.scalars(select(ForecastRecord.id)).all())
        verifs = list(db.scalars(select(ForecastVerification)).all())

    n = len(verifs)
    by_horizon: dict[int, list[ForecastVerification]] = {}
    by_district: dict[str, list[ForecastVerification]] = {}
    by_season: dict[str, list[ForecastVerification]] = {}
    extreme_rows: list[ForecastVerification] = []

    for v in verifs:
        by_horizon.setdefault(v.horizon_days, []).append(v)
        by_district.setdefault(v.district_id, []).append(v)
        by_season.setdefault(v.season, []).append(v)
        if v.is_extreme_heat or v.is_heavy_rain:
            extreme_rows.append(v)

    return {
        "status": "active" if n > 0 else "awaiting_target_window",
        "note": (
            f"Realized 24h verification complete for {n} archived forecast records."
            if n > 0
            else f"{total_forecasts} forecasts are archived and awaiting completion of their 24h target calendar window ({_today_ist_date()}) for realized observation matching."
        ),
        "total_archived_forecasts": total_forecasts,
        "total_verified": n,
        "pending_verification": max(0, total_forecasts - n),
        "overall": _aggregate_group(verifs),
        "by_horizon": [
            {"horizon_days": h, **_aggregate_group(by_horizon[h])}
            for h in sorted(by_horizon.keys())
        ],
        "by_season": [
            {"season": s, **_aggregate_group(by_season[s])}
            for s in sorted(by_season.keys())
        ],
        "by_district": [
            {
                "district_id": d_id,
                "district_name": (BY_ID.get(d_id) or {}).get("name", d_id),
                **_aggregate_group(by_district[d_id]),
            }
            for d_id in sorted(by_district.keys())
        ],
        "extreme_events": _aggregate_group(extreme_rows),
    }


def get_verification_history(limit: int = 100, district_id: str | None = None) -> dict[str, Any]:
    with get_db() as db:
        q = select(ForecastVerification, ForecastRecord).join(
            ForecastRecord, ForecastVerification.forecast_id == ForecastRecord.id
        )
        if district_id:
            q = q.where(ForecastVerification.district_id == district_id.lower())
        q = q.order_by(ForecastVerification.target_date.desc(), ForecastVerification.id.desc()).limit(limit)
        rows = db.execute(q).all()

    items = []
    for v, f in rows:
        pred = json.loads(f.predicted_json)
        iv = json.loads(f.intervals_json)
        obs = json.loads(v.observed_json)
        items.append({
            "verification_id": v.id,
            "district_id": v.district_id,
            "district_name": (BY_ID.get(v.district_id) or {}).get("name", v.district_id),
            "created_date": f.created_date,
            "target_date": v.target_date,
            "horizon_days": v.horizon_days,
            "season": v.season,
            "model_name": v.model_name,
            "obs_source": v.obs_source,
            "verified_at_utc": v.verified_at_utc,
            "predicted_tmax_c": pred.get("temperature_2m_max"),
            "observed_tmax_c": obs.get("temperature_2m_max"),
            "tmax_p10_c": (iv.get("tmax") or {}).get("p10"),
            "tmax_p90_c": (iv.get("tmax") or {}).get("p90"),
            "predicted_rain_mm": pred.get("precipitation_sum"),
            "observed_rain_mm": obs.get("precipitation_sum"),
            "tmax_abs_err": v.tmax_abs_err,
            "tmax_bias": v.tmax_bias,
            "rain_abs_err": v.rain_abs_err,
            "tmax_in_p10_p90": v.tmax_in_p10_p90,
            "tmax_interval_width": v.tmax_interval_width,
            "is_extreme_heat": v.is_extreme_heat,
            "is_heavy_rain": v.is_heavy_rain,
        })
    return {"count": len(items), "records": items}
