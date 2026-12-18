"""
Module 5 Automated Tests: Climate-Risk Mobility & Logistics Layer.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from main import app


def test_logistics_corridors_endpoint_returns_chhattisgarh_trunks():
    with TestClient(app) as client:
        res = client.get("/api/logistics/corridors")
        assert res.status_code == 200
        body = res.json()

        corridor_ids = {c["corridor_id"] for c in body["corridors"]}
        assert {
            "raipur-bilaspur-korba",
            "raipur-durg-rajnandgaon",
            "raipur-jagdalpur",
        }.issubset(corridor_ids)

        for c in body["corridors"]:
            assert c["risk_tier"] in {"Low", "Moderate", "High"}
            assert 0.0 <= c["current_risk_score"] <= 100.0
            assert 0.0 <= c["peak_24h_risk_score"] <= 100.0
            assert len(c["safe_travel_windows"]) >= 1
            assert len(c["waypoints"]) >= 3
            assert len(c["hourly_timeline"]) >= 12
            assert "reliability_grade" in body
