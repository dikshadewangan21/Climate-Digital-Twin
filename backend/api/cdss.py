"""
FastAPI Router for Climate Decision-Support System (CDSS).

Endpoints:
  - GET /api/cdss/state-overview
  - GET /api/cdss/district/{district_id}
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from services.decision_support import get_cdss_district_brief, get_cdss_state_overview

router = APIRouter(prefix="/api/cdss", tags=["Climate Decision-Support System (CDSS)"])


@router.get("/state-overview")
def cdss_state_overview() -> dict[str, Any]:
    """Return unified 33-district 5-domain risk ranking and 7-question decision briefs."""
    return get_cdss_state_overview()


@router.get("/district/{district_id}")
def cdss_district_brief(district_id: str) -> dict[str, Any]:
    """Return full 7-question Climate Decision-Support brief and role-based actions for a district."""
    return get_cdss_district_brief(district_id)
