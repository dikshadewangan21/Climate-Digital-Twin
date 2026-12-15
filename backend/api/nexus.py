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


@router.get("/overview")
async def get_nexus_overview() -> dict[str, Any]:
    ind = compute_industrial_vulnerability()
    ag = compute_agricultural_stress_assessment()
    wat = compute_shared_water_stress()
    cmp_risk = compute_compound_nexus_risk()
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
    }


@router.get("/industrial")
async def get_industrial_vulnerability() -> dict[str, Any]:
    return compute_industrial_vulnerability()


@router.get("/agricultural")
async def get_agricultural_stress() -> dict[str, Any]:
    return compute_agricultural_stress_assessment()


@router.get("/water-stress")
async def get_water_stress() -> dict[str, Any]:
    return compute_shared_water_stress()


@router.get("/compound-risk")
async def get_compound_nexus_risk() -> dict[str, Any]:
    return compute_compound_nexus_risk()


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
