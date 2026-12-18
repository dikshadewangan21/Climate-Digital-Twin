"""
Module 3 API Router: Industry–Climate–Mitigation Digital Twin Simulator.
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from services.mitigation_simulator import (
    list_industrial_hubs,
    run_mitigation_simulation,
)

router = APIRouter(prefix="/api/simulate", tags=["Mitigation Digital Twin Simulator"])


class MitigationRequest(BaseModel):
    district_id: str = Field(default="korba", description="Chhattisgarh district id (priority hubs: korba, raigarh, durg, raipur)")
    baseline_temp_c: Optional[float] = Field(default=None, ge=5.0, le=55.0)
    baseline_wind_kmh: Optional[float] = Field(default=None, ge=0.0, le=120.0)
    baseline_aqi_proxy: Optional[float] = Field(default=None, ge=10.0, le=500.0)
    emission_reduction_pct: float = Field(default=20.0, ge=0.0, le=50.0)
    green_belt_increase_pct: float = Field(default=15.0, ge=0.0, le=30.0)
    peak_hour_load_shift: bool = Field(default=False)


@router.get("/mitigation/hubs")
def get_mitigation_hubs():
    """Return Chhattisgarh priority industrial hubs (Korba, Raigarh, Bhilai-Durg, Raipur Siltara/Urla)."""
    return list_industrial_hubs()


@router.post("/mitigation")
def post_mitigation_simulation(payload: MitigationRequest):
    """Run transparent formula-based industrial mitigation What-If simulation."""
    try:
        return run_mitigation_simulation(
            district_id=payload.district_id,
            baseline_temp_c=payload.baseline_temp_c,
            baseline_wind_kmh=payload.baseline_wind_kmh,
            baseline_aqi_proxy=payload.baseline_aqi_proxy,
            emission_reduction_pct=payload.emission_reduction_pct,
            green_belt_increase_pct=payload.green_belt_increase_pct,
            peak_hour_load_shift=payload.peak_hour_load_shift,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
