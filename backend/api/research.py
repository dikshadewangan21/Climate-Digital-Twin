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
from explainability.shap_explainer import FEATURE_LABELS, explain_single_district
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
from weather_service import live_weather_all_33
from services.forecast_verifier import (
    get_verification_history,
    get_verification_summary,
    save_forecasts_to_db,
)
from services.soil_moisture_service import get_latest_soil_moisture_map
from services.sync_scheduler import (
    build_aligned_33_window,
    execute_sync_cycle,
    get_persistent_twin_history,
    get_provider_health_summary,
    get_sync_status,
    get_twin_manager,
    load_persisted_twin_state,
)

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


def _get_twin_manager() -> DigitalTwinManager:
    return get_twin_manager()


def _load_master_results() -> dict[str, Any]:
    path = RESULTS_DIR / "master_research_results.json"
    if not path.exists():
        raise HTTPException(
            503,
            "Research experiment results not yet generated. Run `python -m evaluation.run_experiments`.",
        )
    return json.loads(path.read_text(encoding="utf-8"))


def _load_extended_validation() -> dict[str, Any]:
    path = RESULTS_DIR / "extended_validation_metrics.json"
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _compute_input_ood_flags(
    X_raw_district: np.ndarray,
    feature_scaler: Any,
    z_threshold: float = 3.5,
) -> dict[str, Any]:
    """
    Compare a district's 7-day raw input window (T=7, F=16) against the
    training-only (`2016-09-13..2022-06-30`) StandardScaler mean and scale.
    Flags anomalous inputs exceeding `|z| >= 3.5` so downstream users are warned
    when model outputs extrapolate outside validated training coverage.
    """
    mean_ = np.asarray(feature_scaler.mean_, dtype=np.float64)
    scale_ = np.maximum(np.asarray(feature_scaler.scale_, dtype=np.float64), 1e-6)
    latest = np.asarray(X_raw_district[-1], dtype=np.float64)
    z_mat = (np.asarray(X_raw_district, dtype=np.float64) - mean_) / scale_

    ignored = {"doy_sin", "doy_cos"}
    flagged: list[dict[str, Any]] = []
    moderate: list[dict[str, Any]] = []
    max_abs_z = 0.0

    for idx, fname in enumerate(DYN_FEATURES):
        if fname in ignored or scale_[idx] <= 1e-5:
            continue
        col_max_z = float(np.max(np.abs(z_mat[:, idx])))
        if col_max_z > max_abs_z:
            max_abs_z = col_max_z
        entry = {
            "feature": fname,
            "label": FEATURE_LABELS.get(fname, fname),
            "latest_value": round(float(latest[idx]), 3),
            "train_mean": round(float(mean_[idx]), 3),
            "train_std": round(float(scale_[idx]), 3),
            "max_abs_z": round(col_max_z, 2),
        }
        if col_max_z >= z_threshold:
            flagged.append(entry)
        elif col_max_z >= 2.5:
            moderate.append(entry)

    flagged.sort(key=lambda r: r["max_abs_z"], reverse=True)
    moderate.sort(key=lambda r: r["max_abs_z"], reverse=True)
    is_ood = len(flagged) > 0
    status = (
        "out_of_distribution"
        if is_ood
        else ("shifted_distribution" if len(moderate) > 0 else "in_distribution")
    )
    caveat = (
        f"Input weather exceeds {z_threshold}σ from 2016–2022 training distribution "
        f"({', '.join(f['label'] for f in flagged[:3])}); forecast & conformal reliability may degrade."
        if is_ood
        else (
            "Moderate seasonal shift (2.5–3.5σ) detected; interval coverage should be interpreted cautiously."
            if moderate
            else "All weather inputs fall within validated 2016–2022 training distribution bounds."
        )
    )
    return {
        "is_ood": is_ood,
        "status": status,
        "max_abs_z_score": round(max_abs_z, 2),
        "threshold_sigma": z_threshold,
        "reference_split": "train_2016_09_to_2022_06",
        "flagged_features": flagged,
        "moderate_shift_features": moderate[:5],
        "caveat": caveat,
    }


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


def _build_latest_33_window_with_meta(use_live_overlay: bool = True) -> dict[str, Any]:
    return build_aligned_33_window(use_live_overlay=use_live_overlay)


