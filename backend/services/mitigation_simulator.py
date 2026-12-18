"""
Module 3: Industry–Climate–Mitigation Digital Twin Simulator (Chhattisgarh Differentiator).

Focus Industrial Hubs:
  - Korba (NTPC Korba / CSPGCL Hasdeo / BALCO thermal & coal belt)
  - Raigarh (JSPL / Tamnar–Gharghoda sponge iron & coal belt)
  - Bhilai–Durg (SAIL Bhilai Integrated Steel Plant belt)
  - Raipur (Siltara & Urla DRI / rolling-mill industrial corridors)

Scientific Integrity Rules:
  - Live CPCB plant-level AQI telemetry is NOT fabricated. Where a live CPCB token is
    unconfigured, baseline emission pressure uses a clearly labeled empirical facility-capacity
    & wind-dispersion proxy flagged `"Live CPCB Telemetry Unavailable — Empirical Proxy"`.
  - All counterfactual outputs carry `"Scenario Simulation — Not an Official Forecast"`.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from data_locations import BY_ID
from nexus.industrial_vulnerability import VERIFIED_FACILITIES
from services.sync_scheduler import load_persisted_twin_state
from services.weather_provider import build_freshness_metadata

SCENARIO_BANNER = "Scenario Simulation — Not an Official Forecast"

INDUSTRIAL_HUBS: dict[str, dict[str, Any]] = {
    "korba": {
        "hub_id": "korba",
        "district_id": "korba",
        "hub_name": "Korba Thermal Power & Coal Belt",
        "corridors": ["NTPC Jamnipali", "Hasdeo West", "Korba East", "BALCO Smelter"],
        "heat_intensity_factor": 1.18,
        "default_temp_c": 37.5,
        "default_wind_kmh": 7.5,
        "base_emission_proxy": 168.0,
        "summary": "Heavy thermal generation + open-cast coal mining cluster with elevated waste-heat UHI and particulate suspension.",
    },
    "raigarh": {
        "hub_id": "raigarh",
        "district_id": "raigarh",
        "hub_name": "Raigarh Sponge-Iron & Steel Belt",
        "corridors": ["JSPL Patrapali", "Tamnar Thermal", "Gharghoda DRI"],
        "heat_intensity_factor": 1.15,
        "default_temp_c": 38.2,
        "default_wind_kmh": 7.0,
        "base_emission_proxy": 162.0,
        "summary": "Sponge-iron rotary kiln & captive thermal belt sensitive to dry pre-monsoon stagnation.",
    },
    "durg": {
        "hub_id": "durg",
        "district_id": "durg",
        "hub_name": "Bhilai–Durg Integrated Steel Belt",
        "corridors": ["SAIL Bhilai Steel Plant", "Borai Industrial Growth Centre"],
        "heat_intensity_factor": 1.10,
        "default_temp_c": 36.8,
        "default_wind_kmh": 9.0,
        "base_emission_proxy": 146.0,
        "summary": "Large integrated coke-oven, blast furnace & urban agglomeration heat-pollution corridor.",
    },
    "raipur": {
        "hub_id": "raipur",
        "district_id": "raipur",
        "hub_name": "Raipur Siltara & Urla Industrial Corridors",
        "corridors": ["Siltara Phase I & II", "Urla Industrial Complex"],
        "heat_intensity_factor": 1.12,
        "default_temp_c": 37.2,
        "default_wind_kmh": 8.5,
        "base_emission_proxy": 154.0,
        "summary": "Dense DRI, ferro-alloy, rolling mill & freight-peri-urban heat island cluster.",
    },
}


def _district_facility_summary(district_id: str) -> list[dict[str, Any]]:
    return [
        {
            "facility_id": f["facility_id"],
            "name": f["name"],
            "category_label": f["category_label"],
            "installed_capacity": f["installed_capacity"],
            "capacity_unit": f["capacity_unit"],
            "provenance_source": f["provenance_source"],
        }
        for f in VERIFIED_FACILITIES
        if f["district_id"] == district_id
    ]


def _get_live_weather_baseline(district_id: str) -> dict[str, Any]:
    persisted = load_persisted_twin_state()
    for row in (persisted or {}).get("districts", []):
        if row.get("district_id") == district_id:
            obs = row.get("observed_state") or {}
            t = obs.get("temperature_2m_max")
            w = obs.get("wind_speed_10m_max")
            if t is not None:
                return {
                    "temp_c": float(t),
                    "wind_kmh": float(w) if w is not None else None,
                    "observed_at": row.get("observed_at"),
                    "source": row.get("data_source") or "Open-Meteo Persisted Twin State",
                    "is_live": bool(row.get("is_live")),
                }
    return {"temp_c": None, "wind_kmh": None, "observed_at": None, "source": None, "is_live": False}


def list_industrial_hubs() -> dict[str, Any]:
    """Return the 4 priority Chhattisgarh industrial hubs with verified facilities and baselines."""
    hubs_out = []
    for hid, cfg in INDUSTRIAL_HUBS.items():
        weather_base = _get_live_weather_baseline(hid)
        hubs_out.append({
            **cfg,
            "verified_facilities": _district_facility_summary(hid),
            "live_weather_baseline": weather_base,
            "cpcb_aqi_status": "Data Unavailable (Empirical Activity Proxy Used)",
        })
    return {
        "disclaimer": SCENARIO_BANNER,
        "hubs": hubs_out,
    }


def _compute_stress_index(temp_c: float, aqi_proxy: float) -> float:
    """Transparent coupled Heat-Pollution Stress Index (0-100 scale)."""
    thermal_component = max(0.0, min(100.0, ((temp_c - 24.0) / 22.0) * 100.0))
    pollution_component = max(0.0, min(100.0, (aqi_proxy / 300.0) * 100.0))
    return round(0.55 * thermal_component + 0.45 * pollution_component, 2)


def run_mitigation_simulation(
    *,
    district_id: str = "korba",
    baseline_temp_c: float | None = None,
    baseline_wind_kmh: float | None = None,
    baseline_aqi_proxy: float | None = None,
    emission_reduction_pct: float = 20.0,
    green_belt_increase_pct: float = 15.0,
    peak_hour_load_shift: bool = False,
) -> dict[str, Any]:
    """Run transparent formula-based What-If mitigation simulation for a Chhattisgarh district."""
    did = district_id.lower().strip()
    if did not in BY_ID:
        raise ValueError(f"Unknown Chhattisgarh district '{district_id}'.")

    hub_cfg = INDUSTRIAL_HUBS.get(did)
    weather_base = _get_live_weather_baseline(did)

    # Resolve physical inputs cleanly (user override > synced twin obs > documented district seasonal baseline)
    base_temp = float(
        baseline_temp_c
        if baseline_temp_c is not None
        else (weather_base["temp_c"] if weather_base["temp_c"] is not None else (hub_cfg["default_temp_c"] if hub_cfg else 35.5))
    )
    base_wind = float(
        baseline_wind_kmh
        if baseline_wind_kmh is not None
        else (weather_base["wind_kmh"] if weather_base["wind_kmh"] is not None else (hub_cfg["default_wind_kmh"] if hub_cfg else 8.5))
    )
    base_wind = max(1.5, min(60.0, base_wind))

    heat_intensity = float(hub_cfg["heat_intensity_factor"]) if hub_cfg else 0.90
    stagnation_factor = max(0.45, min(1.85, 10.0 / max(2.5, base_wind)))

    if baseline_aqi_proxy is not None:
        base_aqi = float(baseline_aqi_proxy)
        aqi_origin = "User-supplied baseline AQI proxy input"
    else:
        raw_proxy = float(hub_cfg["base_emission_proxy"]) if hub_cfg else 98.0
        base_aqi = round(max(35.0, min(420.0, raw_proxy * (0.65 + 0.35 * stagnation_factor))), 1)
        aqi_origin = "Data Unavailable (Live CPCB Telemetry Absent) — Empirical hub stagnation proxy used"

    em_pct = max(0.0, min(50.0, float(emission_reduction_pct)))
    gb_pct = max(0.0, min(30.0, float(green_belt_increase_pct)))

    # 1. Localized UHI Temperature Delta (°C): evapotranspiration/shading + haze reduction + peak thermal shift
    gb_cooling = 0.055 * gb_pct * (stagnation_factor ** 0.20)
    em_cooling = 0.008 * em_pct * heat_intensity
    shift_cooling = 0.45 * heat_intensity if peak_hour_load_shift else 0.0
    uhi_delta_c = round(-min(3.5, gb_cooling + em_cooling + shift_cooling), 2)
    sim_temp = round(base_temp + uhi_delta_c, 2)

    # 2. AQI Proxy Improvement Range (%)
    mid_imp_pct = (0.72 * em_pct) + (0.28 * gb_pct) + (4.5 if peak_hour_load_shift else 0.0)
    mid_imp_pct = min(65.0, max(0.0, mid_imp_pct))
    low_imp_pct = round(max(0.0, mid_imp_pct * 0.85), 1)
    high_imp_pct = round(min(70.0, mid_imp_pct * 1.15), 1)

    sim_aqi_mid = round(max(20.0, base_aqi * (1.0 - mid_imp_pct / 100.0)), 1)
    sim_aqi_best = round(max(20.0, base_aqi * (1.0 - high_imp_pct / 100.0)), 1)
    sim_aqi_conservative = round(max(20.0, base_aqi * (1.0 - low_imp_pct / 100.0)), 1)

    # 3. Coupled Heat-Pollution Stress Index
    base_stress = _compute_stress_index(base_temp, base_aqi)
    sim_stress = _compute_stress_index(sim_temp, sim_aqi_mid)
    stress_reduction_pts = round(base_stress - sim_stress, 2)
    stress_reduction_pct = round((stress_reduction_pts / max(1e-6, base_stress)) * 100.0, 1)

    now_utc = datetime.now(timezone.utc).isoformat()
    freshness = build_freshness_metadata(
        source="Industry–Climate–Mitigation Empirical Twin Simulator",
        data_type="simulated",
        observed_at=weather_base.get("observed_at") or now_utc,
        retrieved_at_utc=now_utc,
        valid_time="counterfactual_what_if",
        is_live=False,
        is_stale=False,
        fallback_used=False,
        status="simulated",
        spatial_resolution="Industrial Hub / District Centroid Empirical Model",
        missing_pct=0.0 if baseline_aqi_proxy is not None else 25.0,
        reliability_grade="D",
    )

    return {
        "disclaimer": SCENARIO_BANNER,
        "district_id": did,
        "district_name": BY_ID[did]["name"],
        "is_priority_hub": hub_cfg is not None,
        "hub_name": hub_cfg["hub_name"] if hub_cfg else f"{BY_ID[did]['name']} District Corridor",
        "verified_facilities": _district_facility_summary(did),
        "inputs": {
            "baseline_temp_c": round(base_temp, 2),
            "baseline_wind_kmh": round(base_wind, 2),
            "baseline_aqi_proxy": round(base_aqi, 1),
            "emission_reduction_pct": em_pct,
            "green_belt_increase_pct": gb_pct,
            "peak_hour_load_shift": bool(peak_hour_load_shift),
        },
        "before": {
            "temperature_c": round(base_temp, 2),
            "aqi_proxy": round(base_aqi, 1),
            "heat_pollution_stress_index": base_stress,
        },
        "after": {
            "temperature_c": sim_temp,
            "aqi_proxy_mid": sim_aqi_mid,
            "aqi_proxy_range": [sim_aqi_best, sim_aqi_conservative],
            "heat_pollution_stress_index": sim_stress,
        },
        "impacts": {
            "uhi_temperature_delta_c": uhi_delta_c,
            "aqi_improvement_pct_range": [low_imp_pct, high_imp_pct],
            "aqi_improvement_mid_pct": round(mid_imp_pct, 1),
            "stress_index_delta": round(-stress_reduction_pts, 2),
            "stress_reduction_pct": stress_reduction_pct,
            "component_cooling_c": {
                "green_belt_evapotranspiration": round(-gb_cooling, 3),
                "emission_haze_reduction": round(-em_cooling, 3),
                "peak_hour_load_shift": round(-shift_cooling, 3),
            },
        },
        "methodology": {
            "uhi_equation": "dT_UHI = -(0.055 * green_belt_pct * (10/wind)^0.2 + 0.008 * emission_pct * hub_intensity + 0.45 * hub_intensity * peak_shift)",
            "aqi_equation": "AQI_imp_pct = (0.72 * emission_pct + 0.28 * green_belt_pct + 4.5 * peak_shift) with +/-15% dispersion uncertainty band",
            "stress_equation": "Stress = 0.55 * norm(Temp, 24..46°C) + 0.45 * norm(AQI_proxy, 0..300)",
            "weather_baseline_origin": weather_base["source"] if weather_base["temp_c"] is not None else "Seasonal hub reference (user overridable)",
            "aqi_baseline_origin": aqi_origin,
        },
        "data_freshness": freshness,
    }
