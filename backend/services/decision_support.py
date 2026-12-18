"""
Climate Decision-Support System (CDSS) Core Service for Chhattisgarh (33 Districts).

Transforms raw multi-source weather, satellite/reanalysis indicators, ST-GNN+LSTM + CQR
probabilistic forecasts, OOD checks, and Industry-Agriculture-Water Nexus evaluations into a
unified operational decision brief answering 7 core questions:
  1. What climate-related risk is happening?
  2. Which districts are affected?
  3. Who or what is vulnerable?
  4. What could happen next (1-7 day probabilistic outlook)?
  5. How severe could the impact be (Heat, Flood, Drought, Agriculture, Industrial)?
  6. What practical actions should Citizens, Farmers, Industry, and District Officers take?
  7. How reliable is the prediction (provenance, OOD check, known calibration caveats)?

Scientific Integrity:
  - Uses Rothfusz Heat Index regression strictly when T >= 27°C and RH >= 40%; never extrapolates outside valid domain.
  - Marks pluvial heavy-rain/terrain indicators as flood susceptibility advisories, NOT hydrodynamic river-gauge forecasts.
  - Never fabricates live telemetry where public feeds (e.g., CPCB continuous stacks, river gauges) are unavailable.
"""

from __future__ import annotations

import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import numpy as np

from data.district_graph import DEFAULT_ELEVATIONS_M
from data_locations import BY_ID, DISTRICTS, get_district_by_id
from nexus.agricultural_stress import PADDY_CROP_CALENDAR, compute_agricultural_stress_assessment, map_doy_to_paddy_stage
from nexus.industrial_vulnerability import VERIFIED_FACILITIES, compute_industrial_vulnerability
from nexus.water_stress_nexus import DISTRICT_BASIN_MAP, compute_shared_water_stress
from risk.extreme_events import heatwave_probability_from_quantiles
from services.climate_trends import BASELINE_NOTE, get_all_districts_trends_summary
from services.corridor_risk import CORRIDORS
from services.rain_reliability import compute_rain_exceedance_probs
from services.soil_moisture_service import get_latest_soil_moisture_map
from services.sync_scheduler import build_aligned_33_window, load_persisted_twin_state
from services.weather_provider import build_freshness_metadata
from training.chronological_pipeline import HORIZONS, PRECIP_TARGET_IDX, SOIL_TARGET_IDX, TARGETS
from weather_service import live_weather_all_33

IST = timezone(timedelta(hours=5, minutes=30))


def compute_heat_index_c(temp_c: float | None, rh_pct: float | None) -> dict[str, Any]:
    """
    Compute NOAA/NWS Rothfusz Heat Index (°C) strictly when valid atmospheric
    bounds hold (T >= 27.0°C and RH >= 40.0%).
    """
    if temp_c is None or rh_pct is None or not np.isfinite(temp_c) or not np.isfinite(rh_pct):
        return {
            "heat_index_c": None,
            "heat_index_valid": False,
            "category": "Unavailable",
            "reason": "Temperature or relative humidity unavailable.",
        }
    t = float(temp_c)
    rh = float(rh_pct)
    if t < 27.0 or rh < 40.0:
        return {
            "heat_index_c": None,
            "heat_index_valid": False,
            "category": "Below Heat Index Threshold",
            "reason": "Outside Rothfusz valid range (requires T >= 27.0°C and RH >= 40.0%).",
        }

    # Convert °C -> °F for exact NOAA Rothfusz coefficients
    tf = (t * 9.0 / 5.0) + 32.0
    hi_f = (
        -42.379
        + 2.04901523 * tf
        + 10.14333127 * rh
        - 0.22475541 * tf * rh
        - 0.00683783 * (tf ** 2)
        - 0.05481717 * (rh ** 2)
        + 0.00122874 * (tf ** 2) * rh
        + 0.00085282 * tf * (rh ** 2)
        - 0.00000199 * (tf ** 2) * (rh ** 2)
    )
    if rh < 13.0 and 80.0 <= tf <= 112.0:
        hi_f -= ((13.0 - rh) / 4.0) * np.sqrt((17.0 - abs(tf - 95.0)) / 17.0)
    elif rh > 85.0 and 80.0 <= tf <= 87.0:
        hi_f += ((rh - 85.0) / 10.0) * ((87.0 - tf) / 5.0)

    hi_c = round(float((hi_f - 32.0) * 5.0 / 9.0), 1)
    if hi_c >= 54.0:
        cat = "Extreme Danger"
    elif hi_c >= 41.0:
        cat = "Danger"
    elif hi_c >= 32.0:
        cat = "Extreme Caution"
    else:
        cat = "Caution"

    return {
        "heat_index_c": hi_c,
        "heat_index_valid": True,
        "category": cat,
        "reason": "Computed via NOAA Rothfusz equation (valid T >= 27.0°C, RH >= 40.0%).",
    }


