"""
Module 7 Automated Tests: Historical Extreme Event Replay Engine.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from main import app


def test_historical_event_replay_catalog_and_day_by_day_reconstruction():
    with TestClient(app) as client:
        res_list = client.get("/api/replay/events")
        assert res_list.status_code == 200
        body = res_list.json()

        assert body["total_events"] >= 6
        cats = {e["category"] for e in body["events"]}
        assert {"heatwave", "heavy_rain", "dry_spell"}.issubset(cats)

        first_id = body["events"][0]["event_id"]
        res_detail = client.get(f"/api/replay/event/{first_id}")
        assert res_detail.status_code == 200
        d = res_detail.json()

        assert d["episode_metrics"]["days_replayed"] >= 5
        assert 0.0 <= d["episode_metrics"]["tmax_p10_p90_coverage_pct"] <= 100.0
        assert 0.0 <= d["episode_metrics"]["rain_p10_p90_coverage_pct"] <= 100.0

        day0 = d["daily_replay"][0]
        for k in (
            "date",
            "obs_tmax_c",
            "pred_tmax_p10",
            "pred_tmax_p50",
            "pred_tmax_p90",
            "obs_rain_mm",
            "pred_rain_p50",
            "risk_flags",
            "compound_risk_score",
        ):
            assert k in day0
        assert day0["pred_tmax_p10"] <= day0["pred_tmax_p50"] <= day0["pred_tmax_p90"]

        res_404 = client.get("/api/replay/event/nonexistent_event_xyz")
        assert res_404.status_code == 404
