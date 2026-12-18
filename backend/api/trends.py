"""
Module 6 API Router: Long-Term Climate Anomaly & Statistical Trend Engine.

Note: Route `/summary` is declared before `/{district_id}` so FastAPI matches
`/api/analytics/trends/summary` statically without treating `summary` as a district id.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from services.climate_trends import (
    get_all_districts_trends_summary,
    get_district_climate_trends,
)

router = APIRouter(prefix="/api/analytics/trends", tags=["Climate Trends & Extremes"])


@router.get("/summary")
def get_trends_summary():
    """Return 33-district Mann-Kendall trend tests, Sen's Slopes, and ETCCDI extreme indices."""
    return get_all_districts_trends_summary()


@router.get("/{district_id}")
def get_trends_for_district(district_id: str):
    """Return detailed annual/seasonal trends, SPI trajectory, and ETCCDI extremes for one district."""
    try:
        return get_district_climate_trends(district_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