def _severity_tier(score: float) -> str:
    if score >= 65.0:
        return "WARNING"
    if score >= 42.0:
        return "WATCH"
    if score >= 22.0:
        return "ADVISORY"
    return "NORMAL"


def _build_role_actions(
    *,
    district_name: str,
    elev_m: float,
    hw_thresh: float,
    heat_score: float,
    flood_score: float,
    drought_score: float,
    ag_score: float,
    ind_score: float,
    paddy_stage_label: str,
    fac_count: int,
    corridor_names: list[str],
    heat_index_info: dict[str, Any],
    next1d_tmax_p50: float,
    next1d_rain_p90: float,
    rain_gt35_prob: float,
) -> dict[str, list[dict[str, str]]]:
    """Generate rule-triggered, domain-grounded practical action playbooks across 4 audiences."""
    citizens: list[dict[str, str]] = []
    farmers: list[dict[str, str]] = []
    industry: list[dict[str, str]] = []
    officers: list[dict[str, str]] = []

    # Heat rules
    hi_c = heat_index_info.get("heat_index_c")
    if heat_score >= 55.0 or (hi_c is not None and hi_c >= 41.0) or next1d_tmax_p50 >= hw_thresh:
        citizens.append({
            "priority": "Immediate",
            "title": "Avoid Peak Afternoon Sun (12:00–15:30 IST)",
            "detail": f"Expected max {next1d_tmax_p50:.1f}°C (regional threshold {hw_thresh:.0f}°C{f', Heat Index {hi_c}°C' if hi_c else ''}). Carry ORS/water and limit outdoor labor.",
        })
        officers.append({
            "priority": "Immediate",
            "title": "Activate Cooling Shelters & ORS Desks",
            "detail": f"Issue district heat advisory for {district_name}; deploy mobile drinking water & PHC heatstroke readiness.",
        })
    elif heat_score >= 30.0:
        citizens.append({
            "priority": "Preventive",
            "title": "Midday Hydration & Sun Protection",
            "detail": f"Elevated thermal load ({next1d_tmax_p50:.1f}°C expected). Schedule outdoor commutes early morning or evening.",
        })
    else:
        citizens.append({
            "priority": "Routine",
            "title": "Normal Thermal Conditions",
            "detail": "No acute thermal heatwave stress indicated; maintain standard outdoor precautions.",
        })

    # Flood / Heavy Rainfall rules
    if flood_score >= 55.0 or rain_gt35_prob >= 0.25 or next1d_rain_p90 >= 35.0:
        citizens.append({
            "priority": "Immediate",
            "title": "Avoid Low-Lying Underpasses & Flooded Culverts",
            "detail": f"Elevated heavy-rain probability (P(>35mm)={round(rain_gt35_prob * 100)}%, upper P90={next1d_rain_p90:.1f} mm). Avoid flooded nallah crossings.",
        })
        farmers.append({
            "priority": "Immediate",
            "title": "Open Field Drainage Channels & Defer Spraying",
            "detail": f"Prevent waterlogging during {paddy_stage_label}; postpone fertilizer/pesticide application ahead of heavy showers.",
        })
        officers.append({
            "priority": "Immediate",
            "title": "Inspect Stormwater Drains & Low-Elevation Wards",
            "detail": f"{district_name} ({elev_m:.0f}m elev.) shows elevated pluvial susceptibility. Pre-position dewatering pumps on low-lying approaches.",
        })
    elif flood_score >= 30.0:
        farmers.append({
            "priority": "Preventive",
            "title": "Check Bund Height & Surface Runoff Drains",
            "detail": "Moderate rain outlook — maintain controlled field ponding without breaching bunds.",
        })

    # Drought / Agricultural Water Stress rules
    if drought_score >= 45.0 or ag_score >= 35.0:
        farmers.append({
            "priority": "Watch" if ag_score < 55.0 else "Immediate",
            "title": f"Protect Paddy ({paddy_stage_label}) with Supplemental Irrigation",
            "detail": "Adopt Alternate Wetting & Drying (AWD) / canal scheduling to conserve soil moisture and reduce evapotranspiration loss.",
        })
        officers.append({
            "priority": "Preparedness",
            "title": "Coordinate Canal Release & Minor Irrigation Monitoring",
            "detail": "Review soil-moisture anomaly blocks and prioritize life-saving irrigation allocations.",
        })
    elif not farmers:
        farmers.append({
            "priority": "Routine",
            "title": f"Continue Stage-Appropriate Management ({paddy_stage_label})",
            "detail": "Maintain standard moisture monitoring per Kharif/Rabi crop calendar.",
        })

    # Industrial & Logistics rules
    if fac_count > 0:
        if heat_score >= 50.0 or ind_score >= 55.0:
            industry.append({
                "priority": "Immediate",
                "title": f"Shift Outdoor Yard Shifts & Maximize Cooling Water Recycling ({fac_count} Verified Units)",
                "detail": "Move heavy maintenance outside 12:00–16:00 IST, inspect turbine condenser derating margins, and enforce Zero-Liquid-Discharge (ZLD) makeup limits.",
            })
        elif flood_score >= 50.0:
            industry.append({
                "priority": "Preparedness",
                "title": "Secure Coal Stockpiles & Ash-Dyke Freeboard",
                "detail": "Prevent wet-coal handling bottlenecks and stormwater runoff into local tributaries.",
            })
        else:
            industry.append({
                "priority": "Routine",
                "title": f"Routine Monitoring Across {fac_count} Registered Facility Sites",
                "detail": "Maintain scheduled water-recycling targets and ambient dust suppression.",
            })
    else:
        industry.append({
            "priority": "Routine",
            "title": "No Heavy Thermal/Coal Cluster Registered in District",
            "detail": "Focus workplace safety on MSME, construction, and agro-processing outdoor labor hours.",
        })

    if corridor_names:
        if flood_score >= 45.0 or heat_score >= 55.0:
            officers.append({
                "priority": "Preparedness",
                "title": f"Advisory for Freight Corridors ({', '.join(corridor_names[:2])})",
                "detail": "Check hourly Safe Travel Windows in Mobility & Logistics before dispatching heavy coal/steel rakes or passenger buses.",
            })

    if not officers:
        officers.append({
            "priority": "Routine",
            "title": "Maintain Routine 33-District Telemetry Sync",
            "detail": "No emergency escalation thresholds triggered; continue 15-minute observation & verification cycle.",
        })

    return {
        "citizens_public": citizens,
        "farmers_agriculture": farmers,
        "industry_workers": industry,
        "district_administration": officers,
    }


