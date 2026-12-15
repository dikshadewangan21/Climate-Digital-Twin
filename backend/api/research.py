"""
Research, Probabilistic Forecasting, Digital Twin EnKF, Extreme Risk, Explainability,
and Advanced What-If Simulation API Router.

All outputs are served strictly from trained model checkpoints, experimental evaluation
artifacts (`research/results/`), and live/reanalysis climate feeds.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

import joblib
import numpy as np
import pandas as pd
import torch
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from assimilation.twin_manager import DigitalTwinManager, STATE_VARS
from data.district_graph import DEFAULT_ELEVATIONS_M, build_district_graph
from data.multi_source_fusion import FUSED_CSV, IMD_VAL_JSON, QC_REPORT_JSON
from data_locations import DISTRICTS, get_district_by_id
from explainability.shap_explainer import explain_single_district
from models.gru_model import MultiHorizonGRU
from models.st_gnn_lstm import STGNNLSTM
from risk.extreme_events import (
    RegionalClimatologyRiskEngine,
    heatwave_probability_from_quantiles,
)
from simulation.scenario_engine import (
    SCENARIO_PRESETS,
    apply_physical_perturbation_to_window,
    validate_physical_plausibility,
)
from training.chronological_pipeline import (
    DYN_FEATURES,
    HORIZONS,
    PRECIP_TARGET_IDX,
    SEQ_LEN,
    SOIL_TARGET_IDX,
    TARGETS,
)
from uncertainty.conformal import apply_conformal_adjustments
from weather_service import live_weather

BASE_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BASE_DIR.parent
RESULTS_DIR = ROOT_DIR / "research" / "results"
CKPT_DIR = BASE_DIR / "saved_models_research"
GRAPH_JSON = BASE_DIR / "datasets" / "graph" / "chhattisgarh_33_graph.json"

router = APIRouter(tags=["research & digital twin"])

# ─────────────────────────────────────────────────────────────────────────────
# Lazy-loaded runtime cache
# ─────────────────────────────────────────────────────────────────────────────

_CACHE: dict[str, Any] = {}
_TWIN_MANAGER: DigitalTwinManager | None = None


def _get_twin_manager() -> DigitalTwinManager:
    global _TWIN_MANAGER
    if _TWIN_MANAGER is None:
        _TWIN_MANAGER = DigitalTwinManager(cutoff_km=180.0, n_members=32)
    return _TWIN_MANAGER


def _load_master_results() -> dict[str, Any]:
    path = RESULTS_DIR / "master_research_results.json"
    if not path.exists():
        raise HTTPException(
            503,
            "Research experiment results not yet generated. Run `python -m evaluation.run_experiments`.",
        )
    return json.loads(path.read_text(encoding="utf-8"))


def _load_research_models() -> dict[str, Any]:
    if "models" in _CACHE:
        return _CACHE["models"]

    req_files = [
        CKPT_DIR / "feature_scaler.pkl",
        CKPT_DIR / "target_scaler.pkl",
        CKPT_DIR / "st_gnn_lstm_best.pth",
        CKPT_DIR / "cqr_offsets.npy",
    ]
    if not all(p.exists() for p in req_files):
        raise HTTPException(
            503,
            "Research model checkpoints not available. Run `python -m evaluation.run_experiments`.",
        )

    graph = build_district_graph()
    fs = joblib.load(CKPT_DIR / "feature_scaler.pkl")
    ts = joblib.load(CKPT_DIR / "target_scaler.pkl")
    cqr_offsets = np.load(CKPT_DIR / "cqr_offsets.npy")

    f_dim = len(DYN_FEATURES)
    s_dim = graph["static_features"].shape[1]
    h_dim = len(HORIZONS)
    d_dim = len(TARGETS)

    stgnn = STGNNLSTM(
        input_size=f_dim, static_size=s_dim, hidden_size=96, lstm_layers=2,
        num_heads=4, num_horizons=h_dim, output_size=d_dim,
        use_spatial_graph=True, use_gat=True,
    )
    stgnn.load_state_dict(torch.load(CKPT_DIR / "st_gnn_lstm_best.pth", map_location="cpu", weights_only=True))
    stgnn.eval()

    lstm_chron = None
    if (CKPT_DIR / "ablation_lstm_only.pth").exists():
        lstm_chron = STGNNLSTM(
            input_size=f_dim, static_size=s_dim, hidden_size=96, lstm_layers=2,
            num_horizons=h_dim, output_size=d_dim,
            use_spatial_graph=False, use_gat=False,
        )
        lstm_chron.load_state_dict(torch.load(CKPT_DIR / "ablation_lstm_only.pth", map_location="cpu", weights_only=True))
        lstm_chron.eval()

    gru = None
    if (CKPT_DIR / "gru_baseline.pth").exists():
        gru = MultiHorizonGRU(input_size=f_dim, hidden_size=96, num_layers=2, num_horizons=h_dim, output_size=d_dim)
        gru.load_state_dict(torch.load(CKPT_DIR / "gru_baseline.pth", map_location="cpu", weights_only=True))
        gru.eval()

    xgb = joblib.load(CKPT_DIR / "xgboost_forecaster.pkl") if (CKPT_DIR / "xgboost_forecaster.pkl").exists() else None

    bundle = {
        "graph": graph,
        "feature_scaler": fs,
        "target_scaler": ts,
        "cqr_offsets": cqr_offsets,
        "stgnn": stgnn,
        "lstm": lstm_chron,
        "gru": gru,
        "xgboost": xgb,
    }
    _CACHE["models"] = bundle
    return bundle


def _load_fused_df() -> pd.DataFrame:
    if "fused_df" not in _CACHE:
        if not FUSED_CSV.exists():
            raise HTTPException(503, "Fused research dataset not found.")
        _CACHE["fused_df"] = pd.read_csv(FUSED_CSV)
    return _CACHE["fused_df"]


def _get_risk_engine() -> RegionalClimatologyRiskEngine:
    if "risk_engine" not in _CACHE:
        df = _load_fused_df()
        eng = RegionalClimatologyRiskEngine().fit(df, train_end="2022-06-30")
        _CACHE["risk_engine"] = eng
    return _CACHE["risk_engine"]


def _build_latest_33_window(use_live_overlay: bool = True) -> tuple[np.ndarray, np.ndarray, list[str], str]:
    """
    Build the latest (33, 7, 16) raw feature cube across all 33 districts.
    Uses the fused historical archive tail overlaid with live Open-Meteo current/past-7d
    observations when available, recording the retrieval timestamp cleanly.
    """
    df = _load_fused_df()
    graph = build_district_graph()
    district_ids = graph["district_ids"]

    # Extract last 7 days from fused dataset per district as guaranteed clean baseline
    sub = df.sort_values(["district_id", "date"]).groupby("district_id").tail(SEQ_LEN)
    d_map = {did: i for i, did in enumerate(district_ids)}
    X_raw = np.zeros((len(district_ids), SEQ_LEN, len(DYN_FEATURES)), dtype=np.float32)
    last_dates = []
    for did, g in sub.groupby("district_id"):
        if did not in d_map:
            continue
        vals = g[DYN_FEATURES].values.astype(np.float32)
        if len(vals) < SEQ_LEN:
            pad = np.repeat(vals[:1], SEQ_LEN - len(vals), axis=0)
            vals = np.vstack([pad, vals])
        X_raw[d_map[did]] = vals[-SEQ_LEN:]
        last_dates.append(str(g["date"].iloc[-1]))

    # Latest day observations (for EnKF assimilation comparison)
    obs_latest = np.full((len(district_ids), len(TARGETS)), np.nan, dtype=np.float32)
    data_source_label = "Fused ERA5 + ERA5-Land + NASA POWER tail"
    retrieved_at = datetime.now(timezone.utc).isoformat()

    if use_live_overlay:
        try:
            # Query live weather for representative anchor districts or all 33 concurrently
            from concurrent.futures import ThreadPoolExecutor

            def _fetch(d: dict[str, Any]):
                try:
                    return d["id"], live_weather(d["lat"], d["lon"], past_days=7, forecast_days=1)
                except Exception:
                    return d["id"], None

            with ThreadPoolExecutor(max_workers=8) as ex:
                live_results = list(ex.map(_fetch, DISTRICTS))

            any_live = False
            for did, payload in live_results:
                if not payload or "daily" not in payload:
                    continue
                daily = payload["daily"]
                times = daily.get("time", [])
                if len(times) >= 7:
                    any_live = True
                    idx = d_map[did]
                    # Overlay atmospheric fields for last 7 days while retaining ERA5-Land soil moisture tail
                    for k in range(SEQ_LEN):
                        pos = len(times) - SEQ_LEN + k
                        tmean = daily.get("temperature_2m_mean", [])[pos]
                        tmax = daily.get("temperature_2m_max", [])[pos]
                        tmin = daily.get("temperature_2m_min", [])[pos]
                        rain = daily.get("precipitation_sum", [])[pos]
                        rh = daily.get("relative_humidity_2m_mean", [])[pos]
                        wind = daily.get("wind_speed_10m_mean", [])[pos]
                        pres = daily.get("surface_pressure_mean", [])[pos]
                        cld = daily.get("cloud_cover_mean", [])[pos]
                        rad = daily.get("shortwave_radiation_sum", [])[pos]
                        et0 = daily.get("et0_fao_evapotranspiration", [])[pos]
                        if tmean is not None:
                            X_raw[idx, k, 0] = float(tmean)
                        if tmax is not None:
                            X_raw[idx, k, 1] = float(tmax)
                        if tmin is not None:
                            X_raw[idx, k, 2] = float(tmin)
                        if rain is not None:
                            X_raw[idx, k, 3] = float(rain)
                        if rh is not None:
                            X_raw[idx, k, 4] = float(rh)
                        if wind is not None:
                            X_raw[idx, k, 5] = float(wind)
                        if pres is not None:
                            X_raw[idx, k, 6] = float(pres)
                        if cld is not None:
                            X_raw[idx, k, 7] = float(cld)
                        if rad is not None:
                            X_raw[idx, k, 8] = float(rad)
                        if et0 is not None:
                            X_raw[idx, k, 9] = float(et0)
                        doy = pd.Timestamp(times[pos]).dayofyear
                        X_raw[idx, k, 14] = float(np.sin(2.0 * np.pi * doy / 365.25))
                        X_raw[idx, k, 15] = float(np.cos(2.0 * np.pi * doy / 365.25))

                    cur = payload.get("current", {})
                    # Populate today's observation vector [Tmax, Tmin, Tmean, Rain, RH, Wind, SM]
                    obs_latest[idx, 0] = float(daily["temperature_2m_max"][-1] or X_raw[idx, -1, 1])
                    obs_latest[idx, 1] = float(daily["temperature_2m_min"][-1] or X_raw[idx, -1, 2])
                    obs_latest[idx, 2] = float(cur.get("temperature_2m") or X_raw[idx, -1, 0])
                    obs_latest[idx, 3] = float(cur.get("precipitation") or X_raw[idx, -1, 3])
                    obs_latest[idx, 4] = float(cur.get("relative_humidity_2m") or X_raw[idx, -1, 4])
                    obs_latest[idx, 5] = float(cur.get("wind_speed_10m") or X_raw[idx, -1, 5])
                    obs_latest[idx, 6] = float(X_raw[idx, -1, 10])  # soil moisture proxy from ERA5-Land tail

            if any_live:
                data_source_label = f"Open-Meteo Live Feed + ERA5-Land Soil Baseline ({retrieved_at})"
        except Exception:
            pass

    if np.isnan(obs_latest).all():
        # Offline fallback: use latest fused observation row cleanly
        for i in range(len(district_ids)):
            obs_latest[i, 0] = X_raw[i, -1, 1]
            obs_latest[i, 1] = X_raw[i, -1, 2]
            obs_latest[i, 2] = X_raw[i, -1, 0]
            obs_latest[i, 3] = X_raw[i, -1, 3]
            obs_latest[i, 4] = X_raw[i, -1, 4]
            obs_latest[i, 5] = X_raw[i, -1, 5]
            obs_latest[i, 6] = X_raw[i, -1, 10]

    return X_raw, obs_latest, district_ids, data_source_label


def _run_stgnn_quantiles(bundle: dict[str, Any], X_raw_33: np.ndarray) -> np.ndarray:
    """Run ST-GNN+LSTM + CQR on (33, 7, 16) raw inputs -> (33, 4, 7, 3) calibrated quantiles."""
    fs = bundle["feature_scaler"]
    ts = bundle["target_scaler"]
    graph = bundle["graph"]
    X_sc = fs.transform(X_raw_33.reshape(-1, len(DYN_FEATURES))).astype(np.float32).reshape(1, 33, SEQ_LEN, len(DYN_FEATURES))

    s_t = torch.tensor(graph["static_features"], dtype=torch.float32)
    a_t = torch.tensor(graph["adj_norm"], dtype=torch.float32)
    adj_mask = (a_t > 0).float()

    with torch.no_grad():
        q_sc = bundle["stgnn"](torch.tensor(X_sc), s_t, a_t, adj_mask)[0].numpy()  # (33, 4, 7, 3)

    swapped = np.moveaxis(q_sc, -1, -2)  # (33, 4, 3, 7)
    inv = ts.inverse_transform(swapped.reshape(-1, len(TARGETS))).reshape(swapped.shape)
    q_raw = np.moveaxis(inv, -2, -1)  # (33, 4, 7, 3)
    q_cal = apply_conformal_adjustments(
        q_raw, bundle["cqr_offsets"], non_negative_target_indices=[PRECIP_TARGET_IDX, SOIL_TARGET_IDX]
    )
    return q_cal


# ─────────────────────────────────────────────────────────────────────────────
# Endpoints: Research Benchmarks, Uncertainty, Graph, Explainability
# ─────────────────────────────────────────────────────────────────────────────

@router.get("/api/research/overview")
def research_overview():
    """Return split protocol, QC report, spatial graph stats, IMD 2025 & NWP 2025 comparisons."""
    master = _load_master_results()
    return {
        "generated_at_utc": master["generated_at_utc"],
        "seed": master["seed"],
        "split_metadata": master["split_metadata"],
        "qc_summary": master["qc_summary"],
        "imd_2025_validation": master["imd_2025_validation"],
        "nwp_2025_comparison": master["nwp_2025_comparison"],
    }


@router.get("/api/research/benchmarks")
def research_benchmarks():
    """Return Exp 1 (7 models), Exp 2 (horizons), Exp 3 (spatial generalization), Exp 6 (ablation), and actual vs predicted series."""
    master = _load_master_results()
    return {
        "exp1_model_comparison": master["exp1_model_comparison"],
        "exp1_multiseed_summary": master.get("exp1_multiseed_summary", []),
        "exp2_horizon_comparison": master["exp2_horizon_comparison"],
        "exp3_spatial_generalization": master["exp3_spatial_generalization"],
        "exp6_ablation_study": master["exp6_ablation_study"],
        "training_histories": master["training_histories"],
        "sample_actual_vs_predicted": master["sample_actual_vs_predicted"],
        "district_performance": pd.read_csv(RESULTS_DIR / "exp1_district_performance.csv").to_dict(orient="records"),
    }


@router.get("/api/research/uncertainty")
def research_uncertainty():
    """Return uncalibrated vs CQR-calibrated PICP, MPIW, Pinball Loss, and CRPS."""
    master = _load_master_results()
    return {
        "uncalibrated": master["uncertainty_uncalibrated"],
        "conformal_calibrated": master["uncertainty_conformal_calibrated"],
    }


@router.get("/api/research/explainability")
def research_explainability():
    """Return global/seasonal Integrated Gradients, TreeSHAP, and feature-group ablation."""
    master = _load_master_results()
    return {
        "integrated_gradients": master["explainability"]["integrated_gradients"],
        "xgboost_treeshap": master["explainability"]["xgboost_treeshap"],
        "feature_ablation": master["exp6_feature_ablation"],
    }


@router.get("/api/research/explainability/{district_id}")
def explain_district_forecast(
    district_id: str,
    target: str = Query("temperature_2m_max", description="Target variable to explain"),
    horizon_days: int = Query(1, description="Horizon day in [1, 3, 5, 7]"),
):
    """Compute live local Integrated Gradients feature contributions for a specific district."""
    if target not in TARGETS:
        raise HTTPException(400, f"Invalid target. Must be one of {TARGETS}")
    if horizon_days not in HORIZONS:
        raise HTTPException(400, f"Invalid horizon_days. Must be one of {HORIZONS}")

    meta = get_district_by_id(district_id)
    bundle = _load_research_models()
    X_raw_33, _, district_ids, src = _build_latest_33_window(use_live_overlay=False)
    d_idx = district_ids.index(meta["id"])
    X_sc_33 = (
        bundle["feature_scaler"]
        .transform(X_raw_33.reshape(-1, len(DYN_FEATURES)))
        .astype(np.float32)
        .reshape(33, SEQ_LEN, len(DYN_FEATURES))
    )
    res = explain_single_district(
        bundle["stgnn"],
        X_sc_33,
        district_idx=d_idx,
        static_feats=bundle["graph"]["static_features"],
        adj_norm=bundle["graph"]["adj_norm"],
        target_scaler=bundle["target_scaler"],
        target_name=target,
        horizon_idx=HORIZONS.index(horizon_days),
    )
    return {"district": meta, "data_source": src, **res}


@router.get("/api/research/graph")
def research_graph():
    """Return 33-district spatial graph nodes, edges, and static geographic metadata."""
    if GRAPH_JSON.exists():
        data = json.loads(GRAPH_JSON.read_text(encoding="utf-8"))
    else:
        g = build_district_graph()
        data = {"summary": g["summary"], "nodes": DISTRICTS, "edges": []}
    return data


# ─────────────────────────────────────────────────────────────────────────────
# Endpoint: Probabilistic Multi-Horizon Forecast (1, 3, 5, 7-day + P10/P50/P90)
# ─────────────────────────────────────────────────────────────────────────────

@router.get("/api/forecast/research")
def research_probabilistic_forecast(
    district: str = Query("raipur", description="District ID"),
    model: str = Query("st_gnn_lstm", description="Model: st_gnn_lstm | climate_lstm | gru | xgboost"),
):
    """
    Generate probabilistic 1, 3, 5, 7-day forecast with CQR-calibrated P10/P50/P90
    intervals and IMD heatwave probability.
    """
    meta = get_district_by_id(district)
    bundle = _load_research_models()
    X_raw_33, _, district_ids, src = _build_latest_33_window(use_live_overlay=True)
    d_idx = district_ids.index(meta["id"])

    q_cal = _run_stgnn_quantiles(bundle, X_raw_33)  # (33, 4, 7, 3)
    q_dist = q_cal[d_idx]  # (4, 7, 3)

    # Optional point forecast override if user selects alternative benchmark model
    point_override = None
    if model in ("climate_lstm", "gru", "xgboost"):
        X_sc_33 = (
            bundle["feature_scaler"]
            .transform(X_raw_33.reshape(-1, len(DYN_FEATURES)))
            .astype(np.float32)
            .reshape(33, SEQ_LEN, len(DYN_FEATURES))
        )
        if model == "climate_lstm" and bundle["lstm"] is not None:
            s_t = torch.tensor(bundle["graph"]["static_features"], dtype=torch.float32)
            a_t = torch.tensor(bundle["graph"]["adj_norm"], dtype=torch.float32)
            with torch.no_grad():
                p_sc = bundle["lstm"](torch.tensor(X_sc_33[None, ...]), s_t, a_t)[0, d_idx, :, :, 1].numpy()
            point_override = bundle["target_scaler"].inverse_transform(p_sc)
        elif model == "gru" and bundle["gru"] is not None:
            with torch.no_grad():
                p_sc = bundle["gru"](torch.tensor(X_sc_33[d_idx : d_idx + 1]))[0].numpy()
            point_override = bundle["target_scaler"].inverse_transform(p_sc)
        elif model == "xgboost" and bundle["xgboost"] is not None:
            p_sc = bundle["xgboost"].predict(X_sc_33[d_idx : d_idx + 1])[0]
            point_override = bundle["target_scaler"].inverse_transform(p_sc)

    idx_tmax = TARGETS.index("temperature_2m_max")
    idx_tmin = TARGETS.index("temperature_2m_min")
    idx_tmean = TARGETS.index("temperature_2m_mean")
    idx_rain = PRECIP_TARGET_IDX
    idx_rh = TARGETS.index("relative_humidity_2m_mean")
    idx_wind = TARGETS.index("wind_speed_10m_mean")
    idx_sm = SOIL_TARGET_IDX

    elev = float(DEFAULT_ELEVATIONS_M.get(meta["id"], 320.0))
    hw_thresh = 30.0 if elev >= 500.0 else 40.0
    today = datetime.now().date()

    horizons_out = []
    for h_i, h_d in enumerate(HORIZONS):
        fdate = (today + timedelta(days=h_d)).isoformat()
        tmax_q = q_dist[h_i, idx_tmax]
        rain_q = q_dist[h_i, idx_rain]
        tmean_q = q_dist[h_i, idx_tmean]
        sm_q = q_dist[h_i, idx_sm]

        pt_tmax = float(point_override[h_i, idx_tmax]) if point_override is not None else float(tmax_q[1])
        pt_rain = max(0.0, float(point_override[h_i, idx_rain])) if point_override is not None else float(rain_q[1])
        pt_tmean = float(point_override[h_i, idx_tmean]) if point_override is not None else float(tmean_q[1])
        pt_tmin = float(point_override[h_i, idx_tmin]) if point_override is not None else float(q_dist[h_i, idx_tmin, 1])
        pt_rh = float(np.clip(point_override[h_i, idx_rh] if point_override is not None else q_dist[h_i, idx_rh, 1], 5.0, 100.0))
        pt_wind = max(0.0, float(point_override[h_i, idx_wind]) if point_override is not None else float(q_dist[h_i, idx_wind, 1]))
        pt_sm = float(np.clip(point_override[h_i, idx_sm] if point_override is not None else sm_q[1], 0.02, 0.70))

        hw_prob = heatwave_probability_from_quantiles(
            float(tmax_q[0]), float(tmax_q[1]), float(tmax_q[2]), threshold_c=hw_thresh
        )

        horizons_out.append({
            "horizon_days": h_d,
            "target_date": fdate,
            "temperature_max_c": {
                "p10": round(float(tmax_q[0]), 2),
                "p50": round(pt_tmax, 2),
                "p90": round(float(tmax_q[2]), 2),
            },
            "temperature_mean_c": {
                "p10": round(float(tmean_q[0]), 2),
                "p50": round(pt_tmean, 2),
                "p90": round(float(tmean_q[2]), 2),
            },
            "temperature_min_c": round(pt_tmin, 2),
            "rainfall_mm": {
                "p10": round(float(rain_q[0]), 2),
                "p50": round(pt_rain, 2),
                "p90": round(float(rain_q[2]), 2),
            },
            "humidity_pct": round(pt_rh, 1),
            "wind_speed_kmh": round(pt_wind, 1),
            "soil_moisture_m3m3": {
                "p10": round(float(sm_q[0]), 4),
                "p50": round(pt_sm, 4),
                "p90": round(float(sm_q[2]), 4),
            },
            "heatwave_threshold_c": hw_thresh,
            "heatwave_probability": hw_prob,
        })

    return {
        "district": meta,
        "model_selected": model,
        "uncertainty_method": "Conformalized Quantile Regression (80% P10-P90 interval)",
        "data_source": src,
        "horizons": horizons_out,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Endpoints: Real Digital Twin State Updating (EnKF)
# ─────────────────────────────────────────────────────────────────────────────

@router.get("/api/digital-twin/state")
def get_digital_twin_state():
    """Return current Digital Twin state across 33 districts (runs initial EnKF sync if needed)."""
    mgr = _get_twin_manager()
    if mgr.last_state is None:
        return assimilate_digital_twin_state()
    payload = {k: v for k, v in mgr.last_state.items() if k != "_raw_analysis"}
    payload["sync_history"] = mgr.sync_history
    return payload


@router.post("/api/digital-twin/assimilate")
def assimilate_digital_twin_state():
    """
    Execute a live Digital Twin EnKF assimilation step:
      1. Generate ST-GNN+LSTM predicted background state & spread
      2. Receive live Open-Meteo observations across 33 districts
      3. Run Localized EnKF state correction
      4. Generate revised 1, 3, 5, 7-day forecast for Raipur & statewide diagnostics
    """
    bundle = _load_research_models()
    mgr = _get_twin_manager()
    X_raw_33, obs_latest, district_ids, src = _build_latest_33_window(use_live_overlay=True)

    # Prior forecast from day t-1 window (shift window back 1 step for genuine background vs live obs)
    X_bg_win = X_raw_33.copy()
    X_bg_win[:, 1:, :] = X_raw_33[:, :-1, :]
    q_prior = _run_stgnn_quantiles(bundle, X_bg_win)  # (33, 4, 7, 3)
    pred_state = q_prior[:, 0, :, 1]  # 1-day ahead P50 -> (33, 7)
    pred_spread = np.maximum(0.05, (q_prior[:, 0, :, 2] - q_prior[:, 0, :, 0]) / 2.563)

    snapshot = mgr.step_assimilate(
        predicted_state=pred_state,
        predicted_spread=pred_spread,
        observed_state=obs_latest,
    )

    # Inject updated analysis state into latest day and produce revised forecast
    X_revised = X_raw_33.copy()
    ana_state = snapshot["_raw_analysis"]  # (33, 7)
    target_to_feat = [DYN_FEATURES.index(t) for t in TARGETS]
    for j_t, f_idx in enumerate(target_to_feat):
        X_revised[:, -1, f_idx] = ana_state[:, j_t]

    q_revised = _run_stgnn_quantiles(bundle, X_revised)
    raipur_idx = district_ids.index("raipur")
    revised_raipur = [
        {
            "horizon_days": h_d,
            "tmax_p50_c": round(float(q_revised[raipur_idx, h_i, TARGETS.index("temperature_2m_max"), 1]), 2),
            "rain_p50_mm": round(float(q_revised[raipur_idx, h_i, PRECIP_TARGET_IDX, 1]), 2),
        }
        for h_i, h_d in enumerate(HORIZONS)
    ]

    out = {k: v for k, v in snapshot.items() if k != "_raw_analysis"}
    out["data_source"] = src
    out["sync_history"] = mgr.sync_history
    out["revised_forecast_sample_raipur"] = revised_raipur
    return out


@router.get("/api/digital-twin/assimilation-eval")
def digital_twin_assimilation_evaluation():
    """Return Experiment 4 causal historical EnKF backtesting results."""
    master = _load_master_results()
    return {
        "horizons": master["exp4_assimilation_horizons"],
        "districts": master["exp4_assimilation_districts"],
        "state_update_rmse": master["exp4_state_update_rmse"],
    }


# ─────────────────────────────────────────────────────────────────────────────
# Endpoint: Scientific Extreme Climate Event Risk Engine
# ─────────────────────────────────────────────────────────────────────────────

@router.get("/api/risk/extreme-events")
def scientific_extreme_events():
    """
    Evaluate current/latest regional state across all 33 districts using:
      - IMD regional heatwave criteria (Plains >=40C & +4.5C / Hills >=30C & +4.5C)
      - SPI-30 & SPI-90 meteorological drought
      - Soil-moisture + root-zone/NDVI agricultural drought
      - Compound Heat-Drought Risk Index
      - Historical test-split detection metrics (Precision, Recall, F1, CSI, POD, FAR)
    """
    df = _load_fused_df()
    eng = _get_risk_engine()
    # Evaluate last 120 days per district so 30d/90d rolling SPI are exact
    tail_df = df.sort_values(["district_id", "date"]).groupby("district_id").tail(120)
    evaluated = eng.evaluate_dataframe(tail_df)
    latest = evaluated.sort_values("date").groupby("district_id").tail(1)

    bundle = _load_research_models()
    X_raw_33, _, district_ids, _ = _build_latest_33_window(use_live_overlay=False)
    q_cal = _run_stgnn_quantiles(bundle, X_raw_33)
    idx_tmax = TARGETS.index("temperature_2m_max")

    district_risks = []
    for _, r in latest.iterrows():
        did = str(r["district_id"])
        meta = get_district_by_id(did)
        d_idx = district_ids.index(did)
        elev = float(DEFAULT_ELEVATIONS_M.get(did, 320.0))
        hw_thresh = 30.0 if elev >= 500.0 else 40.0
        tmax_q1 = q_cal[d_idx, 0, idx_tmax]
        hw_prob = heatwave_probability_from_quantiles(float(tmax_q1[0]), float(tmax_q1[1]), float(tmax_q1[2]), hw_thresh)

        score = float(r["compound_risk_score"])
        tier = "Severe" if score >= 65 else ("High" if score >= 45 else ("Moderate" if score >= 25 else "Low"))
        rain_val = float(r["precipitation_sum"])
        heavy_rain_advisory = (
            "Heavy Precipitation Advisory (rainfall threshold exceeded; not a validated hydrodynamic flood forecast)"
            if rain_val >= 35.0
            else "None"
        )

        district_risks.append({
            "district_id": did,
            "district_name": meta["name"],
            "lat": meta["lat"],
            "lon": meta["lon"],
            "elevation_m": elev,
            "reference_date": str(r["date"]),
            "tmax_c": round(float(r["temperature_2m_max"]), 2),
            "tmax_normal_c": float(r["tmax_normal_c"]),
            "tmax_anomaly_c": float(r["tmax_anomaly_c"]),
            "imd_heatwave_active": bool(r["imd_heatwave"]),
            "heatwave_probability_24h": hw_prob,
            "spi_30": float(r["spi_30"]),
            "spi_90": float(r["spi_90"]),
            "met_drought_active": bool(r["met_drought"]),
            "soil_moisture_z": float(r["soil_moisture_z"]),
            "vegetation_z": float(r["vegetation_z"]),
            "ag_drought_index": float(r["ag_drought_index"]),
            "ag_drought_active": bool(r["ag_drought"]),
            "compound_risk_score": score,
            "compound_risk_tier": tier,
            "heavy_precipitation_advisory": heavy_rain_advisory,
        })

    master = _load_master_results()
    return {
        "methodology_note": (
            "Heatwave follows IMD regional elevation criteria; meteorological drought uses empirical SPI-30/90 "
            "fit on 2016–2022 training climatology; agricultural drought blends ERA5-Land 0–28 cm soil moisture "
            "and satellite root-zone/NDVI anomalies. Heavy rainfall flags are precipitation advisories only."
        ),
        "district_risks": sorted(district_risks, key=lambda x: x["compound_risk_score"], reverse=True),
        "historical_verification": master["exp5_extreme_events"],
    }


# ─────────────────────────────────────────────────────────────────────────────
# Endpoint: Advanced Multi-District What-If Sensitivity Simulator
# ─────────────────────────────────────────────────────────────────────────────

class AdvancedScenarioRequest(BaseModel):
    preset_id: Optional[str] = None
    district_id: str = "raipur"
    temp_delta_c: float = Field(2.0, ge=-10.0, le=10.0)
    rain_delta_pct: float = Field(-20.0, ge=-100.0, le=200.0)
    soil_moisture_delta_pct: float = Field(-15.0, ge=-80.0, le=80.0)


@router.post("/api/simulation/advanced")
def advanced_scenario_simulation(req: AdvancedScenarioRequest):
    """
    Run counterfactual ML sensitivity simulation across ALL 33 districts using
    the trained ST-GNN+LSTM model with physical plausibility validation.
    """
    t_delta = req.temp_delta_c
    r_delta = req.rain_delta_pct
    sm_delta = req.soil_moisture_delta_pct
    preset_label = "Custom Sensitivity Perturbation"

    if req.preset_id and req.preset_id in SCENARIO_PRESETS:
        p = SCENARIO_PRESETS[req.preset_id]
        t_delta = float(p["temp_delta_c"])
        r_delta = float(p["rain_delta_pct"])
        sm_delta = float(p["soil_moisture_delta_pct"])
        preset_label = str(p["label"])

    plausibility = validate_physical_plausibility(t_delta, r_delta, sm_delta)
    bundle = _load_research_models()
    X_raw_33, _, district_ids, src = _build_latest_33_window(use_live_overlay=False)
    X_pert_33 = apply_physical_perturbation_to_window(
        X_raw_33, DYN_FEATURES, t_delta, r_delta, sm_delta
    )

    q_base = _run_stgnn_quantiles(bundle, X_raw_33)   # (33, 4, 7, 3)
    q_sim = _run_stgnn_quantiles(bundle, X_pert_33)   # (33, 4, 7, 3)

    idx_tmax = TARGETS.index("temperature_2m_max")
    idx_rain = PRECIP_TARGET_IDX
    idx_sm = SOIL_TARGET_IDX

    affected = []
    for i, did in enumerate(district_ids):
        meta = get_district_by_id(did)
        b_tmax = float(q_base[i, 0, idx_tmax, 1])
        s_tmax = float(q_sim[i, 0, idx_tmax, 1])
        b_rain = float(q_base[i, 0, idx_rain, 1])
        s_rain = float(q_sim[i, 0, idx_rain, 1])
        b_sm = float(q_base[i, 0, idx_sm, 1])
        s_sm = float(q_sim[i, 0, idx_sm, 1])

        # Sensitivity risk deltas
        elev = float(DEFAULT_ELEVATIONS_M.get(did, 320.0))
        hw_thresh = 30.0 if elev >= 500.0 else 40.0
        b_heat_risk = min(100.0, max(5.0, (b_tmax / hw_thresh) * 55.0))
        s_heat_risk = min(100.0, max(5.0, (s_tmax / hw_thresh) * 55.0))
        b_drought_risk = min(100.0, max(5.0, (0.35 - b_sm) * 180.0 + max(0.0, 2.0 - b_rain) * 10.0))
        s_drought_risk = min(100.0, max(5.0, (0.35 - s_sm) * 180.0 + max(0.0, 2.0 - s_rain) * 10.0))
        ag_stress_delta = round((s_drought_risk - b_drought_risk) * 0.65 + (s_heat_risk - b_heat_risk) * 0.35, 1)

        affected.append({
            "district_id": did,
            "district_name": meta["name"],
            "baseline_tmax_c": round(b_tmax, 2),
            "simulated_tmax_c": round(s_tmax, 2),
            "delta_tmax_c": round(s_tmax - b_tmax, 2),
            "baseline_rain_mm": round(b_rain, 2),
            "simulated_rain_mm": round(s_rain, 2),
            "baseline_sm": round(b_sm, 4),
            "simulated_sm": round(s_sm, 4),
            "baseline_heat_risk": round(b_heat_risk, 1),
            "simulated_heat_risk": round(s_heat_risk, 1),
            "baseline_drought_risk": round(b_drought_risk, 1),
            "simulated_drought_risk": round(s_drought_risk, 1),
            "ag_stress_delta": ag_stress_delta,
        })

    sel_meta = get_district_by_id(req.district_id)
    selected_row = next((a for a in affected if a["district_id"] == sel_meta["id"]), affected[0])

    return {
        "scenario_label": preset_label,
        "scientific_classification": "Counterfactual ML Sensitivity Scenario (non-causal statistical response)",
        "inputs": {
            "temp_delta_c": t_delta,
            "rain_delta_pct": r_delta,
            "soil_moisture_delta_pct": sm_delta,
        },
        "presets": list(SCENARIO_PRESETS.values()),
        "plausibility": plausibility,
        "data_source": src,
        "selected_district": selected_row,
        "affected_districts": sorted(affected, key=lambda r: r["simulated_heat_risk"] + r["simulated_drought_risk"], reverse=True),
        "statewide_summary": {
            "mean_delta_tmax_c": round(float(np.mean([a["delta_tmax_c"] for a in affected])), 2),
            "mean_heat_risk_change": round(float(np.mean([a["simulated_heat_risk"] - a["baseline_heat_risk"] for a in affected])), 1),
            "mean_drought_risk_change": round(float(np.mean([a["simulated_drought_risk"] - a["baseline_drought_risk"] for a in affected])), 1),
            "high_stress_districts_count": sum(1 for a in affected if (a["simulated_heat_risk"] >= 60 or a["simulated_drought_risk"] >= 60)),
        },
    }
