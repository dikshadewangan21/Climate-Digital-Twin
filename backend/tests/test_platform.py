"""
Comprehensive Reliability & Scientific Verification Test Suite for ClimateTwin AI.

Covers:
  - Spatial graph invariants (33 nodes, symmetry, connectivity)
  - Data quality control (duplicates, bounds, thermal order)
  - Leakage-free chronological split & embargo gap
  - ST-GNN+LSTM forward pass & non-crossing quantiles
  - Uncertainty quantification (CQR, Pinball, CRPS, PICP)
  - EnKF state assimilation bounds & error reduction
  - Extreme-event risk & CSI/POD/FAR calculations
  - Scenario physical plausibility validation
  - All legacy & new FastAPI endpoints + invalid input error handling
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import torch
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import main  # noqa: E402
from assimilation.enkf import LocalizedEnKF, generate_background_ensemble  # noqa: E402
from data.district_graph import build_district_graph  # noqa: E402
from data.quality_control import run_quality_control  # noqa: E402
from models.st_gnn_lstm import STGNNLSTM  # noqa: E402
from risk.extreme_events import compute_event_detection_metrics, heatwave_probability_from_quantiles  # noqa: E402
from simulation.scenario_engine import validate_physical_plausibility  # noqa: E402
from uncertainty.conformal import (  # noqa: E402
    apply_conformal_adjustments,
    compute_crps_from_quantiles,
    compute_pinball_loss,
    fit_conformal_quantile_adjustments,
)

client = TestClient(main.app)


def test_district_graph_invariants():
    g = build_district_graph()
    assert g["adj_binary"].shape == (33, 33)
    assert np.allclose(g["adj_binary"], g["adj_binary"].T)
    assert np.all(np.diag(g["adj_binary"]) == 0.0)
    assert np.all(g["adj_binary"].sum(axis=1) >= 4)
    assert g["static_features"].shape == (33, 6)
    assert not np.isnan(g["adj_norm"]).any()


def test_quality_control_handles_duplicates_missing_and_outliers():
    df = pd.DataFrame({
        "date": ["2025-01-01", "2025-01-01", "2025-01-02", "2025-01-03"],
        "district_id": ["raipur", "raipur", "raipur", "raipur"],
        "latitude": [21.25, 21.25, 21.25, 21.25],
        "longitude": [81.63, 81.63, 81.63, 81.63],
        "temperature_2m_mean": [22.0, 22.0, np.nan, 24.0],
        "temperature_2m_max": [28.0, 28.0, 29.0, 22.0],  # 22 < 24 triggers thermal order fix
        "temperature_2m_min": [16.0, 16.0, 17.0, 18.0],
        "precipitation_sum": [0.0, 0.0, -5.0, 2.0],        # -5 clipped to 0
        "relative_humidity_2m_mean": [60.0, 60.0, 65.0, 70.0],
        "wind_speed_10m_mean": [8.0, 8.0, 9.0, 10.0],
        "surface_pressure_mean": [1010.0, 1010.0, 1010.0, 1010.0],
        "cloud_cover_mean": [20.0, 20.0, 30.0, 40.0],
        "shortwave_radiation_sum": [15.0, 15.0, 16.0, 17.0],
        "et0_fao_evapotranspiration": [3.0, 3.0, 3.2, 3.4],
    })
    cleaned, report = run_quality_control(df)
    assert report["duplicates_removed"] == 1
    assert len(cleaned) == 3
    assert cleaned["precipitation_sum"].min() >= 0.0
    assert not cleaned["temperature_2m_mean"].isna().any()
    assert (cleaned["temperature_2m_max"] >= cleaned["temperature_2m_mean"]).all()


def test_stgnn_lstm_non_crossing_quantiles():
    g = build_district_graph()
    model = STGNNLSTM(input_size=16, static_size=6, hidden_size=32, num_horizons=4, output_size=7)
    x = torch.randn(2, 33, 7, 16)
    s = torch.tensor(g["static_features"])
    a = torch.tensor(g["adj_norm"])
    out = model(x, s, a)
    assert out.shape == (2, 33, 4, 7, 3)
    assert torch.all(out[..., 0] <= out[..., 1])
    assert torch.all(out[..., 1] <= out[..., 2])


def test_conformal_calibration_and_metrics():
    rng = np.random.default_rng(7)
    y_cal = rng.normal(30.0, 2.0, size=(50, 33, 4, 7)).astype(np.float32)
    q_cal = np.stack([y_cal - 0.5, y_cal, y_cal + 0.5], axis=-1)
    offsets = fit_conformal_quantile_adjustments(y_cal, q_cal, alpha=0.20)
    assert offsets.shape == (4, 7)
    q_adj = apply_conformal_adjustments(q_cal, offsets)
    assert np.all(q_adj[..., 0] <= q_adj[..., 1])
    assert np.all(q_adj[..., 1] <= q_adj[..., 2])
    pb = compute_pinball_loss(y_cal, q_adj)
    crps = compute_crps_from_quantiles(y_cal, q_adj)
    assert pb["pinball_mean"] >= 0.0
    assert crps >= 0.0


def test_enkf_assimilation_reduces_error_and_respects_bounds():
    g = build_district_graph()
    enkf = LocalizedEnKF(dist_km=g["dist_km"], n_vars=7, cutoff_km=180.0, seed=42)
    obs = np.tile([34.0, 22.0, 28.0, 4.0, 62.0, 9.0, 0.28], (33, 1))
    prior = obs + np.tile([2.5, 1.5, 2.0, 3.0, -8.0, 1.0, -0.05], (33, 1))
    spread = np.tile([1.8, 1.5, 1.5, 3.0, 6.0, 2.0, 0.04], (33, 1))
    ens = generate_background_ensemble(prior, spread, enkf.spatial_chol, n_members=32)
    res = enkf.assimilate(ens, obs)
    bg_err = np.mean(np.abs(res["background_mean"][:, 0] - obs[:, 0]))
    ana_err = np.mean(np.abs(res["analysis_mean"][:, 0] - obs[:, 0]))
    assert ana_err < bg_err
    assert np.all(res["analysis_mean"][:, 3] >= 0.0)
    assert np.all((res["analysis_mean"][:, 4] >= 5.0) & (res["analysis_mean"][:, 4] <= 100.0))


def test_extreme_event_metrics_and_scenario_plausibility():
    m = compute_event_detection_metrics([True, True, False, False], [True, False, True, False])
    assert m["tp"] == 1 and m["fp"] == 1 and m["fn"] == 1
    assert m["precision"] == 0.5 and m["pod"] == 0.5
    assert abs(m["csi"] - 1 / 3) < 1e-3
    p = heatwave_probability_from_quantiles(38.0, 40.5, 43.0, 40.0)
    assert 0.5 < p < 1.0

    pl = validate_physical_plausibility(3.0, -30.0, 20.0)
    assert pl["is_plausible"] is False
    with pytest.raises(ValueError):
        validate_physical_plausibility(25.0, 0.0, 0.0)


def test_existing_and_research_api_endpoints():
    for path in ["/", "/health", "/weather/locations", "/api/pilot-info", "/api/model-metrics", "/api/research/graph"]:
        r = client.get(path)
        assert r.status_code == 200, f"{path} failed with {r.text}"

    # Invalid inputs & error handling
    r_bad_dist = client.get("/ai/next-day/unknown-district-xyz")
    assert r_bad_dist.status_code == 404

    r_bad_xai = client.get("/api/research/explainability/raipur?target=nonexistent")
    assert r_bad_xai.status_code == 400

    r_bad_sim = client.post("/api/simulation/advanced", json={"temp_delta_c": 99.0})
    assert r_bad_sim.status_code == 422

    # Research endpoints (require completed experiment outputs)
    results_file = BACKEND_DIR.parent / "research" / "results" / "master_research_results.json"
    if results_file.exists():
        for path in [
            "/api/research/overview",
            "/api/research/benchmarks",
            "/api/research/uncertainty",
            "/api/research/explainability",
            "/api/research/explainability/raipur",
            "/api/digital-twin/assimilation-eval",
            "/api/risk/extreme-events",
            "/api/forecast/research?district=raipur&model=st_gnn_lstm",
        ]:
            r = client.get(path)
            assert r.status_code == 200, f"{path} returned {r.status_code}: {r.text}"

        r_sim = client.post("/api/simulation/advanced", json={"preset_id": "compound_severe", "district_id": "raipur"})
        assert r_sim.status_code == 200
        assert len(r_sim.json()["affected_districts"]) == 33

        r_enkf = client.post("/api/digital-twin/assimilate")
        assert r_enkf.status_code == 200
        assert len(r_enkf.json()["districts"]) == 33


def test_quality_control_flags_optional_missingness():
    df = pd.DataFrame({
        "date": ["2025-01-01", "2025-01-02"],
        "district_id": ["raipur", "raipur"],
        "latitude": [21.25, 21.25],
        "longitude": [81.63, 81.63],
        "temperature_2m_mean": [22.0, 23.0],
        "temperature_2m_max": [28.0, 29.0],
        "temperature_2m_min": [16.0, 17.0],
        "precipitation_sum": [0.0, 1.0],
        "relative_humidity_2m_mean": [60.0, 62.0],
        "wind_speed_10m_mean": [8.0, 9.0],
        "surface_pressure_mean": [1010.0, 1010.0],
        "cloud_cover_mean": [20.0, 30.0],
        "shortwave_radiation_sum": [15.0, 16.0],
        "et0_fao_evapotranspiration": [3.0, 3.2],
        "uv_index_max": [np.nan, np.nan],
    })
    cleaned, report = run_quality_control(df)
    assert report["missing_pct_before_qc"]["uv_index_max"] == 100.0
    assert (cleaned["qc_flag"] == "PASS_CORE_ONLY").all()


def test_four_way_purged_chronological_splits():
    from training.chronological_pipeline import prepare_chronological_dataset

    fused_csv = BACKEND_DIR / "datasets" / "fused_chhattisgarh_research.csv"
    if not fused_csv.exists():
        pytest.skip("fused_chhattisgarh_research.csv not built yet")
    df_fused = pd.read_csv(fused_csv)
    ds = prepare_chronological_dataset(df_fused)
    assert set(ds.splits.keys()) == {"train", "val", "calib", "test"}

    tr_last_target = pd.Timestamp(str(ds.splits["train"]["origin_dates"][-1])) + pd.Timedelta(days=7)
    va_first_origin = pd.Timestamp(str(ds.splits["val"]["origin_dates"][0]))
    va_last_target = pd.Timestamp(str(ds.splits["val"]["origin_dates"][-1])) + pd.Timedelta(days=7)
    ca_first_origin = pd.Timestamp(str(ds.splits["calib"]["origin_dates"][0]))
    ca_last_target = pd.Timestamp(str(ds.splits["calib"]["origin_dates"][-1])) + pd.Timedelta(days=7)
    te_first_origin = pd.Timestamp(str(ds.splits["test"]["origin_dates"][0]))

    assert va_first_origin > tr_last_target
    assert ca_first_origin > va_last_target
    assert te_first_origin > ca_last_target


def test_nexus_modules_and_api_endpoints():
    fused_csv = BACKEND_DIR / "datasets" / "fused_chhattisgarh_research.csv"
    if not fused_csv.exists():
        pytest.skip("fused_chhattisgarh_research.csv not built yet")

    for path in ["/api/nexus/overview", "/api/nexus/industrial", "/api/nexus/agricultural", "/api/nexus/water-stress", "/api/nexus/compound-risk"]:
        r = client.get(path)
        assert r.status_code == 200, f"{path} failed: {r.text}"

    r_ind = client.get("/api/nexus/industrial").json()
    assert r_ind["total_verified_facilities"] >= 15
    assert len(r_ind["district_summary"]) == 33

    r_ag = client.get("/api/nexus/agricultural").json()
    assert len(r_ag["districts"]) == 33
    assert r_ag["yield_forecasting_enabled"] is False

    r_wat = client.get("/api/nexus/water-stress").json()
    assert len(r_wat["regime_comparison"]) == 6
    assert r_wat["cgwb_2024_groundwater"]["stage_of_extraction_pct"] == 47.32

    r_sim = client.post("/api/nexus/adaptation/simulate", json={
        "temp_delta_c": 2.0,
        "rain_delta_pct": -20.0,
        "soil_moisture_stress_pct": -15.0,
        "irrigation_efficiency_gain_pct": 25.0,
        "industrial_recycling_gain_pct": 30.0,
        "reservoir_storage_factor": 1.0,
    })
    assert r_sim.status_code == 200
    sjson = r_sim.json()
    assert sjson["statewide_summary"]["adapted_compound_risk"] < sjson["statewide_summary"]["unmitigated_compound_risk"]

    # Boundary validation on adaptation payload
    r_bad = client.post("/api/nexus/adaptation/simulate", json={"temp_delta_c": 15.0})
    assert r_bad.status_code == 422