def _evaluate_all_33_districts_cdss() -> dict[str, Any]:
    """Compute unified 5-domain risk assessment & 7-question decision briefs across all 33 districts."""
    # Delayed import avoids circular dependency with api.research cache loader
    from api.research import _compute_input_ood_flags, _load_research_models, _run_stgnn_quantiles

    bundle = _load_research_models()
    live_batch = live_weather_all_33(past_days=7, forecast_days=8, include_hourly=True)
    win = build_aligned_33_window(use_live_overlay=True, batch_weather=live_batch)
    X_raw_33 = win["X_raw_33"]
    district_ids = win["district_ids"]
    q_cal_33 = _run_stgnn_quantiles(bundle, X_raw_33)  # (33, 4, 7, 3)
    persisted_twin = load_persisted_twin_state()
    twin_by_id = {
        r["district_id"]: r for r in (persisted_twin or {}).get("districts", []) if r.get("district_id")
    }
    soil_map = get_latest_soil_moisture_map()
    trends_summary = get_all_districts_trends_summary()
    trends_by_id = {r["district_id"]: r for r in trends_summary.get("districts", [])}

    ind_data = compute_industrial_vulnerability()
    ag_data = compute_agricultural_stress_assessment()
    wat_data = compute_shared_water_stress()
    ind_by_id = {r["district_id"]: r for r in ind_data.get("district_summary", [])}
    ag_by_id = {r["district_id"]: r for r in ag_data.get("districts", [])}
    wat_by_id = {r["district_id"]: r for r in wat_data.get("districts", [])}

    # Map districts to major Chhattisgarh freight/logistics corridors
    corridor_links_by_dist: dict[str, list[str]] = {}
    for c in CORRIDORS:
        for wid in c.get("waypoints", []):
            wp_id = str(wid).replace("_", "-")
            corridor_links_by_dist.setdefault(wp_id, []).append(c["name"])

    idx_tmax = TARGETS.index("temperature_2m_max")
    idx_tmin = TARGETS.index("temperature_2m_min")
    idx_rain = PRECIP_TARGET_IDX
    idx_rh = TARGETS.index("relative_humidity_2m_mean")
    idx_sm = SOIL_TARGET_IDX

    now_ist = datetime.now(IST)
    today_doy = now_ist.timetuple().tm_yday
    current_stage_key = map_doy_to_paddy_stage(today_doy)
    current_stage_label = PADDY_CROP_CALENDAR.get(current_stage_key, {}).get("label", current_stage_key)

    records: list[dict[str, Any]] = []
    for d in DISTRICTS:
        did = d["id"]
        d_idx = district_ids.index(did)
        q_dist = q_cal_33[d_idx]  # (4, 7, 3)

        live_d = live_batch.get(did, {})
        cur = live_d.get("current") or {}
        twin_r = twin_by_id.get(did, {})
        sm_r = soil_map.get(did, {})
        tr_r = trends_by_id.get(did, {})
        ind_r = ind_by_id.get(did, {})
        ag_r = ag_by_id.get(did, {})
        wat_r = wat_by_id.get(did, {})
        fresh_d = win["district_freshness"].get(did, {})

        elev_m = float(DEFAULT_ELEVATIONS_M.get(did, 320.0))
        hw_thresh = 30.0 if elev_m >= 500.0 else 40.0

        # Current observed / twin values
        cur_temp = cur.get("temperature_2m")
        if cur_temp is None:
            cur_temp = twin_r.get("tmax_c") or float(X_raw_33[d_idx, -1, 1])
        cur_rh = cur.get("relative_humidity_2m")
        if cur_rh is None:
            cur_rh = float(X_raw_33[d_idx, -1, 4])
        cur_rain = cur.get("precipitation")
        if cur_rain is None:
            cur_rain = float(X_raw_33[d_idx, -1, 3])
        sm_val = sm_r.get("soil_moisture_0_to_7cm")
        if sm_val is None:
            sm_val = float(X_raw_33[d_idx, -1, 10])

        heat_index_info = compute_heat_index_c(float(cur_temp), float(cur_rh))
        ood_info = _compute_input_ood_flags(X_raw_33[d_idx], bundle["feature_scaler"])

        # Horizons +1, +3, +5, +7d
        horizons_out = []
        max_hw_prob = 0.0
        max_rain_gt15 = 0.0
        max_rain_gt35 = 0.0
        max_rain_gt64_5 = 0.0
        peak_7d_tmax_p50 = float(cur_temp)
        peak_7d_rain_p90 = float(cur_rain)

        for h_i, h_d in enumerate(HORIZONS):
            tmax_q = q_dist[h_i, idx_tmax]
            rain_q = q_dist[h_i, idx_rain]
            sm_q = q_dist[h_i, idx_sm]
            hw_p = heatwave_probability_from_quantiles(float(tmax_q[0]), float(tmax_q[1]), float(tmax_q[2]), threshold_c=hw_thresh)
            rex = compute_rain_exceedance_probs(float(rain_q[0]), float(rain_q[1]), float(rain_q[2]))
            max_hw_prob = max(max_hw_prob, hw_p)
            max_rain_gt15 = max(max_rain_gt15, float(rex.get("gt_15mm", 0.0)))
            max_rain_gt35 = max(max_rain_gt35, float(rex.get("gt_35mm", 0.0)))
            max_rain_gt64_5 = max(max_rain_gt64_5, float(rex.get("gt_64_5mm", 0.0)))
            peak_7d_tmax_p50 = max(peak_7d_tmax_p50, float(tmax_q[1]))
            peak_7d_rain_p90 = max(peak_7d_rain_p90, float(rain_q[2]))

            horizons_out.append({
                "horizon_days": h_d,
                "target_date": (now_ist.date() + timedelta(days=h_d)).isoformat(),
                "tmax_c": {"p10": round(float(tmax_q[0]), 1), "p50": round(float(tmax_q[1]), 1), "p90": round(float(tmax_q[2]), 1)},
                "tmin_p50_c": round(float(q_dist[h_i, idx_tmin, 1]), 1),
                "rain_mm": {"p10": round(float(rain_q[0]), 1), "p50": round(float(rain_q[1]), 1), "p90": round(float(rain_q[2]), 1)},
                "soil_moisture_p50": round(float(sm_q[1]), 3),
                "heatwave_probability": round(hw_p, 3),
                "rain_exceedance_probs": rex,
            })

        # ── A. Heat Risk [0..100]
        h1_tmax_p50 = horizons_out[0]["tmax_c"]["p50"]
        tmax_ref = max(float(cur_temp), h1_tmax_p50, peak_7d_tmax_p50)
        hi_bonus = 12.0 if (heat_index_info["heat_index_valid"] and heat_index_info["heat_index_c"] >= 41.0) else (6.0 if heat_index_info["heat_index_valid"] else 0.0)
        warm_slope = max(0.0, float(tr_r.get("tmax_sens_slope_per_decade_c") or 0.0))
        heat_raw = (
            max(0.0, (tmax_ref - (hw_thresh - 10.0)) / 14.0) * 62.0
            + max_hw_prob * 26.0
            + min(8.0, warm_slope * 8.0)
            + hi_bonus
        )
        heat_score = round(float(np.clip(heat_raw, 0.0, 100.0)), 1)

        # ── B. Rainfall & Flood Susceptibility [0..100]
        drainage_factor = 1.15 if elev_m < 320.0 else (1.05 if elev_m < 450.0 else 0.92)
        cwd_norm = min(1.0, float(tr_r.get("mean_cwd_days") or 6.0) / 14.0)
        sm_sat_norm = float(np.clip((float(sm_val) - 0.25) / 0.22, 0.0, 1.0))
        flood_raw = (
            (max_rain_gt15 * 35.0 + max_rain_gt35 * 45.0 + max_rain_gt64_5 * 35.0) * drainage_factor
            + min(25.0, (float(cur_rain) / 35.0) * 25.0)
            + sm_sat_norm * 14.0
            + cwd_norm * 10.0
        )
        flood_score = round(float(np.clip(flood_raw, 0.0, 100.0)), 1)

        # ── C. Drought Risk [0..100]
        cdd_norm = min(1.0, float(tr_r.get("mean_cdd_days") or 40.0) / 90.0)
        drought_months_norm = min(1.0, float(tr_r.get("moderate_drought_months") or 8.0) / 24.0)
        sm_def_norm = float(np.clip((0.28 - float(sm_val)) / 0.18, 0.0, 1.0))
        rain_absence = 1.0 if peak_7d_rain_p90 < 2.0 else 0.35
        drought_raw = (sm_def_norm * 42.0 + cdd_norm * 24.0 + drought_months_norm * 22.0) * (0.75 + 0.25 * rain_absence)
        drought_score = round(float(np.clip(drought_raw, 0.0, 100.0)), 1)

        # ── D. Agricultural Risk [0..100]
        ag_base = float(ag_r.get("kharif_stress_index") or 12.0)
        ag_p90 = float(ag_r.get("kharif_p90_stress_index") or 20.0)
        ag_score = round(float(np.clip(0.55 * ag_base + 0.25 * ag_p90 + 0.20 * max(drought_score, flood_score * 0.65), 0.0, 100.0)), 1)

        # ── E. Industrial Risk [0..100]
        fac_count = int(ind_r.get("verified_facility_count") or 0)
        ind_vuln = float(ind_r.get("mean_vulnerability_index") or 0.0)
        wat_stress = float(wat_r.get("baseline_stress_score") or 25.0)
        ind_score = round(float(np.clip((0.65 * ind_vuln + 0.35 * wat_stress) if fac_count > 0 else 0.45 * wat_stress, 0.0, 100.0)), 1)

        domain_map = {
            "heat": heat_score,
            "rain_flood": flood_score,
            "drought": drought_score,
            "agriculture": ag_score,
            "industrial": ind_score,
        }
        dom_key = max(domain_map.items(), key=lambda kv: kv[1])[0]
        composite_score = round(float(0.60 * max(domain_map.values()) + 0.40 * np.mean(list(domain_map.values()))), 1)
        alert_level = _severity_tier(composite_score)

        basin, sub_basin = DISTRICT_BASIN_MAP.get(did, ("Mahanadi", "Regional Sub-basin"))
        corridors = sorted(set(corridor_links_by_dist.get(did, [])))
        facs_in_dist = [f["name"] for f in VERIFIED_FACILITIES if f["district_id"] == did]

        actions = _build_role_actions(
            district_name=d["name"],
            elev_m=elev_m,
            hw_thresh=hw_thresh,
            heat_score=heat_score,
            flood_score=flood_score,
            drought_score=drought_score,
            ag_score=ag_score,
            ind_score=ind_score,
            paddy_stage_label=current_stage_label,
            fac_count=fac_count,
            corridor_names=corridors,
            heat_index_info=heat_index_info,
            next1d_tmax_p50=h1_tmax_p50,
            next1d_rain_p90=horizons_out[0]["rain_mm"]["p90"],
            rain_gt35_prob=max_rain_gt35,
        )

        is_live = bool(fresh_d.get("is_live", False)) and not bool(fresh_d.get("fallback_used", True))
        dom_labels = {
            "heat": "Heat Stress",
            "rain_flood": "Heavy Rainfall & Pluvial Susceptibility",
            "drought": "Dryness & Soil Moisture Deficit",
            "agriculture": "Crop-Stage Water/Thermal Stress",
            "industrial": "Industrial Water & Heat Exposure",
        }

        records.append({
            "district_id": did,
            "district_name": d["name"],
            "lat": d["lat"],
            "lon": d["lon"],
            "elevation_m": round(elev_m, 0),
            "basin": basin,
            "sub_basin": sub_basin,
            "alert_level": alert_level,
            "composite_risk_score": composite_score,
            "dominant_hazard": dom_key,
            "dominant_hazard_label": dom_labels[dom_key],
            "risk_domains": {
                "heat_risk": heat_score,
                "rain_flood_risk": flood_score,
                "drought_risk": drought_score,
                "agricultural_risk": ag_score,
                "industrial_risk": ind_score,
            },
            "current_conditions": {
                "temperature_c": round(float(cur_temp), 1),
                "relative_humidity_pct": round(float(cur_rh), 1),
                "precipitation_mm": round(float(cur_rain), 2),
                "soil_moisture_0_to_7cm": round(float(sm_val), 4),
                "soil_moisture_date": sm_r.get("observed_date"),
                "heat_index": heat_index_info,
            },
            "seven_questions_brief": {
                "q1_what_is_happening": {
                    "headline": f"{alert_level}: {dom_labels[dom_key]} in {d['name']}",
                    "summary": (
                        f"Current temp {cur_temp:.1f}°C, humidity {cur_rh:.0f}%, precip {cur_rain:.1f} mm, "
                        f"topsoil moisture {sm_val:.3f} m³/m³. {heat_index_info['reason']}"
                    ),
                    "data_type": "live_observation" if is_live else "historical_fallback",
                },
                "q2_affected_scope": {
                    "district_name": d["name"],
                    "basin": f"{basin} ({sub_basin})",
                    "elevation_m": round(elev_m, 0),
                    "imd_heatwave_cutoff_c": hw_thresh,
                    "freight_corridors": corridors,
                },
                "q3_who_is_vulnerable": {
                    "verified_industrial_facilities": facs_in_dist,
                    "facility_count": fac_count,
                    "current_crop_stage": current_stage_label,
                    "paddy_reference_area_lakh_ha": (ag_r.get("published_paddy_reference") or {}).get("reference_area_lakh_ha"),
                    "vulnerable_groups": [
                        g for g in [
                            "Outdoor construction, agricultural & MNREGA workers" if heat_score >= 30 else None,
                            f"{fac_count} industrial thermal/coal/steel installations" if fac_count > 0 else None,
                            f"Kharif paddy farms ({current_stage_label})" if (ag_score >= 25 or drought_score >= 30) else None,
                            f"Low-lying drainage settlements (<320m elev.)" if flood_score >= 35 and elev_m < 320 else None,
                            f"Logistics along {', '.join(corridors)}" if corridors else None,
                        ] if g
                    ] or ["General population & routine municipal operations"],
                },
                "q4_what_could_happen_next": {
                    "outlook_summary": (
                        f"Next 7 days: Tmax expected up to {peak_7d_tmax_p50:.1f}°C; upper-bound rain P90 up to {peak_7d_rain_p90:.1f} mm; "
                        f"peak IMD heatwave likelihood {round(max_hw_prob * 100)}%, P(>35mm)={round(max_rain_gt35 * 100)}%."
                    ),
                    "horizons": horizons_out,
                },
                "q5_impact_severity": {
                    "alert_level": alert_level,
                    "composite_score": composite_score,
                    "domain_scores": domain_map,
                    "flood_disclaimer": "Rain & flood indicator represents pluvial and terrain drainage susceptibility, NOT a river-gauge hydrodynamic flood forecast.",
                },
                "q6_practical_actions": actions,
                "q7_prediction_reliability": {
                    "freshness_source": win["data_source"],
                    "is_live": is_live,
                    "observed_at": fresh_d.get("observed_at") or win.get("hist_tail_date"),
                    "reliability_grade": "A" if is_live else "C",
                    "ood_assessment": ood_info,
                    "validated_benchmarks_note": (
                        "ST-GNN+LSTM Test Tmax MAE ±1.54°C (JJAS Monsoon ±1.73°C); aggregate P10-P90 coverage 80.84%, "
                        "but heavy rain (>=15mm) CQR coverage is 56.11%."
                    ),
                    "unavailable_data_disclosures": [
                        BASELINE_NOTE,
                        "Live CPCB stack emissions, river-gauge stage levels & sub-district DES crop yields are unavailable without real-time agency feeds.",
                    ],
                },
            },
        })

    # Rank statewide by composite severity descending
    records.sort(key=lambda r: (-r["composite_risk_score"], r["district_name"]))
    for rank_i, r in enumerate(records, start=1):
        r["state_rank"] = rank_i
        r["seven_questions_brief"]["q2_affected_scope"]["state_severity_rank"] = f"{rank_i} of {len(records)}"

    tier_counts = {t: sum(1 for r in records if r["alert_level"] == t) for t in ("WARNING", "WATCH", "ADVISORY", "NORMAL")}
    now_utc = datetime.now(timezone.utc).isoformat()
    live_n = int(win.get("live_count", 0))
    freshness = build_freshness_metadata(
        source=win["data_source"],
        data_type="live_observation" if live_n > 0 else "reanalysis",
        observed_at=win.get("hist_tail_date") or now_ist.date().isoformat(),
        retrieved_at_utc=now_utc,
        valid_time="Current + 1..7 Day Forecast Decision Horizon",
        is_live=live_n > 0,
        is_stale=live_n == 0,
        fallback_used=live_n == 0,
        spatial_resolution="33 Chhattisgarh Districts",
        missing_pct=0.0,
        reliability_grade="A" if live_n == 33 else ("B" if live_n > 0 else "C"),
    )

    return {
        **freshness,
        "system_role": "Chhattisgarh 33-District Climate Decision-Support System (CDSS)",
        "total_districts": len(records),
        "live_districts": live_n,
        "alert_tier_counts": tier_counts,
        "current_paddy_stage": current_stage_label,
        "districts": records,
    }


