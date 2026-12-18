"""
Module 3 Automated Tests: Industry–Climate–Mitigation Digital Twin Simulator.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from main import app


def test_mitigation_hubs_and_simulation_monotonicity():
    with TestClient(app) as client:
        hubs_res = client.get("/api/simulate/mitigation/hubs")
        assert hubs_res.status_code == 200
        hubs_body = hubs_res.json()
        assert hubs_body["disclaimer"] == "Scenario Simulation — Not an Official Forecast"
        hub_ids = {h["hub_id"] for h in hubs_body["hubs"]}
        assert {"korba", "raigarh", "durg", "raipur"}.issubset(hub_ids)

        # Low-mitigation scenario vs high-mitigation scenario
        low_res = client.post(
            "/api/simulate/mitigation",
            json={
                "district_id": "korba",
                "baseline_temp_c": 41.0,
                "baseline_wind_kmh": 6.0,
                "emission_reduction_pct": 0.0,
                "green_belt_increase_pct": 0.0,
                "peak_hour_load_shift": False,
            },
        )
        assert low_res.status_code == 200
        low_data = low_res.json()
        assert low_data["disclaimer"] == "Scenario Simulation — Not an Official Forecast"
        assert low_data["impacts"]["uhi_temperature_delta_c"] == 0.0
        assert low_data["data_freshness"]["data_type"] == "simulated"
        assert "Data Unavailable" in low_data["methodology"]["aqi_baseline_origin"]

        high_res = client.post(
            "/api/simulate/mitigation",
            json={
                "district_id": "korba",
                "baseline_temp_c": 41.0,
                "baseline_wind_kmh": 6.0,
                "emission_reduction_pct": 50.0,
                "green_belt_increase_pct": 30.0,
                "peak_hour_load_shift": True,
            },
        )
        assert high_res.status_code == 200
        high_data = high_res.json()
        assert high_data["impacts"]["uhi_temperature_delta_c"] < -1.5
        assert high_data["after"]["temperature_c"] < low_data["after"]["temperature_c"]
        assert high_data["after"]["heat_pollution_stress_index"] < low_data["before"]["heat_pollution_stress_index"]
        lo_aqi, hi_aqi = high_data["impacts"]["aqi_improvement_pct_range"]
        assert 0.0 < lo_aqi < hi_aqi

        # Reject out-of-range slider bounds
        bad_res = client.post(
            "/api/simulate/mitigation",
            json={"district_id": "korba", "emission_reduction_pct": 85.0},
        )
        assert bad_res.status_code == 422
