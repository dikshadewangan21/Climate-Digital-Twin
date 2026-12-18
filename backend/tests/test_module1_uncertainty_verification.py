"""
Module 1 Tests — Uncertainty-Aware Forecast & Rainfall Regime Verification:
  - Monotone exceedance probabilities (>15mm >= >35mm >= >64.5mm) & explicit methodology metadata
  - Alembic 0003 nullable column compatibility + Brier score calculation on verification
  - Light vs moderate vs heavy rainfall regime aggregation without fabricating live rows
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

os.environ.setdefault("ENABLE_BACKGROUND_SYNC", "false")

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from db.models import ForecastRecord, ForecastVerification
from db.session import get_db, init_db_schema
from main import app
from services.forecast_verifier import get_verification_summary, verify_due_forecasts
from services.rain_reliability import classify_rain_regime, compute_rain_exceedance_probs

IST = timezone(timedelta(hours=5, minutes=30))


def test_rain_exceedance_probabilities_monotone_and_bounded():
    # Dry day
    dry = compute_rain_exceedance_probs(0.0, 0.0, 0.0)
    assert 0.0 <= dry["gt_64_5mm"] <= dry["gt_35mm"] <= dry["gt_15mm"] <= 0.01

    # Heavy monsoon spread
    wet = compute_rain_exceedance_probs(2.0, 12.0, 30.0)
    assert wet["gt_15mm"] > 0.35
    assert 0.0 < wet["gt_35mm"] < wet["gt_15mm"]
    assert 0.0 <= wet["gt_64_5mm"] <= wet["gt_35mm"]
    assert isinstance(wet["plain_language_summary"], str) and len(wet["plain_language_summary"]) > 15

    assert classify_rain_regime(0.5) == "light"
    assert classify_rain_regime(7.5) == "moderate"
    assert classify_rain_regime(22.0) == "heavy"


def test_module1_api_endpoints_and_brier_regime_verification():
    init_db_schema()
    yesterday = (datetime.now(IST).date() - timedelta(days=1)).isoformat()
    issue_day = (datetime.now(IST).date() - timedelta(days=2)).isoformat()

    with get_db() as db:
        rec = ForecastRecord(
            district_id="bastar",
            created_at_utc=datetime.now(timezone.utc).isoformat(),
            created_date=issue_day,
            target_date=yesterday,
            horizon_days=1,
            model_name="TEST_MODULE1_BRIER",
            model_version="test_m1",
            predicted_json=json.dumps({"temperature_2m_max": 29.0, "precipitation_sum": 18.0}),
            intervals_json=json.dumps({
                "tmax": {"p10": 27.0, "p50": 29.0, "p90": 31.0},
                "rainfall": {"p10": 4.0, "p50": 18.0, "p90": 38.0},
            }),
        )
        db.add(rec)
        db.flush()
        fid = rec.id

    try:
        obs = {
            "bastar": {
                issue_day: {"temperature_2m_max": 28.5, "precipitation_sum": 8.0, "obs_source": "test"},
                yesterday: {"temperature_2m_max": 29.3, "precipitation_sum": 22.0, "obs_source": "test"},
            }
        }
        v_res = verify_due_forecasts(external_obs_lookup=obs)
        assert v_res["verified_now"] >= 1

        with get_db() as db:
            from sqlalchemy import select
            row = db.scalar(select(ForecastVerification).where(ForecastVerification.forecast_id == fid))
            assert row is not None
            assert row.rain_regime == "heavy"
            assert row.rain_brier_15mm is not None and 0.0 <= row.rain_brier_15mm <= 1.0
            assert row.rain_brier_35mm is not None and 0.0 <= row.rain_brier_35mm <= 1.0
            assert row.rain_brier_64_5mm is not None and 0.0 <= row.rain_brier_64_5mm <= 1.0

        summary = get_verification_summary()
        assert any(r["rain_regime"] == "heavy" for r in summary.get("by_rain_regime", []))
    finally:
        with get_db() as db:
            obj = db.get(ForecastRecord, fid)
            if obj is not None:
                db.delete(obj)

    with TestClient(app) as client:
        r_fc = client.get("/api/forecast/research?district=raipur")
        assert r_fc.status_code == 200
        d_fc = r_fc.json()
        assert "exceedance_methodology" in d_fc
        assert all("rainfall_exceedance_probs" in h for h in d_fc["horizons"])

        r_reg = client.get("/api/verification/rainfall-regimes")
        assert r_reg.status_code == 200
        d_reg = r_reg.json()
        assert "exceedance_methodology" in d_reg
        assert "standard_additive_cqr" in d_reg["locked_test_regime_benchmark"]