_CDSS_LOCK = threading.Lock()
_CDSS_CACHE: tuple[float, dict[str, Any]] | None = None
_CDSS_CACHE_TTL_SECONDS = 180.0


def get_cdss_state_overview() -> dict[str, Any]:
    global _CDSS_CACHE
    now = time.monotonic()
    if _CDSS_CACHE is not None and (now - _CDSS_CACHE[0]) < _CDSS_CACHE_TTL_SECONDS:
        return _CDSS_CACHE[1]
    with _CDSS_LOCK:
        now = time.monotonic()
        if _CDSS_CACHE is not None and (now - _CDSS_CACHE[0]) < _CDSS_CACHE_TTL_SECONDS:
            return _CDSS_CACHE[1]
        data = _evaluate_all_33_districts_cdss()
        _CDSS_CACHE = (time.monotonic(), data)
        return data


def get_cdss_district_brief(district_id: str) -> dict[str, Any]:
    meta = get_district_by_id(district_id)
    overview = get_cdss_state_overview()
    target = next((r for r in overview["districts"] if r["district_id"] == meta["id"]), None)
    return {
        "source": overview["source"],
        "data_type": overview["data_type"],
        "observed_at": overview["observed_at"],
        "retrieved_at_utc": overview["retrieved_at_utc"],
        "is_live": overview["is_live"],
        "is_stale": overview["is_stale"],
        "fallback_used": overview["fallback_used"],
        "reliability_grade": overview["reliability_grade"],
        "district_brief": target,
    }
