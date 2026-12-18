"""
3D Climate Digital Twin API Router (`GET /api/twin3d/geojson`, `/api/twin3d/state`, `/api/twin3d/district/{id}`).

Serves:
  - Authentic 33-district GeoJSON boundaries & Copernicus DEM GLO-90 elevation terrain mesh
  - 9 selectable climate & risk layers across all 33 Chhattisgarh districts:
      1. temperature (°C)
      2. rainfall (mm)
      3. humidity (%)
      4. soil_moisture (m³/m³)
      5. heat_stress (°C apparent heat index)
      6. compound_risk (0–100 compound heat-drought score)
      7. ai_predicted_temp (°C ST-GNN+LSTM P50)
      8. ai_predicted_rain (mm ST-GNN+LSTM P50)
      9. uncertainty (°C Conformal CQR P90-P10 width)
  - Interactive timeline across realized past 7 days, live observation, and +1/+3/+5/+7d AI forecasts
  - Explicit per-layer & per-district data provenance (never masks unavailable or historical data as live)
"""

from __future__ import annotations

import json
import math
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Query

from api.research import (
    _build_latest_33_window,
    _get_risk_engine,
    _load_fused_df,
    _load_research_models,
    _run_stgnn_quantiles,
)
from data.district_graph import DEFAULT_ELEVATIONS_M, PHYSIOGRAPHIC_ZONE
from data_locations import BY_ID, DISTRICTS
from nexus.compound_nexus_risk import compute_compound_nexus_risk
from nexus.industrial_vulnerability import VERIFIED_FACILITIES
from services.soil_moisture_service import get_latest_soil_moisture_map
from services.sync_scheduler import load_persisted_twin_state
from services.weather_provider import build_freshness_metadata
from training.chronological_pipeline import PRECIP_TARGET_IDX, TARGETS
from weather_service import live_weather_all_33

router = APIRouter(tags=["3D Climate Digital Twin"])

BACKEND_DIR = Path(__file__).resolve().parents[1]
GEOJSON_33_PATH = BACKEND_DIR / "data" / "chhattisgarh_districts_33.geojson"
DEM_PATH = BACKEND_DIR / "data" / "chhattisgarh_terrain_dem.json"
IST = timezone(timedelta(hours=5, minutes=30))

ZONE_LABELS = {1: "Northern Hills", 2: "Central Mahanadi Plains", 3: "Bastar Plateau"}

