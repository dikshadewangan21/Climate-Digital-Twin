"""
Module 2 API Router: Data Quality & Provenance Engine.
"""

from __future__ import annotations

from fastapi import APIRouter

from services.provenance_quality import compute_provenance_quality_summary

router = APIRouter(prefix="/api/provenance", tags=["Data Quality & Provenance"])


@router.get("/quality-summary")
def get_provenance_quality_summary():
    """Return 33-district data quality grades (A-D), missingness metrics, and dataset provenance."""
    return compute_provenance_quality_summary()
