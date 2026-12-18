"""
Module 5: Climate-Risk Mobility & Logistics Layer.

Evaluates major Chhattisgarh highway & industrial/passenger freight corridors against
live/forecast heavy rainfall, extreme heat stress, and meteorological low-visibility/smog
proxies to compute Route Disruption Risk Scores (Low / Moderate / High) and recommended
hourly Safe Travel Windows (IST).

Zero fabricated road sensor telemetry: meteorological inputs derive from Open-Meteo
33-district live + hourly forecasts, while fog/smog visibility uses an explicit empirical
RH/wind stagnation & industrial-corridor screening proxy.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import numpy as np

from data_locations import BY_ID
from services.weather_provider import build_freshness_metadata
from weather_service import live_weather_all_33

IST = timezone(timedelta(hours=5, minutes=30))

CORRIDORS: list[dict[str, Any]] = [
    {
        "corridor_id": "raipur-bilaspur-korba",
        "name": "Raipur – Bilaspur – Korba",
        "highway": "NH-130 / Coal & Thermal Trunk",
        "distance_km": 205,
        "freight_profile": "Coal rakes, fly-ash tankers, cement, Siltara–Urla & Korba power logistics",
        "waypoints": ["raipur", "bemetara", "baloda_bazar", "bilaspur", "korba"],
        "terrain_slope_factor": 1.08,
        "industrial_haze_weight": 1.25,
    },
    {
        "corridor_id": "raipur-durg-rajnandgaon",
        "name": "Raipur – Durg – Rajnandgaon",
        "highway": "NH-53 / Bhilai Steel & Western Interstate Corridor",
        "distance_km": 78,
        "freight_profile": "Bhilai integrated steel coils, agro-grain freight, high-density intercity transit",
        "waypoints": ["raipur", "durg", "rajnandgaon"],
        "terrain_slope_factor": 1.00,
        "industrial_haze_weight": 1.18,
    },
    {
        "corridor_id": "raipur-jagdalpur",
        "name": "Raipur – Jagdalpur (Bastar Expressway)",
        "highway": "NH-30 / Keshkal Ghat & Southern Bastar Corridor",
        "distance_km": 295,
        "freight_profile": "Iron-ore concentrates, forest/agri produce, steep Keshkal Ghat hairpins",
        "waypoints": ["raipur", "dhamtari", "kanker", "kondagaon", "bastar"],
        "terrain_slope_factor": 1.32,  # Keshkal Ghat amplifies rain/slip & low-cloud risk
        "industrial_haze_weight": 0.90,
    },
    {
        "corridor_id": "korba-janjgir-raigarh",
        "name": "Korba – Janjgir – Raigarh",
        "highway": "NH-49 / SH-18 Northern Industrial Link",
        "distance_km": 138,
        "freight_profile": "DRI sponge-iron, thermal ash haulage & captive coal belt road transit",
        "waypoints": ["korba", "janjgir_champa", "sakti", "raigarh"],
        "terrain_slope_factor": 1.05,
        "industrial_haze_weight": 1.28,
    },
]


def _risk_tier(score: float) -> str:
    if score >= 60.0:
        return "High"
    if score >= 35.0:
        return "Moderate"
    return "Low"


def _compute_hourly_disruption(
    *,
    temp_c: float,
    rain_mm: float,
    rh_pct: float,
    wind_kmh: float,
    terrain_factor: float,
    haze_weight: float,
) -> tuple[float, float, float, float]:
    """Return (overall_score, rain_risk, heat_risk, visibility_risk) each in [0, 100]."""
    rain_risk = float(np.clip((rain_mm / 15.0) * 100.0 * terrain_factor, 0.0, 100.0))
    heat_risk = float(np.clip(((temp_c - 32.0) / 13.0) * 100.0, 0.0, 100.0))

    # Fog/radiation haze risk under high RH + calm wind, OR dry industrial particulate stagnation
    fog_proxy = max(0.0, (rh_pct - 75.0) / 25.0) * max(0.3, 1.0 - wind_kmh / 18.0)
    stagnation_proxy = max(0.0, (12.0 - wind_kmh) / 12.0) * 0.55 * haze_weight
    vis_risk = float(np.clip(max(fog_proxy, stagnation_proxy) * 85.0, 0.0, 100.0))

    # Dominant-weighted corridor risk avoids diluting acute rain squalls
    overall = float(np.clip(0.55 * max(rain_risk, heat_risk, vis_risk) + 0.45 * (0.45 * rain_risk + 0.35 * heat_risk + 0.20 * vis_risk), 0.0, 100.0))
    return round(overall, 1), round(rain_risk, 1), round(heat_risk, 1), round(vis_risk, 1)


def _extract_safe_windows(hourly_slots: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Find contiguous low-risk (or best relative) departure windows over next 24 hours."""
    if not hourly_slots:
        return []
    windows: list[dict[str, Any]] = []
    start_idx: int | None = None
    for idx, slot in enumerate(hourly_slots):
        is_safe = slot["risk_score"] < 35.0
        if is_safe and start_idx is None:
            start_idx = idx
        elif not is_safe and start_idx is not None:
            if idx - start_idx >= 2:
                windows.append({
                    "start_ist": hourly_slots[start_idx]["time_label"],
                    "end_ist": hourly_slots[idx - 1]["time_label"],
                    "duration_hours": idx - start_idx,
                    "mean_risk": round(float(np.mean([s["risk_score"] for s in hourly_slots[start_idx:idx]])), 1),
                    "status": "Optimal Window",
                })
            start_idx = None
    if start_idx is not None and len(hourly_slots) - start_idx >= 2:
        windows.append({
            "start_ist": hourly_slots[start_idx]["time_label"],
            "end_ist": hourly_slots[-1]["time_label"],
            "duration_hours": len(hourly_slots) - start_idx,
            "mean_risk": round(float(np.mean([s["risk_score"] for s in hourly_slots[start_idx:]])), 1),
            "status": "Optimal Window",
        })

    if windows:
        return windows[:3]

    # If no window drops below 35, surface the lowest-risk 4-hour block honestly as "Best Relative Window"
    best_i = 0
    best_avg = 999.0
    span = min(4, len(hourly_slots))
    for i in range(0, max(1, len(hourly_slots) - span + 1)):
        avg = float(np.mean([s["risk_score"] for s in hourly_slots[i:i + span]]))
        if avg < best_avg:
            best_avg = avg
            best_i = i
    return [{
        "start_ist": hourly_slots[best_i]["time_label"],
        "end_ist": hourly_slots[min(len(hourly_slots) - 1, best_i + span - 1)]["time_label"],
        "duration_hours": span,
        "mean_risk": round(best_avg, 1),
        "status": "Best Available Caution Window",
    }]