LAYERS_CATALOG: dict[str, dict[str, Any]] = {
    "temperature": {
        "id": "temperature",
        "label": "Surface Temperature",
        "unit": "°C",
        "domain": [14.0, 44.0],
        "colors": ["#1e3a8a", "#0284c7", "#10b981", "#f59e0b", "#dc2626"],
        "description": "2m ambient air temperature (live Open-Meteo or historical timeline observation).",
    },
    "rainfall": {
        "id": "rainfall",
        "label": "Daily Precipitation",
        "unit": "mm",
        "domain": [0.0, 50.0],
        "colors": ["#1e293b", "#0ea5e9", "#2563eb", "#6366f1", "#a855f7"],
        "description": "Observed or forecast daily precipitation accumulation.",
    },
    "humidity": {
        "id": "humidity",
        "label": "Relative Humidity",
        "unit": "%",
        "domain": [20.0, 98.0],
        "colors": ["#b45309", "#f59e0b", "#14b8a6", "#0284c7", "#1d4ed8"],
        "description": "2m atmospheric relative humidity percentage.",
    },
    "soil_moisture": {
        "id": "soil_moisture",
        "label": "Topsoil Moisture (0–7 cm)",
        "unit": "m³/m³",
        "domain": [0.08, 0.45],
        "colors": ["#92400e", "#d97706", "#84cc16", "#10b981", "#0284c7"],
        "description": "Volumetric root-zone/topsoil moisture from persisted ERA5-Land or NWP IFS.",
    },
    "heat_stress": {
        "id": "heat_stress",
        "label": "Heat Index & Heat Stress",
        "unit": "°C HI",
        "domain": [18.0, 48.0],
        "colors": ["#0f766e", "#84cc16", "#eab308", "#f97316", "#b91c1c"],
        "description": "Steadman/Rothfusz apparent heat index combining temperature and relative humidity.",
    },
    "compound_risk": {
        "id": "compound_risk",
        "label": "Compound Heat–Drought Risk",
        "unit": "score /100",
        "domain": [10.0, 80.0],
        "colors": ["#047857", "#65a30d", "#eab308", "#ea580c", "#dc2626"],
        "description": "Joint Noisy-OR heat-drought + multi-sector compound vulnerability index.",
    },
    "ai_predicted_temp": {
        "id": "ai_predicted_temp",
        "label": "AI Predicted Tmax (P50)",
        "unit": "°C",
        "domain": [18.0, 44.0],
        "colors": ["#1e3a8a", "#0891b2", "#22c55e", "#f59e0b", "#ef4444"],
        "description": "ST-GNN + LSTM median forecast maximum temperature across 1–7d horizons.",
    },
    "ai_predicted_rain": {
        "id": "ai_predicted_rain",
        "label": "AI Predicted Rainfall (P50)",
        "unit": "mm",
        "domain": [0.0, 30.0],
        "colors": ["#1e293b", "#38bdf8", "#3b82f6", "#7c3aed", "#c026d3"],
        "description": "ST-GNN + LSTM median forecast daily rainfall accumulation.",
    },
    "uncertainty": {
        "id": "uncertainty",
        "label": "CQR Uncertainty Width (P90−P10)",
        "unit": "°C width",
        "domain": [1.5, 9.0],
        "colors": ["#0d9488", "#0284c7", "#8b5cf6", "#ec4899", "#f43f5e"],
        "description": "Conformal Quantile Regression calibrated 80% prediction interval width on Tmax.",
    },
}


def _compute_heat_index_c(temp_c: float | None, rh_pct: float | None) -> float | None:
    if temp_c is None or rh_pct is None:
        return None
    t_f = temp_c * 9.0 / 5.0 + 32.0
    rh = max(0.0, min(100.0, float(rh_pct)))
    if t_f < 80.0:
        hi_f = 0.5 * (t_f + 61.0 + (t_f - 68.0) * 1.2 + rh * 0.094)
    else:
        hi_f = (
            -42.379
            + 2.04901523 * t_f
            + 10.14333127 * rh
            - 0.22475541 * t_f * rh
            - 0.00683783 * (t_f ** 2)
            - 0.05481717 * (rh ** 2)
            + 0.00122874 * (t_f ** 2) * rh
            + 0.00085282 * t_f * (rh ** 2)
            - 0.00000199 * (t_f ** 2) * (rh ** 2)
        )
    return round((hi_f - 32.0) * 5.0 / 9.0, 2)


@lru_cache(maxsize=1)
def _load_static_geo_dem() -> tuple[dict[str, Any], dict[str, Any]]:
    geo = json.loads(GEOJSON_33_PATH.read_text(encoding="utf-8")) if GEOJSON_33_PATH.exists() else {"type": "FeatureCollection", "features": []}
    dem = json.loads(DEM_PATH.read_text(encoding="utf-8")) if DEM_PATH.exists() else {"district_elevations_m": DEFAULT_ELEVATIONS_M, "terrain_mesh_geojson": {"type": "FeatureCollection", "features": []}}
    return geo, dem


