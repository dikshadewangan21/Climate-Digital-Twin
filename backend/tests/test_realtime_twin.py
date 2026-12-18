"""
Real-Time Data Integration, Provenance, Alignment, Persistence, and Verification Tests
for ClimateTwin AI (Section 12).
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest
from fastapi.testclient import TestClient

# Disable background scheduler auto-task during unit test module import unless triggered explicitly
os.environ.setdefault("ENABLE_BACKGROUND_SYNC", "false")

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import main  # noqa: E402
import weather_service  # noqa: E402
from data_locations import DISTRICTS  # noqa: E402
from db.session import init_db_schema  # noqa: E402
from services.enkf_validator import compute_aligned_24h_observation, validate_and_mask_enkf_observations  # noqa: E402
from services.forecast_verifier import (  # noqa: E402
    get_verification_summary,
    save_forecasts_to_db,
    verify_due_forecasts,
)
from services.soil_moisture_service import get_latest_soil_moisture_map, store_nwp_soil_analysis_from_batch  # noqa: E402
from services.sync_scheduler import acquire_db_lock, execute_sync_cycle, release_db_lock  # noqa: E402

client = TestClient(main.app)


def test_all_33_district_coordinates_present():
    assert len(DISTRICTS) == 33
    for d in DISTRICTS:
        assert 17.5 <= float(d["lat"]) <= 24.5
        assert 79.5 <= float(d["lon"]) <= 85.0
        assert d["id"] and d["name"]


def test_dataset_fallback_preserves_historical_dates_never_forges_today():
    today_str = datetime.now(timezone.utc).date().isoformat()
    fb = weather_service._dataset_fallback(21.2514, 81.6296, past_days=7, forecast_days=8)
    assert fb["fallback_used"] is True
    assert fb["is_live"] is False
    assert fb["is_stale"] is True
    assert fb["data_type"] == "historical_fallback"
    assert fb["status"] in ("degraded", "fallback_historical")
    # Archived dataset ends 2026-09-13 — NEVER rewritten to today!
    assert fb["observed_at"] <= "2026-09-14"
    assert all(d != today_str for d in fb["daily"]["time"])


def test_api_outage_triggers_honest_fallback_and_warnings():
    weather_service._CACHE.clear()
    with patch.object(
        weather_service.PROVIDER,
        "fetch_point",
        side_effect=RuntimeError("Simulated Open-Meteo 503 outage"),
    ):
        resp = client.get("/weather/district/raipur")
        assert resp.status_code == 200
        body = resp.json()
        assert body["fallback_used"] is True
        assert body["is_live"] is False
        assert body["is_stale"] is True
        assert body["data_type"] == "historical_fallback"
        assert "Open-Meteo Forecast API" != body["source"]


def test_climate_history_accurately_labels_era5_not_era5_land():
    fake_era5 = {
        "source": "Open-Meteo Archive API (ECMWF ERA5 Historical Reanalysis)",
        "data_type": "historical_reanalysis",
        "reanalysis_model": "era5",
        "observed_at": "2026-12-11",
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "valid_time": "2026-12-11",
        "is_live": False,
        "is_stale": False,
        "fallback_used": False,
        "data_age_minutes": 8000.0,
        "status": "ok",
        "daily": {
            "time": ["2026-12-10", "2026-12-11"],
            "temperature_2m_mean": [20.1, 20.5],
            "temperature_2m_max": [27.0, 27.4],
            "temperature_2m_min": [13.2, 13.8],
            "precipitation_sum": [0.0, 0.0],
            "relative_humidity_2m_mean": [55.0, 52.0],
            "wind_speed_10m_mean": [6.5, 7.1],
            "surface_pressure_mean": [982.0, 983.0],
            "cloud_cover_mean": [10.0, 12.0],
            "shortwave_radiation_sum": [15.5, 16.0],
            "et0_fao_evapotranspiration": [3.2, 3.4],
        },
    }
    with patch("api.climate.historical_weather", return_value=fake_era5):
        resp = client.get("/climate/history/raipur?years=1")
        assert resp.status_code == 200
        body = resp.json()
        assert body["reanalysis_model"] == "era5"
        assert "ERA5-Land" not in body["source"]
        assert body["is_live"] is False


def test_enkf_observation_alignment_blocks_instantaneous_temp_and_outliers():
    # Simulated afternoon payload: instantaneous = 38.5°C, trailing 24h mean = 22.0°C
    hours = [(datetime(2026, 12, 16, h) ).isoformat()[:16] for h in range(24)]
    temps = [22.0] * 24
    payload = {
        "fallback_used": False,
        "data_type": "live_observation",
        "observed_at": "2026-12-16T23:00",
        "current": {"temperature_2m": 38.5},
        "hourly": {"time": hours, "temperature_2m": temps},
        "daily": {
            "time": ["2026-12-15", "2026-12-16"],
            "temperature_2m_max": [28.5, 29.0],
            "temperature_2m_min": [15.0, 15.5],
            "temperature_2m_mean": [21.8, 22.0],
            "precipitation_sum": [0.0, 0.2],
            "relative_humidity_2m_mean": [55.0, 58.0],
            "wind_speed_10m_mean": [7.0, 6.8],
        },
    }
    aligned = compute_aligned_24h_observation(payload)
    assert aligned["valid"] is True
    assert aligned["alignment_method"] == "trailing_24h_hourly_mean"
    # Critical check: instantaneous 38.5°C MUST NOT pollute aligned 24h mean!
    assert abs(aligned["tmean"] - 22.0) < 0.01

    # Also test historical_fallback payload is rejected from live assimilation
    fb_aligned = compute_aligned_24h_observation({"fallback_used": True, "data_type": "historical_fallback"})
    assert fb_aligned["valid"] is False

    # Test spike & stale soil moisture gating in validate_and_mask_enkf_observations
    prior = np.tile(np.array([29.0, 15.5, 22.0, 0.2, 58.0, 6.8, 0.20], dtype=np.float32), (33, 1))
    obs = prior.copy()
    obs[0, 2] = 48.0  # Extreme unphysical +26°C Tmean innovation spike on district 0 -> gated
    timestamps = ["2026-12-16T23:00"] * 33
    soil_ages = np.full((33,), 4.0, dtype=np.float32)
    soil_ages[1] = 25.0  # Stale >12d soil moisture on district 1 -> masked

    res = validate_and_mask_enkf_observations(
        obs_matrix=obs,
        prior_mean=prior,
        prior_spread=np.ones_like(prior),
        obs_timestamps=timestamps,
        soil_ages_days=soil_ages,
        max_soil_age_days=12.0,
    )
    assert res["obs_mask"][0, 2] == False  # noqa: E712
    assert res["obs_mask"][1, 6] == False  # noqa: E712
    assert res["obs_mask"][2, 2] == True   # noqa: E712


def _use_temp_db(tmp_path: Path):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    import db.session as db_sess

    db_file = tmp_path / "test_state.db"
    test_engine = create_engine(f"sqlite:///{db_file.as_posix()}", future=True)
    test_session = sessionmaker(bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False)
    orig_engine, orig_session = db_sess.engine, db_sess.SessionLocal
    db_sess.engine = test_engine
    db_sess.SessionLocal = test_session
    init_db_schema()
    return orig_engine, orig_session


def _restore_db(orig_engine, orig_session):
    import db.session as db_sess
    db_sess.engine.dispose()
    db_sess.engine = orig_engine
    db_sess.SessionLocal = orig_session


def test_soil_moisture_persistence_and_freshness(tmp_path):
    orig = _use_temp_db(tmp_path)
    try:
        mock_batch = {
            "raipur": {
                "fallback_used": False,
                "data_type": "live_observation",
                "observed_at": "2026-12-17T12:00",
                "hourly": {
                    "time": ["2026-12-17T11:00", "2026-12-17T12:00"],
                    "soil_moisture_0_to_1cm": [0.18, 0.18],
                    "soil_moisture_1_to_3cm": [0.19, 0.19],
                    "soil_moisture_3_to_9cm": [0.21, 0.21],
                },
            }
        }
        stats = store_nwp_soil_analysis_from_batch(mock_batch)
        assert stats["stored_rows"] >= 1
        sm_map = get_latest_soil_moisture_map()
        assert "raipur" in sm_map
        assert 0.15 <= sm_map["raipur"]["soil_moisture_0_to_7cm"] <= 0.25
        assert sm_map["raipur"]["observed_date"] >= "2026-12-17"
    finally:
        _restore_db(*orig)


def test_scheduler_lock_prevents_duplicate_concurrent_jobs(tmp_path):
    orig = _use_temp_db(tmp_path)
    try:
        lock_name = "pytest_test_sync_lock"
        assert acquire_db_lock(lock_name, "worker-A", ttl_seconds=60) is True
        assert acquire_db_lock(lock_name, "worker-B", ttl_seconds=60) is False
        release_db_lock(lock_name, "worker-A")
        assert acquire_db_lock(lock_name, "worker-B", ttl_seconds=60) is True
        release_db_lock(lock_name, "worker-B")
    finally:
        _restore_db(*orig)


def test_forecast_storage_and_realized_verification_metrics(tmp_path):
    orig = _use_temp_db(tmp_path)
    try:
        yesterday = (datetime.now(timezone(timedelta(hours=5, minutes=30))).date() - timedelta(days=1)).isoformat()
        save_forecasts_to_db(
            "durg",
            [{
                "horizon_days": 1,
                "target_date": yesterday,
                "tmax_c": 29.0,
                "tmin_c": 14.0,
                "tmean_c": 21.5,
                "rainfall_mm": 0.5,
                "uncertainty": {
                    "tmax": {"p10": 27.0, "p50": 29.0, "p90": 31.0},
                    "rainfall": {"p10": 0.0, "p50": 0.5, "p90": 2.0},
                },
            }],
            model_name="pytest_test_model",
        )
        v_res = verify_due_forecasts(
            external_obs_lookup={
                "durg": {
                    yesterday: {
                        "temperature_2m_max": 28.0,
                        "temperature_2m_min": 13.5,
                        "temperature_2m_mean": 20.8,
                        "precipitation_sum": 0.0,
                        "obs_source": "Open-Meteo pytest realized obs",
                    }
                }
            }
        )
        assert v_res["total_verified"] >= 1
        summary = get_verification_summary()
        assert summary["status"] == "active"
        assert summary["overall"]["count"] >= 1
        assert summary["overall"]["tmax_mae_c"] >= 0.0
    finally:
        _restore_db(*orig)


def test_live_end_to_end_33_districts_and_sync_endpoints():
    # Live network integration test against public Open-Meteo
    batch = weather_service.live_weather_all_33(past_days=3, forecast_days=3, include_hourly=True, force_refresh=True)
    assert len(batch) == 33
    live_districts = [k for k, v in batch.items() if v.get("is_live") and not v.get("fallback_used")]
    assert len(live_districts) == 33

    # Trigger persistent Digital Twin EnKF synchronization cycle
    sync_out = execute_sync_cycle(trigger="manual", force_refresh=False, refresh_soil=True)
    assert sync_out["sync_status"] in ("success", "partial")
    assert sync_out["districts_updated"] == 33
    assert sync_out["diagnostics"]["analysis_temp_rmse_c"] <= sync_out["diagnostics"]["background_temp_rmse_c"] + 0.5

    # Verify monitoring, health, risk split & Nexus provenance endpoints
    for route in [
        "/api/districts",
        "/api/sync/status",
        "/api/health/providers",
        "/api/digital-twin/state",
        "/api/digital-twin/history",
        "/api/verification/summary",
        "/api/risk/extreme-events",
        "/api/nexus/overview",
        "/api/nexus/water-stress",
    ]:
        r = client.get(route)
        assert r.status_code == 200, f"Route {route} failed: {r.text}"

    risk = client.get("/api/risk/extreme-events").json()
    assert risk["historical_benchmark_snapshot"]["reference_date"] <= "2026-09-14"
    assert risk["historical_benchmark_snapshot"]["is_live"] is False
    assert risk["current_estimated_risk"]["live_districts"] >= 1

    sim = client.post("/api/nexus/adaptation/simulate", json={"temp_delta_c": 1.5}).json()
    assert sim["data_type"] == "simulated"
    assert sim["is_live"] is False
    assert "uncertainty_sensitivity_band" in sim


def test_scheduler_loop_uses_valid_keyword_arguments():
    """Regression guard: _scheduler_loop must not crash with TypeError calling execute_sync_cycle positionally."""
    import asyncio
    from unittest.mock import patch
    from services import sync_scheduler

    calls = []

    def fake_execute_sync_cycle(*args, **kwargs):
        # Strictly bind against real signature so positional bugs fail immediately
        assert len(args) == 0, f"Positional args passed to keyword-only execute_sync_cycle: {args}"
        calls.append(kwargs)
        return {"sync_status": "success", "districts_updated": 33}

    async def _run_once():
        with (
            patch.object(sync_scheduler, "get_sync_status", return_value={"last_successful_sync": None}),
            patch.object(sync_scheduler, "execute_sync_cycle", side_effect=fake_execute_sync_cycle),
            patch.object(sync_scheduler, "acquire_db_lock", return_value=True),
            patch.object(sync_scheduler.asyncio, "sleep", side_effect=asyncio.CancelledError),
        ):
            try:
                await sync_scheduler._scheduler_loop()
            except asyncio.CancelledError:
                pass

    asyncio.run(_run_once())
    assert len(calls) >= 1
    assert calls[0]["trigger"] == "startup"
    assert calls[0]["force_refresh"] is False
    assert calls[0]["refresh_soil"] is True


def test_research_forecast_ood_detection():
    """Verify OOD flagging helper detects extreme >3.5 sigma inputs vs 2016-2022 training scaler."""
    import numpy as np
    from sklearn.preprocessing import StandardScaler
    from api.research import _compute_input_ood_flags
    from training.chronological_pipeline import DYN_FEATURES

    scaler = StandardScaler()
    # Fit synthetic scaler on clean baseline centered at 30C Tmax, 0 rain, etc.
    train_mat = np.zeros((200, len(DYN_FEATURES)), dtype=np.float32)
    rng = np.random.default_rng(42)
    train_mat = rng.normal(loc=25.0, scale=2.0, size=(200, len(DYN_FEATURES))).astype(np.float32)
    scaler.fit(train_mat)

    in_dist_window = np.full((7, len(DYN_FEATURES)), 25.5, dtype=np.float32)
    res_in = _compute_input_ood_flags(in_dist_window, scaler)
    assert res_in["is_ood"] is False
    assert res_in["status"] == "in_distribution"

    ood_window = in_dist_window.copy()
    ood_window[-1, DYN_FEATURES.index("temperature_2m_max")] = 55.0  # extreme z >> 3.5
    res_ood = _compute_input_ood_flags(ood_window, scaler)
    assert res_ood["is_ood"] is True
    assert res_ood["status"] == "out_of_distribution"
    assert res_ood["max_abs_z_score"] > 3.5
    assert any(f["feature"] == "temperature_2m_max" for f in res_ood["flagged_features"])

