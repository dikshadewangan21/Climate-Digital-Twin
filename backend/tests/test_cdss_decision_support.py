"""
Automated Tests for Climate Decision-Support System (CDSS).

Verifies:
  1. NOAA Rothfusz Heat Index strict valid-domain enforcement (T >= 27°C, RH >= 40%).
  2. Unified 33-district 5-domain risk evaluation (Heat, Rain/Flood, Drought, Agri, Industrial).
  3. Complete 7-question decision briefs and 4-role action playbooks via FastAPI endpoints.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from main import app
from services.decision_support import compute_heat_index_c


def test_rothfusz_heat_index_domain_validity():
    # Below 27°C or below 40% RH must not extrapolate unvalidated Rothfusz values
    cool = compute_heat_index_c(24.0, 65.0)
    assert cool["heat_index_valid"] is False
    assert cool["heat_index_c"] is None

    dry_hot = compute_heat_index_c(42.0, 20.0)
    assert dry_hot["heat_index_valid"] is False
    assert dry_hot["heat_index_c"] is None

    # Humid summer extreme (40°C, 50% RH -> severe heat stress)
    humid_hot = compute_heat_index_c(40.0, 50.0)
    assert humid_hot["heat_index_valid"] is True
    assert humid_hot["heat_index_c"] >= 48.0
    assert humid_hot["category"] in ("Danger", "Extreme Danger")

    missing = compute_heat_index_c(35.0, None)
    assert missing["heat_index_valid"] is False
    assert missing["heat_index_c"] is None


def test_cdss_state_overview_and_district_brief():
    with TestClient(app) as client:
        res = client.get("/api/cdss/state-overview")
        assert res.status_code == 200
        body = res.json()
        assert body["total_districts"] == 33
        assert len(body["districts"]) == 33
        assert sum(body["alert_tier_counts"].values()) == 33
        assert "source" in body and "is_live" in body

        # Spot-check Korba industrial corridor district brief
        d_res = client.get("/api/cdss/district/korba")
        assert d_res.status_code == 200
        dbrief = d_res.json()["district_brief"]
        assert dbrief["district_id"] == "korba"
        assert set(dbrief["risk_domains"].keys()) == {
            "heat_risk",
            "rain_flood_risk",
            "drought_risk",
            "agricultural_risk",
            "industrial_risk",
        }
        brief = dbrief["seven_questions_brief"]
        for qk in (
            "q1_what_is_happening",
            "q2_affected_scope",
            "q3_who_is_vulnerable",
            "q4_what_could_happen_next",
            "q5_impact_severity",
            "q6_practical_actions",
            "q7_prediction_reliability",
        ):
            assert qk in brief

        assert brief["q3_who_is_vulnerable"]["facility_count"] >= 1
        actions = brief["q6_practical_actions"]
        for role in ("citizens_public", "farmers_agriculture", "industry_workers", "district_administration"):
            assert len(actions[role]) >= 1
        assert "NOT a river-gauge hydrodynamic flood forecast" in brief["q5_impact_severity"]["flood_disclaimer"]
