"""
Tests for Phase 1-6 Remaining Features:
  1. 33-district GeoJSON boundaries & real Copernicus DEM GLO-90 elevation data
  2. /api/twin3d/{geojson, state, district/{id}} across 9 layers & timeline modes
  3. Forecast Verification Persistence & Seasonal Climatology baselines + pinball scoring
  4. Nexus agricultural MODIS 2025 curve + multi-year trends + industrial DEM elevations
  5. SQLite production integrity check & online `.backup()` snapshot endpoints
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
ROOT_DIR = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from data_locations import DISTRICTS
from main import app
from db.session import init_db_schema
from services.db_maintenance import create_sqlite_backup, get_db_health_report
from services.forecast_verifier import verify_due_forecasts
from nexus.agricultural_stress import compute_agricultural_stress_assessment
from nexus.industrial_vulnerability import compute_industrial_vulnerability

IST = timezone(timedelta(hours=5, minutes=30))


def test_33_district_geojson_and_copernicus_dem_integrity():
    geo_be = BACKEND_DIR / "data" / "chhattisgarh_districts_33.geojson"
    geo_fe = ROOT_DIR / "frontend" / "src" / "data" / "chhattisgarh-districts-33.geojson"
    dem_file = BACKEND_DIR / "data" / "chhattisgarh_terrain_dem.json"

    assert geo_be.exists() and geo_fe.exists() and dem_file.exists()

    g = json.loads(geo_be.read_text(encoding="utf-8"))
    assert len(g["features"]) == 33
    ids = {ft["properties"]["district_id"] for ft in g["features"]}
    expected_ids = {d["id"] for d in DISTRICTS}
    assert ids == expected_ids

    dem = json.loads(dem_file.read_text(encoding="utf-8"))
    assert len(dem["district_elevations_m"]) == 33
    assert len(dem["facility_elevations_m"]) == 16
    assert len(dem["terrain_mesh_geojson"]["features"]) >= 300


def test_twin3d_endpoints_layers_timeline_and_provenance():
    init_db_schema()
    with TestClient(app) as client:
        r_geo = client.get("/api/twin3d/geojson")
        assert r_geo.status_code == 200
        g = r_geo.json()
        assert len(g["districts_geojson"]["features"]) == 33
        assert len(g["facilities_geojson"]["features"]) == 16

        r_live = client.get("/api/twin3d/state?mode=live")
        assert r_live.status_code == 200
        s_live = r_live.json()
        assert s_live["total_districts"] == 33
        expected_layers = {
            "temperature", "rainfall", "humidity", "soil_moisture",
            "heat_stress", "compound_risk", "ai_predicted_temp",
            "ai_predicted_rain", "uncertainty",
        }
        assert set(s_live["layers_catalog"].keys()) == expected_layers
        assert set(s_live["districts"][0]["layers"].keys()) == expected_layers
        assert all(d["layers"]["soil_moisture"] is not None for d in s_live["districts"])
        assert all(d["layers"]["compound_risk"] is not None for d in s_live["districts"])
        assert s_live["districts"][0]["provenance"]["soil_moisture_source"] is not None
        assert len(s_live["timeline"]) >= 5

        r_fc = client.get("/api/twin3d/state?mode=forecast&horizon=7")
        assert r_fc.status_code == 200
        s_fc = r_fc.json()
        assert s_fc["active_horizon"] == 7
        assert s_fc["layer_freshness"]["temperature"]["data_type"] == "forecast"
        assert s_fc["layer_freshness"]["temperature"]["is_live"] is False

        r_dist = client.get("/api/twin3d/district/raipur")
        assert r_dist.status_code == 200
        d = r_dist.json()
        assert d["district_id"] == "raipur"
        assert d["elevation_m"] > 100
        assert len(d["forecast_horizons"]) == 4

        assert client.get("/api/twin3d/district/nonexistent-xyz").status_code == 404


def test_verification_includes_persistence_and_climatology_baselines():
    from db.models import ForecastRecord
    from db.session import get_db

    init_db_schema()
    yesterday = (datetime.now(IST).date() - timedelta(days=1)).isoformat()
    issue_day = (datetime.now(IST).date() - timedelta(days=2)).isoformat()

    with get_db() as db:
        rec = ForecastRecord(
            district_id="korba",
            created_at_utc=datetime.now(timezone.utc).isoformat(),
            created_date=issue_day,
            target_date=yesterday,
            horizon_days=1,
            model_name="TEST_STGNN_BASELINE_CHECK",
            model_version="test_v1",
            predicted_json=json.dumps({"temperature_2m_max": 28.5, "precipitation_sum": 0.4}),
            intervals_json=json.dumps({
                "tmax": {"p10": 26.5, "p50": 28.5, "p90": 30.5},
                "rainfall": {"p10": 0.0, "p50": 0.4, "p90": 2.0},
            }),
        )
        db.add(rec)
        db.flush()
        test_fid = rec.id

    try:
        obs_lookup = {
            "korba": {
                issue_day: {"temperature_2m_max": 30.2, "precipitation_sum": 0.0, "obs_source": "test_mock"},
                yesterday: {"temperature_2m_max": 28.0, "precipitation_sum": 0.2, "obs_source": "test_mock"},
            }
        }
        res = verify_due_forecasts(external_obs_lookup=obs_lookup)
        assert res["verified_now"] >= 1

        from db.models import ForecastVerification
        with get_db() as db:
            from sqlalchemy import select
            ver = db.scalar(select(ForecastVerification).where(ForecastVerification.forecast_id == test_fid))
            assert ver is not None
            assert ver.persistence_tmax_abs_err == pytest.approx(abs(30.2 - 28.0), abs=1e-3)
            assert ver.climatology_tmax_abs_err is not None
            assert ver.tmax_pinball_mean is not None and ver.tmax_pinball_mean >= 0.0
    finally:
        # Clean synthetic test record so real operational ledger stays pristine
        with get_db() as db:
            obj = db.get(ForecastRecord, test_fid)
            if obj is not None:
                db.delete(obj)


def test_nexus_industrial_dem_and_ag_modis_curves():
    ind = compute_industrial_vulnerability()
    assert ind["total_verified_facilities"] == 16
    assert all("elevation_m" in f and f["elevation_m"] > 100 for f in ind["facilities"])
    assert all(f["verification_status"] == "verified_public_registry" for f in ind["facilities"])

    ag = compute_agricultural_stress_assessment()
    assert ag["yield_forecasting_enabled"] is False
    assert len(ag["modis_seasonal_curve"]) == 23
    assert any(d.get("climate_trend") is not None for d in ag["districts"])


def test_database_integrity_and_online_backup_endpoints():
    init_db_schema()
    report = get_db_health_report()
    assert report["healthy"] is True
    assert report["integrity_check"] == "ok"

    snap = create_sqlite_backup(keep_last=5)
    assert snap["status"] == "ok"
    assert snap["integrity_check"] == "ok"
    assert Path(snap["backup_path"]).exists()

    with TestClient(app) as client:
        r_h = client.get("/api/admin/db-health")
        assert r_h.status_code == 200
        assert r_h.json()["healthy"] is True