@router.get("/api/twin3d/geojson")
def get_twin3d_geojson():
    """Return 33 Chhattisgarh district boundary polygons, Copernicus DEM GLO-90 terrain mesh, and verified industrial markers."""
    geo, dem = _load_static_geo_dem()
    fac_elevs = dem.get("facility_elevations_m", {})
    fac_features = []
    for f in VERIFIED_FACILITIES:
        fid = f["facility_id"]
        fac_features.append({
            "type": "Feature",
            "properties": {
                "facility_id": fid,
                "name": f["name"],
                "district_id": f["district_id"],
                "district_name": f["district_name"],
                "category": f["category"],
                "category_label": f["category_label"],
                "installed_capacity": f["installed_capacity"],
                "capacity_unit": f["capacity_unit"],
                "elevation_m": float(fac_elevs.get(fid, DEFAULT_ELEVATIONS_M.get(f["district_id"], 300.0))),
                "provenance_source": f["provenance_source"],
                "status_date": f["status_date"],
            },
            "geometry": {
                "type": "Point",
                "coordinates": [float(f["lon"]), float(f["lat"])],
            },
        })

    return {
        "districts_geojson": geo,
        "terrain_mesh_geojson": dem.get("terrain_mesh_geojson"),
        "facilities_geojson": {"type": "FeatureCollection", "features": fac_features},
        "metadata": {
            "districts_metadata": geo.get("metadata", {}),
            "dem_metadata": dem.get("metadata", {}),
        },
    }