def evaluate_logistics_corridors() -> dict[str, Any]:
    """Score all major Chhattisgarh corridors against live + next-24h hourly weather."""
    batch_weather = live_weather_all_33(past_days=1, forecast_days=3, include_hourly=True)
    now_ist = datetime.now(IST)
    now_hour_prefix = now_ist.strftime("%Y-%m-%dT%H")

    sample_w = next(iter(batch_weather.values()), {})
    live_count = sum(1 for v in batch_weather.values() if v.get("is_live"))
    fallback_count = sum(1 for v in batch_weather.values() if v.get("fallback_used"))

    corridors_out: list[dict[str, Any]] = []
    for cfg in CORRIDORS:
        wp_details: list[dict[str, Any]] = []
        # Collect hourly aligned trajectories across corridor waypoints
        wp_hourly_maps: list[list[dict[str, float]]] = []

        for wid in cfg["waypoints"]:
            w = batch_weather.get(wid) or {}
            cur = w.get("current") or {}
            t_cur = float(cur["temperature_2m"]) if cur.get("temperature_2m") is not None else 31.0
            r_cur = float(cur["precipitation"]) if cur.get("precipitation") is not None else 0.0
            rh_cur = float(cur["relative_humidity_2m"]) if cur.get("relative_humidity_2m") is not None else 55.0
            wind_cur = float(cur["wind_speed_10m"]) if cur.get("wind_speed_10m") is not None else 8.0

            score_w, r_risk, h_risk, v_risk = _compute_hourly_disruption(
                temp_c=t_cur,
                rain_mm=r_cur,
                rh_pct=rh_cur,
                wind_kmh=wind_cur,
                terrain_factor=cfg["terrain_slope_factor"],
                haze_weight=cfg["industrial_haze_weight"],
            )
            wp_details.append({
                "district_id": wid,
                "district_name": (BY_ID.get(wid) or {}).get("name", wid),
                "temp_c": round(t_cur, 1),
                "precip_mm": round(r_cur, 2),
                "rh_pct": round(rh_cur, 0),
                "wind_kmh": round(wind_cur, 1),
                "disruption_score": score_w,
                "risk_tier": _risk_tier(score_w),
            })

            hourly = w.get("hourly") or {}
            h_times = hourly.get("time") or []
            h_temp = hourly.get("temperature_2m") or []
            h_rain = hourly.get("precipitation") or []
            h_rh = hourly.get("relative_humidity_2m") or []
            h_wind = hourly.get("wind_speed_10m") or []

            # Slice next 24 hours from current IST hour if available
            start_pos = 0
            for idx, ts in enumerate(h_times):
                if str(ts)[:13] >= now_hour_prefix:
                    start_pos = idx
                    break

            series: list[dict[str, Any]] = []
            for k in range(start_pos, min(len(h_times), start_pos + 24)):
                series.append({
                    "time_iso": str(h_times[k]),
                    "temp": float(h_temp[k]) if k < len(h_temp) and h_temp[k] is not None else t_cur,
                    "rain": float(h_rain[k]) if k < len(h_rain) and h_rain[k] is not None else 0.0,
                    "rh": float(h_rh[k]) if k < len(h_rh) and h_rh[k] is not None else rh_cur,
                    "wind": float(h_wind[k]) if k < len(h_wind) and h_wind[k] is not None else wind_cur,
                })
            if not series:
                # Fallback flat 12-step synthetic timeline using current observation only if hourly empty
                for h_off in range(12):
                    ts_lbl = (now_ist + timedelta(hours=h_off * 2)).strftime("%Y-%m-%dT%H:00")
                    series.append({"time_iso": ts_lbl, "temp": t_cur, "rain": r_cur, "rh": rh_cur, "wind": wind_cur})
            wp_hourly_maps.append(series)

        # Aggregate max-bottleneck across waypoints at each forecast hour
        n_steps = min(len(s) for s in wp_hourly_maps) if wp_hourly_maps else 0
        hourly_timeline: list[dict[str, Any]] = []
        for k in range(n_steps):
            step_scores = []
            step_r, step_h, step_v = [], [], []
            for s in wp_hourly_maps:
                o_s, r_s, h_s, v_s = _compute_hourly_disruption(
                    temp_c=s[k]["temp"],
                    rain_mm=s[k]["rain"],
                    rh_pct=s[k]["rh"],
                    wind_kmh=s[k]["wind"],
                    terrain_factor=cfg["terrain_slope_factor"],
                    haze_weight=cfg["industrial_haze_weight"],
                )
                step_scores.append(o_s)
                step_r.append(r_s)
                step_h.append(h_s)
                step_v.append(v_s)
            ts_iso = wp_hourly_maps[0][k]["time_iso"]
            hourly_timeline.append({
                "time_iso": ts_iso,
                "time_label": ts_iso[11:16] if len(ts_iso) >= 16 else ts_iso,
                "risk_score": round(max(step_scores), 1),
                "rain_risk": round(max(step_r), 1),
                "heat_risk": round(max(step_h), 1),
                "visibility_risk": round(max(step_v), 1),
            })

        current_max_score = round(max((w["disruption_score"] for w in wp_details), default=0.0), 1)
        peak_24h_score = round(max((s["risk_score"] for s in hourly_timeline), default=current_max_score), 1)
        peak_rain_risk = round(max((s["rain_risk"] for s in hourly_timeline), default=0.0), 1)
        peak_heat_risk = round(max((s["heat_risk"] for s in hourly_timeline), default=0.0), 1)
        peak_vis_risk = round(max((s["visibility_risk"] for s in hourly_timeline), default=0.0), 1)

        corridor_tier = _risk_tier(max(current_max_score, 0.75 * peak_24h_score))
        bottleneck = max(wp_details, key=lambda w: w["disruption_score"]) if wp_details else None
        safe_windows = _extract_safe_windows(hourly_timeline)

        drivers_note = []
        if peak_rain_risk >= 35:
            drivers_note.append(f"Forecast rain hazard ({peak_rain_risk}/100)")
        if peak_heat_risk >= 35:
            drivers_note.append(f"Thermal corridor stress ({peak_heat_risk}/100)")
        if peak_vis_risk >= 35:
            drivers_note.append(f"Calm/humid haze proxy ({peak_vis_risk}/100)")
        if not drivers_note:
            drivers_note.append("Nominal meteorological transit conditions across corridor waypoints")

        corridors_out.append({
            "corridor_id": cfg["corridor_id"],
            "name": cfg["name"],
            "highway": cfg["highway"],
            "distance_km": cfg["distance_km"],
            "freight_profile": cfg["freight_profile"],
            "current_risk_score": current_max_score,
            "peak_24h_risk_score": peak_24h_score,
            "risk_tier": corridor_tier,
            "component_peaks": {
                "heavy_rain_risk": peak_rain_risk,
                "extreme_heat_risk": peak_heat_risk,
                "low_visibility_smog_proxy": peak_vis_risk,
            },
            "bottleneck_district": bottleneck,
            "advisory_summary": " | ".join(drivers_note),
            "safe_travel_windows": safe_windows,
            "waypoints": wp_details,
            "hourly_timeline": hourly_timeline,
        })

    now_utc = datetime.now(timezone.utc).isoformat()
    freshness = build_freshness_metadata(
        source=sample_w.get("source", "Open-Meteo Forecast API (Hourly Route Screening)"),
        data_type="forecast" if live_count > 0 else "historical_reanalysis",
        observed_at=sample_w.get("observed_at") or now_ist.isoformat(),
        retrieved_at_utc=sample_w.get("retrieved_at_utc") or now_utc,
        valid_time=now_ist.date().isoformat(),
        is_live=live_count == 33 and fallback_count == 0,
        fallback_used=fallback_count > 0,
        is_stale=live_count == 0,
        spatial_resolution="Waypoint Centroids (~9 km Open-Meteo Hourly Forecast)",
        missing_pct=round(100.0 * fallback_count / 33.0, 2),
    )

    return {
        **freshness,
        "generated_at_ist": now_ist.isoformat(),
        "total_corridors": len(corridors_out),
        "visibility_proxy_note": "Low-visibility/smog risk is derived from meteorological RH + wind stagnation & corridor emission factors (no live roadside RVR sensor telemetry).",
        "corridors": corridors_out,
    }
