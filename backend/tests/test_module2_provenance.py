"""
Module 2 Automated Tests: Data Quality & Provenance Engine.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from main import app
from services.weather_provider import build_freshness_metadata


def test_build_freshness_metadata_includes_module2_fields():
    live_meta = build_freshness_metadata(
        source="Open-Meteo Forecast API",
        data_type="observation",
        observed_at="2026-12-18T12:00:00+05:30",
        retrieved_at_utc="2026-12-18T06:35:00+00:00",
        valid_time="2026-12-18T12:00:00+05:30",
        is_live=True,
        is_stale=False,
        fallback_used=False,
    )
    for key in (
        "source",
        "data_type",
        "spatial_resolution",
        "last_updated",
        "missing_pct",
        "reliability_grade",
    ):
        assert key in live_meta
    assert live_meta["reliability_grade"] == "A"
    assert live_meta["missing_pct"] == 0.0

    unavail_meta = build_freshness_metadata(
        source="CPCB AQI Telemetry",
        data_type="observation",
        observed_at=None,
        retrieved_at_utc=None,
        valid_time=None,
        is_live=False,
        status="unavailable",
        missing_pct=100.0,
    )
    assert unavail_meta["reliability_grade"] == "D"
    assert unavail_meta["missing_pct"] == 100.0


def test_provenance_quality_summary_and_twin3d_fields():
    with TestClient(app) as client:
        res = client.get("/api/provenance/quality-summary")
        assert res.status_code == 200
        body = res.json()

        assert body["total_districts"] == 33
        assert body["statewide_reliability_grade"] in {"A", "B", "C", "D"}
        assert len(body["districts"]) == 33
        assert len(body["datasets"]) >= 5
        assert len(body["grading_rubric"]) == 4

        first = body["districts"][0]
        for k in (
            "district_id",
            "district_name",
            "source",
            "data_type",
            "spatial_resolution",
            "last_updated",
            "missing_pct",
            "reliability_grade",
        ):
            assert k in first

        # Verify 3D twin state districts also expose Module 2 provenance metadata
        snap = client.get("/api/twin3d/state", params={"mode": "live"})
        assert snap.status_code == 200
        snap_body = snap.json()
        assert len(snap_body["districts"]) == 33
        prov = snap_body["districts"][0]["provenance"]
        for k in ("spatial_resolution", "last_updated", "missing_pct", "reliability_grade"):
            assert k in prov
