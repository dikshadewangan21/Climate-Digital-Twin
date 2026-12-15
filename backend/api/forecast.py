"""Modular forecast router exposing ST-GNN+LSTM probabilistic and multi-model forecasts."""

from __future__ import annotations

from fastapi import APIRouter, Query

from api.compat import get_district_forecast

router = APIRouter(prefix="/api/v2", tags=["v2 forecast"])


@router.get("/forecast")
def forecast_v2(
    district: str = Query("raipur", description="District ID"),
    days: int = Query(7, ge=1, le=14),
):
    """Backward-compatible forecast delegation."""
    return get_district_forecast(district=district, days=days)
