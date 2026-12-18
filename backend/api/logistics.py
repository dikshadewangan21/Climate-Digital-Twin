"""
Module 5 API Router: Climate-Risk Mobility & Logistics Layer.
"""

from __future__ import annotations

from fastapi import APIRouter

from services.corridor_risk import evaluate_logistics_corridors

router = APIRouter(prefix="/api/logistics", tags=["Mobility & Logistics Risk"])


@router.get("/corridors")
def get_logistics_corridors():
    """Evaluate major Chhattisgarh transit/freight corridors against live & 24h weather hazards."""
    return evaluate_logistics_corridors()
