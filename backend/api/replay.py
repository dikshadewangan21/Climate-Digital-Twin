"""
Module 7 API Router: Historical Extreme Event Replay Engine.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from services.event_replay import list_replay_events, replay_historical_event

router = APIRouter(prefix="/api/replay", tags=["Historical Extreme Event Replay"])


@router.get("/events")
def get_replay_events():
    """List detected extreme heatwave, heavy-rain, and dry-spell episodes from 2024-2026 test archive."""
    return list_replay_events()


@router.get("/event/{event_id}")
def get_replay_event_detail(event_id: str):
    """Reconstruct causal day-by-day observed vs P10/P50/P90 forecasts and compound risk flags."""
    try:
        return replay_historical_event(event_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
