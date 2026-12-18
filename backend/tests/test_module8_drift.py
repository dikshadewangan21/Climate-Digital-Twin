"""
Module 8 Automated Tests: Seasonal Model Drift Monitor.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from main import app


def test_verification_drift_endpoint_and_threshold_flagging():
    with TestClient(app) as client:
        # Permissive threshold -> should remain nominal across DJF, MAM, JJAS, ON
        res_ok = client.get(
            "/api/verification/drift",
            params={"mae_threshold_c": 2.5, "picp_min_pct": 70.0},
        )
        assert res_ok.status_code == 200
        b_ok = res_ok.json()
        assert len(b_ok["seasons"]) == 4
        codes = [s["season_code"] for s in b_ok["seasons"]]
        assert codes == ["DJF", "MAM", "JJAS", "ON"]
        assert b_ok["drift_detected"] is False
        assert "reliability_grade" in b_ok

        # Strict PICP floor above calibrated seasonal coverage -> should raise drift alert
        res_alert = client.get(
            "/api/verification/drift",
            params={"picp_min_pct": 90.0},
        )
        assert res_alert.status_code == 200
        b_al = res_alert.json()
        assert b_al["drift_detected"] is True
        assert b_al["status"] == "DRIFT_ALERT"
        assert any(s["drift_flag"] for s in b_al["seasons"])