def _build_latest_33_window(use_live_overlay: bool = True) -> tuple[np.ndarray, np.ndarray, list[str], str]:
    """Backward-compatible wrapper returning `(X_raw, obs_latest, district_ids, data_source)`."""
    res = build_aligned_33_window(use_live_overlay=use_live_overlay)
    return res["X_raw_33"], res["obs_latest"], res["district_ids"], res["data_source"]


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
    """Return Exp 1 (7 models), Exp 2 (horizons), Exp 3 (spatial generalization), Exp 6 (ablation), and extended metrics."""
    master = _load_master_results()
    ext = _load_extended_validation()
    return {
        "exp1_model_comparison": master["exp1_model_comparison"],
        "exp1_multiseed_summary": master.get("exp1_multiseed_summary", []),
        "exp2_horizon_comparison": master["exp2_horizon_comparison"],
        "exp3_spatial_generalization": master["exp3_spatial_generalization"],
        "exp6_ablation_study": master["exp6_ablation_study"],
        "training_histories": master["training_histories"],
        "sample_actual_vs_predicted": master["sample_actual_vs_predicted"],
        "district_performance": pd.read_csv(RESULTS_DIR / "exp1_district_performance.csv").to_dict(orient="records"),
        "extended_r2_mape": ext.get("r2_and_mape_comparison", []),
        "seasonal_model_performance": ext.get("seasonal_model_performance", []),
        "dry_spell_detection": ext.get("dry_spell_detection", []),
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
    """Return global/seasonal Integrated Gradients, TreeSHAP, feature-group ablation, and permutation importance."""
    master = _load_master_results()
    ext = _load_extended_validation()
    return {
        "integrated_gradients": master["explainability"]["integrated_gradients"],
        "xgboost_treeshap": master["explainability"]["xgboost_treeshap"],
        "feature_ablation": master["exp6_feature_ablation"],
        "permutation_importance": ext.get("permutation_importance", {}),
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
    intervals, IMD heatwave probability, and automatic verification archival.
    """
    meta = get_district_by_id(district)
    bundle = _load_research_models()
    win = _build_latest_33_window_with_meta(use_live_overlay=True)
    X_raw_33 = win["X_raw_33"]
    district_ids = win["district_ids"]
    src = win["data_source"]
    dfresh = win["district_freshness"].get(meta["id"], {})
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
    today = datetime.now(timezone(timedelta(hours=5, minutes=30))).date()

    horizons_out = []
    archive_rows = []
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

        from services.rain_reliability import EXCEEDANCE_METHODOLOGY, compute_rain_exceedance_probs
        hw_prob = heatwave_probability_from_quantiles(
            float(tmax_q[0]), float(tmax_q[1]), float(tmax_q[2]), threshold_c=hw_thresh
        )
        rain_exceed = compute_rain_exceedance_probs(float(rain_q[0]), float(pt_rain), float(rain_q[2]))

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
            "rainfall_exceedance_probs": rain_exceed,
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
        archive_rows.append({
            "horizon_days": h_d,
            "target_date": fdate,
            "tmax_c": pt_tmax,
            "tmin_c": pt_tmin,
            "tmean_c": pt_tmean,
            "rainfall_mm": pt_rain,
            "uncertainty": {
                "tmax": {"p10": float(tmax_q[0]), "p50": pt_tmax, "p90": float(tmax_q[2])},
                "rainfall": {"p10": float(rain_q[0]), "p50": pt_rain, "p90": float(rain_q[2])},
            },
        })

    ood_assessment = _compute_input_ood_flags(X_raw_33[d_idx], bundle["feature_scaler"])

    try:
        save_forecasts_to_db(meta["id"], archive_rows, model_name=model)
    except Exception:
        pass

    return {
        "district": meta,
        "model_selected": model,
        "uncertainty_method": "Conformalized Quantile Regression (80% P10-P90 interval)",
        "exceedance_methodology": EXCEEDANCE_METHODOLOGY,
        "ood_assessment": ood_assessment,
        "data_source": src,
        "data_type": "forecast",
        "observed_at": dfresh.get("observed_at") or win.get("hist_tail_date"),
        "retrieved_at_utc": dfresh.get("retrieved_at_utc") or datetime.now(timezone.utc).isoformat(),
        "is_live": False,
        "is_stale": bool(dfresh.get("is_stale", win["live_count"] == 0)),
        "fallback_used": bool(dfresh.get("fallback_used", win["live_count"] == 0)),
        "soil_moisture_observed_date": dfresh.get("soil_moisture_date"),
        "soil_moisture_source": dfresh.get("soil_moisture_source"),
        "data_freshness": {
            "source": src,
            "data_type": "forecast",
            "input_is_live": bool(dfresh.get("is_live", False)),
            "observed_at": dfresh.get("observed_at") or win.get("hist_tail_date"),
            "retrieved_at_utc": dfresh.get("retrieved_at_utc"),
            "fallback_used": bool(dfresh.get("fallback_used", win["live_count"] == 0)),
            "soil_moisture_date": dfresh.get("soil_moisture_date"),
            "soil_moisture_source": dfresh.get("soil_moisture_source"),
        },
        "horizons": horizons_out,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Endpoints: Real Digital Twin State Updating (EnKF)
# ─────────────────────────────────────────────────────────────────────────────

@router.get("/api/digital-twin/state")
def get_digital_twin_state():
    """Return persisted or live Digital Twin state across all 33 districts plus scheduler telemetry."""
    mgr = _get_twin_manager()
    persisted = load_persisted_twin_state()
    if persisted is not None:
        persisted["sync_status"] = get_sync_status()
        persisted["provider_health"] = get_provider_health_summary(limit=10)
        return persisted
    if mgr.last_state is None:
        return assimilate_digital_twin_state()
    payload = {k: v for k, v in mgr.last_state.items() if k != "_raw_analysis"}
    payload["sync_history"] = mgr.sync_history
    payload["sync_status"] = get_sync_status()
    payload["provider_health"] = get_provider_health_summary(limit=10)
    return payload


@router.post("/api/digital-twin/assimilate")
def assimilate_digital_twin_state():
    """
    Execute a synchronized Digital Twin EnKF assimilation cycle using validated
    24h-aligned observations, fresh soil moisture, and persistent SQLite storage.
    """
    res = execute_sync_cycle(trigger="manual", force_refresh=True, refresh_soil=True)
    if res.get("status") == "skipped_locked":
        persisted = load_persisted_twin_state() or {}
        persisted["sync_lock_notice"] = res.get("message")
        persisted["sync_status"] = get_sync_status()
        return persisted
    res["sync_status"] = get_sync_status()
    res["provider_health"] = get_provider_health_summary(limit=10)
    return res


@router.get("/api/digital-twin/history")
def digital_twin_sync_history(limit: int = Query(30, ge=1, le=200)):
    """Persistent Digital Twin synchronization & assimilation telemetry history."""
    return {
        "history": get_persistent_twin_history(limit=limit),
        "sync_status": get_sync_status(),
    }


@router.get("/api/sync/status")
def sync_scheduler_status():
    """Return autonomous Digital Twin background scheduler health, interval, and last/next run."""
    return get_sync_status()


@router.post("/api/sync/trigger")
def trigger_manual_sync():
    """Manually trigger full 33-district weather + soil moisture + EnKF + forecast verification sync."""
    res = execute_sync_cycle(trigger="manual", force_refresh=True, refresh_soil=True)
    return {
        **res,
        "sync_status": get_sync_status(),
    }


@router.get("/api/health/providers")
def provider_health_telemetry(limit: int = Query(30, ge=1, le=100)):
    """Inspect real external weather/reanalysis provider latency, HTTP codes, and recent failures."""
    return get_provider_health_summary(limit=limit)


@router.get("/api/verification/summary")
def forecast_verification_summary():
    """Return realized 24-hour forecast accuracy metrics across horizons, districts, seasons & extremes."""
    return get_verification_summary()


@router.get("/api/verification/history")
def forecast_verification_history(
    limit: int = Query(100, ge=1, le=500),
    district_id: Optional[str] = Query(None),
):
    """Return individual verified predicted-vs-observed daily forecast records."""
    return get_verification_history(limit=limit, district_id=district_id)


@router.get("/api/verification/rainfall-regimes")
def verification_rainfall_regimes():
    """
    Return light (<2.5 mm) vs moderate (2.5-15 mm) vs heavy (>=15 mm) rainfall verification metrics,
    threshold exceedance Brier scores (>15/35/64.5 mm), and leakage-free CQR regime analysis.
    """
    from services.rain_reliability import EXCEEDANCE_METHODOLOGY, load_rainfall_regime_benchmark
    live_summary = get_verification_summary()
    return {
        "live_verification_status": live_summary["status"],
        "live_verified_count": live_summary["total_verified"],
        "live_pending_count": live_summary["pending_verification"],
        "live_by_rain_regime": live_summary.get("by_rain_regime", []),
        "exceedance_methodology": EXCEEDANCE_METHODOLOGY,
        "locked_test_regime_benchmark": load_rainfall_regime_benchmark(),
    }


@router.get("/api/verification/drift")
def verification_seasonal_drift(
    mae_threshold_c: float = Query(2.5, ge=0.5, le=10.0),
    rmse_threshold_c: float = Query(3.2, ge=0.5, le=15.0),
    picp_min_pct: float = Query(70.0, ge=20.0, le=99.0),
    rolling_days: int = Query(30, ge=7, le=365),
):
    """Return rolling and seasonal (DJF, MAM, JJAS, ON) forecast error & PICP drift monitoring."""
    from services.forecast_verifier import get_seasonal_drift_monitor
    return get_seasonal_drift_monitor(
        mae_threshold_c=mae_threshold_c,
        rmse_threshold_c=rmse_threshold_c,
        picp_min_pct=picp_min_pct,
        rolling_days=rolling_days,
    )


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
    Clearly separates:
      1. `historical_benchmark_snapshot`: Static fused-dataset baseline ending 2026-09-13 (SPI/NDVI/IMD metrics)
      2. `current_estimated_risk`: Live-updated district hazard screening from Open-Meteo + persisted soil moisture
    Backward-compatible top-level `district_risks` preserves existing UI & schema.
    """
    df = _load_fused_df()
    eng = _get_risk_engine()
    tail_df = df.sort_values(["district_id", "date"]).groupby("district_id").tail(120)
    evaluated = eng.evaluate_dataframe(tail_df)
    latest = evaluated.sort_values("date").groupby("district_id").tail(1)

    bundle = _load_research_models()
    X_raw_33, _, district_ids, _ = _build_latest_33_window(use_live_overlay=False)
    q_cal = _run_stgnn_quantiles(bundle, X_raw_33)
    idx_tmax = TARGETS.index("temperature_2m_max")

    district_risks = []
    hist_ref_dates = []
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
        ref_dt = str(r["date"])
        hist_ref_dates.append(ref_dt)
        district_risks.append({
            "district_id": did,
            "district_name": meta["name"],
            "lat": meta["lat"],
            "lon": meta["lon"],
            "elevation_m": elev,
            "reference_date": ref_dt,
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

    # Compute genuine current-date risk estimate from live weather + persisted soil moisture
    batch = live_weather_all_33(past_days=14, forecast_days=3, include_hourly=False)
    sm_map = get_latest_soil_moisture_map()
    current_risks = []
    live_n = 0
    latest_obs_at = None
    for d in DISTRICTS:
        did = d["id"]
        elev = float(DEFAULT_ELEVATIONS_M.get(did, 320.0))
        hw_thresh = 30.0 if elev >= 500.0 else 40.0
        payload = batch.get(did) or {}
        is_live = bool(payload.get("is_live", False)) and not bool(payload.get("fallback_used", False))
        if is_live:
            live_n += 1
            if latest_obs_at is None:
                latest_obs_at = payload.get("observed_at")
        cur = payload.get("current") or {}
        daily = payload.get("daily") or {}
        tmax_now = float((daily.get("temperature_2m_max") or [cur.get("temperature_2m") or 0])[-1] or 0)
        rain_14d = [float(x or 0.0) for x in (daily.get("precipitation_sum") or [])]
        rain_today = float(rain_14d[-1]) if rain_14d else 0.0
        sm_rec = sm_map.get(did)
        sm_val = float(sm_rec["soil_moisture_0_to_7cm"]) if sm_rec else None

        hw_active = tmax_now >= hw_thresh
        dry_stress = 35.0 if (sm_val is not None and sm_val < 0.16) else (20.0 if (sm_val is not None and sm_val < 0.22) else 5.0)
        heat_stress = max(0.0, min(60.0, (tmax_now - (hw_thresh - 10.0)) * 3.5))
        est_score = round(min(100.0, heat_stress + dry_stress), 1)
        est_tier = "Severe" if est_score >= 65 else ("High" if est_score >= 45 else ("Moderate" if est_score >= 25 else "Low"))

        current_risks.append({
            "district_id": did,
            "district_name": d["name"],
            "is_live_input": is_live,
            "observed_at": payload.get("observed_at"),
            "current_tmax_c": round(tmax_now, 2) if payload else None,
            "recent_rainfall_mm": round(rain_today, 2) if payload else None,
            "soil_moisture_0_to_7cm": round(sm_val, 4) if sm_val is not None else None,
            "soil_moisture_date": sm_rec.get("observed_date") if sm_rec else None,
            "soil_moisture_source": sm_rec.get("provider") if sm_rec else None,
            "imd_heatwave_threshold_exceeded": hw_active,
            "estimated_compound_risk_score": est_score,
            "estimated_risk_tier": est_tier,
        })

    master = _load_master_results()
    hist_snapshot_date = max(hist_ref_dates) if hist_ref_dates else "2026-09-13"
    sorted_hist = sorted(district_risks, key=lambda x: x["compound_risk_score"], reverse=True)
    sorted_curr = sorted(current_risks, key=lambda x: x["estimated_compound_risk_score"], reverse=True)

    return {
        "methodology_note": (
            "Heatwave follows IMD regional elevation criteria; meteorological drought uses empirical SPI-30/90 "
            "fit on 2016–2022 training climatology; agricultural drought blends ERA5-Land 0–28 cm soil moisture "
            "and satellite root-zone/NDVI anomalies. Heavy rainfall flags are precipitation advisories only."
        ),
        "historical_benchmark_snapshot": {
            "data_type": "historical_reanalysis",
            "source": "Fused Research Archive (ERA5 + ERA5-Land + NASA POWER)",
            "reference_date": hist_snapshot_date,
            "is_live": False,
            "note": f"Static end-of-archive snapshot dated {hist_snapshot_date}; NOT current conditions.",
            "district_risks": sorted_hist,
        },
        "current_estimated_risk": {
            "data_type": "estimated_from_live_and_periodic",
            "source": "Open-Meteo Live Weather + Persistent ERA5-Land / IFS Soil Moisture",
            "observed_at": latest_obs_at,
            "live_districts": live_n,
            "is_live": live_n > 0,
            "note": "Real-time hazard screening derived from live atmospheric observations and latest available soil moisture.",
            "district_risks": sorted_curr,
        },
        "data_freshness": {
            "historical_snapshot_date": hist_snapshot_date,
            "live_risk_observed_at": latest_obs_at,
            "live_districts": live_n,
        },
        "district_risks": sorted_hist,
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
        "data_type": "simulated",
        "is_live": False,
        "baseline_reference_date": "2026-09-13",
        "data_freshness": {
            "source": src,
            "data_type": "simulated",
            "baseline_reference_date": "2026-09-13",
            "is_live": False,
            "note": "Counterfactual ML perturbation sensitivity anchored to fused 2026-09-13 window.",
        },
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


@router.get("/api/admin/db-health")
def database_health_and_integrity():
    """Return SQLite WAL integrity check, table row counts, file sizes, and available snapshot backups."""
    from services.db_maintenance import get_db_health_report
    return get_db_health_report()


@router.post("/api/admin/db-backup")
def trigger_database_backup(keep_last: int = Query(5, ge=1, le=25)):
    """Execute non-blocking atomic SQLite `.backup()` snapshot with integrity check and retention pruning."""
    from services.db_maintenance import create_sqlite_backup
    return create_sqlite_backup(keep_last=keep_last)


@router.get("/api/research/export-bundle")
def export_research_bundle(
    format: str = Query("json", pattern="^(json|csv|markdown)$"),
):
    """Export publication-ready research evidence tables, trends, vulnerability rankings & caveats."""
    from fastapi.responses import JSONResponse, PlainTextResponse
    from services.research_exporter import (
        build_research_evidence_bundle,
        render_bundle_csv,
        render_bundle_markdown,
    )

    bundle = build_research_evidence_bundle()
    if format == "csv":
        return PlainTextResponse(
            content=render_bundle_csv(bundle),
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="climatetwin_research_bundle.csv"'},
        )
    if format == "markdown":
        return PlainTextResponse(
            content=render_bundle_markdown(bundle),
            media_type="text/markdown",
            headers={"Content-Disposition": 'attachment; filename="climatetwin_research_bundle.md"'},
        )
    return JSONResponse(
        content=bundle,
        headers={"Content-Disposition": 'attachment; filename="climatetwin_research_bundle.json"'},
    )