@router.get("/api/twin3d/state")
def get_twin3d_state(
    mode: str = Query("live", pattern="^(live|history|forecast)$"),
    history_date: Optional[str] = Query(None),
    horizon: int = Query(1, ge=1, le=7),
):
    """
    Unified 33-district 3D Digital Twin state across live observations, recent historical timeline,
    or ST-GNN+LSTM + CQR forecast horizons (+1/+3/+5/+7d), returning all 9 climate layers + provenance.
    """
    _, dem = _load_static_geo_dem()
    dist_elevs = dem.get("district_elevations_m", DEFAULT_ELEVATIONS_M)

    # 1. Batch weather across all 33 districts (single Open-Meteo HTTP call, 15m TTL cache)
    batch_weather = live_weather_all_33(past_days=7, forecast_days=8, include_hourly=True)
    soil_map = get_latest_soil_moisture_map()
    persisted_twin = load_persisted_twin_state()
    persisted_by_id = {d["district_id"]: d for d in (persisted_twin or {}).get("districts", [])}

    # 2. Compound risk baseline (cached) + ST-GNN+LSTM multi-horizon forecast tensor
    try:
        compound_payload = compute_compound_nexus_risk()
        compound_by_id = {r["district_id"]: r for r in compound_payload.get("districts", [])}
        compound_meta = compound_payload.get("data_freshness", {})
    except Exception:
        compound_by_id = {}
        compound_meta = {}

    bundle = _load_research_models()
    X_raw_33, _, district_ids, live_meta_33 = _build_latest_33_window(use_live_overlay=True)
    q_cal = _run_stgnn_quantiles(bundle, X_raw_33)  # (33, 4 horizons, 7 targets, 3 quantiles)

    horizon_map = {1: 0, 2: 0, 3: 1, 4: 1, 5: 2, 6: 3, 7: 3}
    h_idx = horizon_map.get(int(horizon), 0)
    snap_horizon = [1, 3, 5, 7][h_idx]
    idx_tmax = TARGETS.index("temperature_2m_max")
    idx_rain = PRECIP_TARGET_IDX

    # 3. Extract available historical timeline dates from past_days=7 daily arrays
    today_ist = datetime.now(IST).date().isoformat()
    sample_daily = (next(iter(batch_weather.values()), {}).get("daily") or {})
    daily_times = [str(t)[:10] for t in (sample_daily.get("time") or []) if str(t)[:10] <= today_ist]
    past_dates = sorted(set(d for d in daily_times if d < today_ist))[-7:]
    if mode == "history" and history_date not in past_dates and past_dates:
        history_date = past_dates[-1]

    # Count aggregate freshness metrics
    live_count = sum(1 for v in batch_weather.values() if v.get("is_live"))
    fallback_count = sum(1 for v in batch_weather.values() if v.get("fallback_used"))
    any_stale = any(v.get("is_stale") for v in batch_weather.values())
    sample_w = next(iter(batch_weather.values()), {})

    timeline_steps = [
        {"id": f"hist_{d}", "mode": "history", "history_date": d, "label": d[5:], "kind": "Historical Daily"}
        for d in past_dates
    ] + [
        {"id": "live_now", "mode": "live", "label": "Live Now", "kind": "Live Observation"}
    ] + [
        {"id": f"fc_{h}d", "mode": "forecast", "horizon": h, "label": f"+{h}d AI", "kind": "ST-GNN+LSTM Forecast"}
        for h in (1, 3, 5, 7)
    ]

    soil_dates = sorted({str(v.get("observed_date", "")) for v in soil_map.values() if v.get("observed_date")})
    latest_soil_date = soil_dates[-1] if soil_dates else None
    soil_source = next((v.get("provider") or v.get("source") for v in soil_map.values() if v.get("provider") or v.get("source")), "ERA5-Land / NWP Soil Moisture (Unavailable)")

    districts_out: list[dict[str, Any]] = []
    for d in DISTRICTS:
        did = d["id"]
        w = batch_weather.get(did) or {}
        cur = w.get("current") or {}
        daily = w.get("daily") or {}
        d_times = [str(t)[:10] for t in (daily.get("time") or [])]

        # ST-GNN+LSTM quantiles for requested horizon step
        d_idx = district_ids.index(did) if did in district_ids else 0
        pred_temp_p10 = round(float(q_cal[d_idx, h_idx, idx_tmax, 0]), 2)
        pred_temp_p50 = round(float(q_cal[d_idx, h_idx, idx_tmax, 1]), 2)
        pred_temp_p90 = round(float(q_cal[d_idx, h_idx, idx_tmax, 2]), 2)
        pred_rain_p50 = round(max(0.0, float(q_cal[d_idx, h_idx, idx_rain, 1])), 2)
        cqr_width = round(max(0.0, pred_temp_p90 - pred_temp_p10), 2)

        # Soil moisture
        sm_entry = soil_map.get(did) or {}
        sm_raw = sm_entry.get("soil_moisture_0_to_7cm", sm_entry.get("soil_moisture_0_to_7cm_mean"))
        sm_val = round(float(sm_raw), 4) if sm_raw is not None else None

        # Determine temperature, rainfall, humidity depending on timeline mode
        if mode == "history" and history_date and history_date in d_times:
            ti = d_times.index(history_date)
            tmax_arr = daily.get("temperature_2m_max") or []
            tmean_arr = daily.get("temperature_2m_mean") or []
            rain_arr = daily.get("precipitation_sum") or []
            rh_arr = daily.get("relative_humidity_2m_mean") or []
            temp_val = (
                float(tmax_arr[ti]) if ti < len(tmax_arr) and tmax_arr[ti] is not None
                else (float(tmean_arr[ti]) if ti < len(tmean_arr) and tmean_arr[ti] is not None else None)
            )
            rain_val = float(rain_arr[ti]) if ti < len(rain_arr) and rain_arr[ti] is not None else None
            rh_val = float(rh_arr[ti]) if ti < len(rh_arr) and rh_arr[ti] is not None else None
            active_obs_at = history_date
            active_data_type = "historical_reanalysis" if w.get("fallback_used") else "historical_observation"
            active_is_live = False
        elif mode == "forecast":
            temp_val = pred_temp_p50
            rain_val = pred_rain_p50
            rh_val = float(cur["relative_humidity_2m"]) if cur.get("relative_humidity_2m") is not None else None
            target_dt = (datetime.now(IST).date() + timedelta(days=snap_horizon)).isoformat()
            active_obs_at = target_dt
            active_data_type = "forecast"
            active_is_live = False
        else:
            temp_val = float(cur["temperature_2m"]) if cur.get("temperature_2m") is not None else None
            rain_val = float(cur["precipitation"]) if cur.get("precipitation") is not None else None
            rh_val = float(cur["relative_humidity_2m"]) if cur.get("relative_humidity_2m") is not None else None
            active_obs_at = w.get("observed_at")
            active_data_type = w.get("data_type", "live_observation")
            active_is_live = bool(w.get("is_live"))

        heat_idx = _compute_heat_index_c(temp_val, rh_val)
        comp_row = compound_by_id.get(did) or {}
        comp_score = comp_row.get("compound_nexus_index", comp_row.get("compound_nexus_score"))
        twin_snap = persisted_by_id.get(did)

        elev_m = float(dist_elevs.get(did, DEFAULT_ELEVATIONS_M.get(did, 300.0)))
        zone_id = int(PHYSIOGRAPHIC_ZONE.get(did, 2))

        districts_out.append({
            "district_id": did,
            "name": d["name"],
            "lat": float(d["lat"]),
            "lon": float(d["lon"]),
            "elevation_m": elev_m,
            "zone_id": zone_id,
            "zone_name": ZONE_LABELS.get(zone_id, "Central Mahanadi Plains"),
            "layers": {
                "temperature": round(temp_val, 2) if temp_val is not None else None,
                "rainfall": round(max(0.0, rain_val), 2) if rain_val is not None else None,
                "humidity": round(rh_val, 1) if rh_val is not None else None,
                "soil_moisture": sm_val,
                "heat_stress": heat_idx,
                "compound_risk": round(float(comp_score), 2) if comp_score is not None else None,
                "ai_predicted_temp": pred_temp_p50,
                "ai_predicted_rain": pred_rain_p50,
                "uncertainty": cqr_width,
            },
            "forecast_quantiles": {
                "horizon_days": snap_horizon,
                "tmax_p10": pred_temp_p10,
                "tmax_p50": pred_temp_p50,
                "tmax_p90": pred_temp_p90,
                "rain_p50": pred_rain_p50,
                "cqr_width_c": cqr_width,
            },
            "enkf_updated_tmax": (twin_snap.get("updated_state") or {}).get("temperature_2m_max") if twin_snap else None,
            "enkf_correction_tmax": (twin_snap.get("state_correction") or {}).get("temperature_2m_max") if twin_snap else None,
            "provenance": {
                "source": w.get("source", "Open-Meteo Forecast API"),
                "data_type": active_data_type,
                "observed_at": active_obs_at,
                "retrieved_at_utc": w.get("retrieved_at_utc"),
                "last_updated": w.get("last_updated") or w.get("retrieved_at_utc") or active_obs_at,
                "spatial_resolution": w.get("spatial_resolution", "~9–11 km (0.1° Open-Meteo / ECMWF IFS)"),
                "missing_pct": round(100.0 * sum(1 for v in (temp_val, rain_val, rh_val, sm_val) if v is None) / 4.0, 2),
                "reliability_grade": (
                    "A" if active_is_live and not w.get("is_stale") and not w.get("fallback_used") and sm_val is not None
                    else ("B" if (not w.get("fallback_used") and (temp_val is not None or mode == "forecast")) else ("C" if temp_val is not None else "D"))
                ),
                "is_live": active_is_live,
                "is_stale": bool(w.get("is_stale")),
                "fallback_used": bool(w.get("fallback_used")),
                "data_age_minutes": w.get("data_age_minutes"),
                "soil_moisture_date": sm_entry.get("observed_date"),
                "soil_moisture_source": sm_entry.get("provider") or sm_entry.get("source"),
                "soil_moisture_is_live": False,
            },
        })

    # Per-layer freshness summary so UI banner always shows truthful active layer provenance
    if mode == "forecast":
        weather_layer_freshness = build_freshness_metadata(
            source="ST-GNN+LSTM + CQR Research Forecaster (live-initialized)" if live_count > 0 else "ST-GNN+LSTM + CQR",
            data_type="forecast",
            observed_at=f"+{snap_horizon}d Forecast Target",
            retrieved_at_utc=sample_w.get("retrieved_at_utc"),
            valid_time=(datetime.now(IST).date() + timedelta(days=snap_horizon)).isoformat(),
            is_live=False,
            is_stale=fallback_count > 0,
            fallback_used=fallback_count > 0,
            status="forecast",
        )
    elif mode == "history":
        weather_layer_freshness = build_freshness_metadata(
            source=sample_w.get("source", "Open-Meteo Forecast API (past_days daily observation)"),
            data_type="historical_reanalysis" if fallback_count > 0 else "historical_observation",
            observed_at=history_date,
            retrieved_at_utc=sample_w.get("retrieved_at_utc"),
            valid_time=history_date,
            is_live=False,
            is_stale=fallback_count > 0,
            fallback_used=fallback_count > 0,
            status="historical",
        )
    else:
        weather_layer_freshness = build_freshness_metadata(
            source=sample_w.get("source", "Open-Meteo Forecast API (api.open-meteo.com)"),
            data_type=sample_w.get("data_type", "live_observation"),
            observed_at=sample_w.get("observed_at"),
            retrieved_at_utc=sample_w.get("retrieved_at_utc"),
            valid_time=sample_w.get("observed_at"),
            is_live=(live_count == len(DISTRICTS) and fallback_count == 0),
            is_stale=any_stale,
            fallback_used=fallback_count > 0,
            status="live" if live_count > 0 and fallback_count == 0 else "degraded",
        )

    soil_freshness = build_freshness_metadata(
        source=soil_source,
        data_type="periodic_reanalysis",
        observed_at=latest_soil_date,
        retrieved_at_utc=datetime.now(timezone.utc).isoformat(),
        valid_time=latest_soil_date,
        is_live=False,
        is_stale=latest_soil_date is None,
        fallback_used=False,
        status="periodic" if latest_soil_date else "unavailable",
    )

    ai_freshness = build_freshness_metadata(
        source="ST-GNN + LSTM (4-head GAT) + Conformal CQR",
        data_type="forecast",
        observed_at=f"+{snap_horizon}d Horizon (Initialized from {sample_w.get('observed_at') or 'archive'})",
        retrieved_at_utc=datetime.now(timezone.utc).isoformat(),
        valid_time=(datetime.now(IST).date() + timedelta(days=snap_horizon)).isoformat(),
        is_live=False,
        is_stale=bool(fallback_count > 0),
        fallback_used=bool(fallback_count > 0),
        status="forecast",
    )

    layer_freshness_map = {
        "temperature": weather_layer_freshness,
        "rainfall": weather_layer_freshness,
        "humidity": weather_layer_freshness,
        "heat_stress": {
            **weather_layer_freshness,
            "source": f"Rothfusz Heat Index over {weather_layer_freshness['source']}",
            "data_type": "estimated" if mode != "forecast" else "forecast",
        },
        "soil_moisture": soil_freshness,
        "compound_risk": compound_meta or {
            "source": "Compound Noisy-OR Nexus Model (Historical 2016–2026 + Live Overlay)",
            "data_type": "historical_statistical_model",
            "observed_at": sample_w.get("observed_at"),
            "is_live": False,
            "is_stale": False,
            "fallback_used": False,
            "status": "estimated",
        },
        "ai_predicted_temp": ai_freshness,
        "ai_predicted_rain": ai_freshness,
        "uncertainty": {
            **ai_freshness,
            "source": "Conformalized Quantile Regression (Disjoint Calib Split 2023–2024)",
        },
    }

    return {
        "mode": mode,
        "active_horizon": snap_horizon,
        "active_history_date": history_date if mode == "history" else None,
        "total_districts": len(districts_out),
        "live_districts": live_count,
        "fallback_districts": fallback_count,
        "layers_catalog": LAYERS_CATALOG,
        "layer_freshness": layer_freshness_map,
        "timeline": timeline_steps,
        "elevation_metadata": dem.get("metadata", {}),
        "districts": districts_out,
    }


