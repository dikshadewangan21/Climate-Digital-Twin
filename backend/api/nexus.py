"""
FastAPI Router for Climate–Industry–Agriculture Nexus Modules (Phase 2).

Exposes verified endpoints under `/api/nexus/*` for:
  - Industrial Climate Vulnerability
  - Crop-Stage-Aware Agricultural Stress
  - Shared Industrial–Agricultural Water Stress
  - Probabilistic Compound Nexus Risk
  - Climate Adaptation & Sensitivity Scenarios
  - Phase 2 Nexus Experiment Results & Sector Ablations
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, Field

from nexus.adaptation_simulator import simulate_adaptation_scenario
from nexus.agricultural_stress import compute_agricultural_stress_assessment
from nexus.compound_nexus_risk import compute_compound_nexus_risk
from nexus.industrial_vulnerability import compute_industrial_vulnerability
from nexus.water_stress_nexus import compute_shared_water_stress
from services.soil_moisture_service import get_latest_soil_moisture_map
from weather_service import live_weather_all_33

router = APIRouter(prefix="/api/nexus", tags=["Climate-Industry-Agriculture Nexus"])

ROOT_DIR = Path(__file__).resolve().parents[2]
NEXUS_RESULTS_JSON = ROOT_DIR / "research" / "results" / "nexus_experiments_results.json"


class AdaptationScenarioRequest(BaseModel):
    temp_delta_c: float = Field(default=1.5, ge=-1.0, le=4.0)
    rain_delta_pct: float = Field(default=-15.0, ge=-45.0, le=30.0)
    soil_moisture_stress_pct: float = Field(default=-10.0, ge=-40.0, le=20.0)
    irrigation_efficiency_gain_pct: float = Field(default=20.0, ge=0.0, le=45.0)
    industrial_recycling_gain_pct: float = Field(default=25.0, ge=0.0, le=50.0)
    reservoir_storage_factor: float = Field(default=1.0, ge=0.65, le=1.25)


def _live_nexus_context() -> dict[str, Any]:
    """Retrieve genuine current Open-Meteo + latest persisted soil moisture context per district."""
    try:
        batch = live_weather_all_33(past_days=1, forecast_days=1, include_hourly=False)
    except Exception:
        batch = {}
    sm_map = get_latest_soil_moisture_map()
    by_dist: dict[str, dict[str, Any]] = {}
    live_n = 0
    obs_at = None
    for did, p in batch.items():
        cur = p.get("current") or {}
        is_live = bool(p.get("is_live", False)) and not bool(p.get("fallback_used", False))
        if is_live:
            live_n += 1
            if obs_at is None:
                obs_at = p.get("observed_at")
        sm = sm_map.get(did)
        by_dist[did] = {
            "current_temp_c": cur.get("temperature_2m"),
            "current_rain_mm": cur.get("precipitation"),
            "observed_at": p.get("observed_at"),
            "is_live": is_live,
            "soil_moisture_0_to_7cm": sm.get("soil_moisture_0_to_7cm") if sm else None,
            "soil_moisture_date": sm.get("observed_date") if sm else None,
        }
    return {
        "live_districts": live_n,
        "observed_at": obs_at,
        "is_live": live_n > 0,
        "source": "Open-Meteo Live Forecast API + Persistent Soil Moisture",
        "by_district": by_dist,
    }


@router.get("/overview")
async def get_nexus_overview() -> dict[str, Any]:
    ind = compute_industrial_vulnerability()
    ag = compute_agricultural_stress_assessment()
    wat = compute_shared_water_stress()
    cmp_risk = compute_compound_nexus_risk()
    ctx = await asyncio.to_thread(_live_nexus_context)
    return {
        "title": "AI-Driven Multi-Sector Climate Digital Twin: Chhattisgarh Industry–Agriculture–Water Nexus",
        "coverage_districts": 33,
        "verified_facilities": ind["total_verified_facilities"],
        "top_industrial_hotspot": ind["facilities"][0] if ind["facilities"] else None,
        "top_agricultural_hotspot": ag["districts"][0] if ag["districts"] else None,
        "top_water_stress_hotspot": wat["districts"][0] if wat["districts"] else None,
        "top_compound_hotspot": cmp_risk["districts"][0] if cmp_risk["districts"] else None,
        "cgwb_2024": wat["cgwb_2024_groundwater"],
        "regime_comparison": wat["regime_comparison"],
        "live_atmospheric_context": {
            "live_districts": ctx["live_districts"],
            "observed_at": ctx["observed_at"],
            "is_live": ctx["is_live"],
            "source": ctx["source"],
        },
        "module_freshness": {
            "industrial": ind.get("data_freshness"),
            "agricultural": ag.get("data_freshness"),
            "water_stress": wat.get("data_freshness"),
            "compound_risk": cmp_risk.get("data_freshness"),
        },
    }


@router.get("/industrial")
async def get_industrial_vulnerability() -> dict[str, Any]:
    base = compute_industrial_vulnerability()
    ctx = await asyncio.to_thread(_live_nexus_context)
    facs = [
        {**f, "live_weather_context": ctx["by_district"].get(f["district_id"])}
        for f in base["facilities"]
    ]
    return {
        **base,
        "facilities": facs,
        "live_weather_overlay": {
            "is_live": ctx["is_live"],
            "observed_at": ctx["observed_at"],
            "note": "Live weather overlay shown separately from static capacity/H-E-S-AC vulnerability scores.",
        },
    }


@router.get("/agricultural")
async def get_agricultural_stress() -> dict[str, Any]:
    base = compute_agricultural_stress_assessment()
    ctx = await asyncio.to_thread(_live_nexus_context)
    dists = [
        {**d, "live_weather_context": ctx["by_district"].get(d["district_id"])}
        for d in base["districts"]
    ]
    return {
        **base,
        "districts": dists,
        "live_weather_overlay": {
            "is_live": ctx["is_live"],
            "observed_at": ctx["observed_at"],
            "note": "Current ambient temp/rainfall/soil moisture shown alongside Kharif baseline.",
        },
    }


@router.get("/water-stress")
async def get_water_stress() -> dict[str, Any]:
    return compute_shared_water_stress()


@router.get("/compound-risk")
async def get_compound_nexus_risk() -> dict[str, Any]:
    base = compute_compound_nexus_risk()
    ctx = await asyncio.to_thread(_live_nexus_context)
    dists = [
        {**d, "live_weather_context": ctx["by_district"].get(d["district_id"])}
        for d in base["districts"]
    ]
    return {
        **base,
        "districts": dists,
        "live_weather_overlay": {
            "is_live": ctx["is_live"],
            "observed_at": ctx["observed_at"],
        },
    }


@router.post("/adaptation/simulate")
async def run_adaptation_scenario(req: AdaptationScenarioRequest) -> dict[str, Any]:
    return simulate_adaptation_scenario(
        temp_delta_c=req.temp_delta_c,
        rain_delta_pct=req.rain_delta_pct,
        soil_moisture_stress_pct=req.soil_moisture_stress_pct,
        irrigation_efficiency_gain_pct=req.irrigation_efficiency_gain_pct,
        industrial_recycling_gain_pct=req.industrial_recycling_gain_pct,
        reservoir_storage_factor=req.reservoir_storage_factor,
    )


@router.get("/experiments")
async def get_nexus_experiments() -> dict[str, Any]:
    if not NEXUS_RESULTS_JSON.exists():
        return {"status": "not_yet_executed", "message": "Run evaluation.run_nexus_experiments to generate Phase 2 Nexus experimental tables."}
    return json.loads(NEXUS_RESULTS_JSON.read_text(encoding="utf-8"))
