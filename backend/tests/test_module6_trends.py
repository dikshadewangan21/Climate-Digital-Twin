"""
Module 6 Automated Tests: Long-Term Climate Anomaly & Statistical Trend Engine.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from main import app


def test_trends_summary_and_district_mann_kendall_etccdi():
    with TestClient(app) as client:
        res_sum = client.get("/api/analytics/trends/summary")
        assert res_sum.status_code == 200
        s_body = res_sum.json()

        assert s_body["total_districts"] == 33
        assert len(s_body["districts"]) == 33
        assert "not a 30-year WMO climate normal" in s_body["baseline_note"]
        assert "reliability_grade" in s_body

        first = s_body["districts"][0]
        for key in (
            "tmax_tau",
            "tmax_p_value",
            "tmax_sens_slope_per_decade_c",
            "tmax_trend_direction",
            "rain_tau",
            "rain_sens_slope_per_decade_mm",
            "mean_cdd_days",
            "mean_cwd_days",
            "mean_r20mm_days",
            "mean_r64_5mm_days",
        ):
            assert key in first
        assert first["tmax_trend_direction"] in {"increasing", "decreasing", "no significant trend"}

        res_dist = client.get("/api/analytics/trends/raipur")
        assert res_dist.status_code == 200
        d_body = res_dist.json()
        assert d_body["district_id"] == "raipur"
        assert "not a 30-year WMO climate normal" in d_body["baseline_note"]
        assert len(d_body["annual_series"]) >= 8
        assert len(d_body["monthly_spi_series"]) >= 24
        for s_name in ("DJF", "MAM", "JJAS", "ON"):
            assert s_name in d_body["seasonal_trends"]

        res_missing = client.get("/api/analytics/trends/invalid_district")
        assert res_missing.status_code == 404