@router.get("/api/twin3d/district/{district_id}")
def get_twin3d_district_detail(district_id: str):
    """Deep single-district breakdown for the 3D map inspector & two-district comparison."""
    district = BY_ID.get(district_id.lower())
    if not district:
        raise HTTPException(404, f"District '{district_id}' not found")
    did = district["id"]

    _, dem = _load_static_geo_dem()
    elev_m = float((dem.get("district_elevations_m") or DEFAULT_ELEVATIONS_M).get(did, 300.0))

    batch_weather = live_weather_all_33(past_days=7, forecast_days=8, include_hourly=True)
    w = batch_weather.get(did) or {}
    daily = w.get("daily") or {}
    cur = w.get("current") or {}

    times = daily.get("time") or []
    tmax_arr = daily.get("temperature_2m_max") or []
    tmin_arr = daily.get("temperature_2m_min") or []
    rain_arr = daily.get("precipitation_sum") or []
    today_ist = datetime.now(IST).date().isoformat()

    history_series = []
    for i, dt in enumerate(times):
        dt_s = str(dt)[:10]
        if dt_s <= today_ist:
            history_series.append({
                "date": dt_s,
                "tmax_c": tmax_arr[i] if i < len(tmax_arr) else None,
                "tmin_c": tmin_arr[i] if i < len(tmin_arr) else None,
                "rainfall_mm": rain_arr[i] if i < len(rain_arr) else None,
            })

    # ST-GNN+LSTM 1, 3, 5, 7d trajectory
    bundle = _load_research_models()
    X_raw_33, _, district_ids, _ = _build_latest_33_window(use_live_overlay=True)
    q_cal = _run_stgnn_quantiles(bundle, X_raw_33)
    d_idx = district_ids.index(did)
    idx_tmax = TARGETS.index("temperature_2m_max")
    idx_rain = PRECIP_TARGET_IDX

    forecast_series = []
    for hi, h in enumerate([1, 3, 5, 7]):
        target_dt = (datetime.now(IST).date() + timedelta(days=h)).isoformat()
        forecast_series.append({
            "horizon_days": h,
            "target_date": target_dt,
            "tmax_p10": round(float(q_cal[d_idx, hi, idx_tmax, 0]), 2),
            "tmax_p50": round(float(q_cal[d_idx, hi, idx_tmax, 1]), 2),
            "tmax_p90": round(float(q_cal[d_idx, hi, idx_tmax, 2]), 2),
            "rain_p10": round(max(0.0, float(q_cal[d_idx, hi, idx_rain, 0])), 2),
            "rain_p50": round(max(0.0, float(q_cal[d_idx, hi, idx_rain, 1])), 2),
            "rain_p90": round(max(0.0, float(q_cal[d_idx, hi, idx_rain, 2])), 2),
            "uncertainty_width_c": round(max(0.0, float(q_cal[d_idx, hi, idx_tmax, 2] - q_cal[d_idx, hi, idx_tmax, 0])), 2),
        })

    soil_map = get_latest_soil_moisture_map()
    sm = soil_map.get(did) or {}
    persisted_twin = load_persisted_twin_state()
    twin_snap = next((row for row in (persisted_twin or {}).get("districts", []) if row.get("district_id") == did), None)

    return {
        "district_id": did,
        "name": district["name"],
        "lat": float(district["lat"]),
        "lon": float(district["lon"]),
        "elevation_m": elev_m,
        "zone_name": ZONE_LABELS.get(int(PHYSIOGRAPHIC_ZONE.get(did, 2)), "Central Mahanadi Plains"),
        "current": {
            "temperature_c": cur.get("temperature_2m"),
            "humidity_pct": cur.get("relative_humidity_2m"),
            "rainfall_mm": cur.get("precipitation"),
            "wind_speed_kmh": cur.get("wind_speed_10m"),
            "heat_index_c": _compute_heat_index_c(cur.get("temperature_2m"), cur.get("relative_humidity_2m")),
            "soil_moisture_0_7cm": sm.get("soil_moisture_0_to_7cm", sm.get("soil_moisture_0_to_7cm_mean")),
            "soil_moisture_date": sm.get("observed_date"),
            "soil_moisture_source": sm.get("provider") or sm.get("source"),
        },
        "enkf_state": twin_snap,
        "history_7d": history_series[-7:],
        "forecast_horizons": forecast_series,
        "provenance": {
            "source": w.get("source"),
            "data_type": w.get("data_type"),
            "observed_at": w.get("observed_at"),
            "retrieved_at_utc": w.get("retrieved_at_utc"),
            "is_live": bool(w.get("is_live")),
            "is_stale": bool(w.get("is_stale")),
            "fallback_used": bool(w.get("fallback_used")),
            "data_age_minutes": w.get("data_age_minutes"),
        },
    }
