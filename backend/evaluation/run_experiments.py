"""
Reproducible Research Experiment Pipeline (Experiments 1–6).

Executes on strictly leakage-free chronological splits with 7-day sequence + horizon purge/embargo:
  - Train:            2016-09-13 .. 2022-06-30
  - Validation:       2022-07-08 .. 2023-06-30  (early stopping & model selection)
  - Calibration:      2023-07-08 .. 2024-06-30  (disjoint CQR conformal calibration)
  - Test:             2024-07-08 .. 2026-09-13  (locked out-of-sample evaluation)

Saves all configurations, multi-seed statistics, checkpoints, CSV tables, and JSON artifacts
to `research/results/` and `backend/saved_models_research/`.
"""

from __future__ import annotations

import json
import random
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset

from assimilation.enkf import LocalizedEnKF, generate_background_ensemble
from data.imd_validation import validate_against_imd
from data.multi_source_fusion import build_fused_research_dataset
from data.open_meteo_nwp import fetch_historical_nwp_comparison
from data.satellite_ndvi import fetch_modis_ndvi_window
from explainability.shap_explainer import (
    build_global_and_seasonal_explainability,
    compute_xgboost_shap_summary,
    run_feature_group_ablation,
)
from models.baselines import (
    PersistenceBaseline,
    RandomForestForecaster,
    SeasonalClimatologyBaseline,
    XGBoostForecaster,
)
from models.gru_model import MultiHorizonGRU
from models.st_gnn_lstm import STGNNLSTM, pinball_loss
from risk.extreme_events import (
    RegionalClimatologyRiskEngine,
    compute_event_detection_metrics,
)
from training.chronological_pipeline import (
    DYN_FEATURES,
    HORIZONS,
    PRECIP_TARGET_IDX,
    SOIL_TARGET_IDX,
    TARGET_IN_FEATURE_IDX,
    TARGETS,
    prepare_chronological_dataset,
)
from uncertainty.conformal import (
    apply_conformal_adjustments,
    evaluate_uncertainty_metrics,
    fit_conformal_quantile_adjustments,
)

BASE_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BASE_DIR.parent
RESULTS_DIR = ROOT_DIR / "research" / "results"
CKPT_DIR = BASE_DIR / "saved_models_research"

SEED = 42


def set_seed(seed: int = SEED) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


def _inverse_targets(y_scaled: np.ndarray, target_scaler: Any) -> np.ndarray:
    """
    Inverse-transform scaled target array of shape (..., D) or (..., D, Q)
    and enforce physical non-negativity on rainfall and soil moisture bounds.
    """
    D = len(TARGETS)
    if y_scaled.shape[-1] == D:
        orig_shape = y_scaled.shape
        y_raw = target_scaler.inverse_transform(y_scaled.reshape(-1, D)).reshape(orig_shape)
        y_raw[..., PRECIP_TARGET_IDX] = np.maximum(0.0, y_raw[..., PRECIP_TARGET_IDX])
        y_raw[..., SOIL_TARGET_IDX] = np.clip(y_raw[..., SOIL_TARGET_IDX], 0.02, 0.70)
        return y_raw.astype(np.float32)
    elif y_scaled.ndim >= 2 and y_scaled.shape[-2] == D:
        # Quantile tensor (..., D, Q): move Q before D, inverse-transform, then move back
        swapped = np.moveaxis(y_scaled, -1, -2)  # (..., Q, D)
        sw_shape = swapped.shape
        inv = target_scaler.inverse_transform(swapped.reshape(-1, D)).reshape(sw_shape)
        y_raw = np.moveaxis(inv, -2, -1)  # (..., D, Q)
        y_raw[..., PRECIP_TARGET_IDX, :] = np.maximum(0.0, y_raw[..., PRECIP_TARGET_IDX, :])
        y_raw[..., SOIL_TARGET_IDX, :] = np.clip(y_raw[..., SOIL_TARGET_IDX, :], 0.02, 0.70)
        return y_raw.astype(np.float32)
    raise ValueError(f"Unexpected shape for _inverse_targets: {y_scaled.shape}")


def _compute_regression_metrics(y_true: np.ndarray, y_pred: np.ndarray, y_ref: np.ndarray | None = None) -> dict[str, float]:
    err = y_pred - y_true
    mae = float(np.mean(np.abs(err)))
    rmse = float(np.sqrt(np.mean(err ** 2)))
    bias = float(np.mean(err))
    out = {"mae": round(mae, 4), "rmse": round(rmse, 4), "bias": round(bias, 4)}
    if y_ref is not None:
        mse_model = float(np.mean(err ** 2))
        mse_ref = float(np.mean((y_ref - y_true) ** 2))
        ss = 1.0 - (mse_model / max(mse_ref, 1e-9))
        out["skill_score"] = round(ss, 4)
    return out


def _evaluate_model_predictions(
    model_name: str,
    y_true_raw: np.ndarray,
    y_pred_raw: np.ndarray,
    y_pers_raw: np.ndarray,
    district_ids: list[str],
    horizons: list[int] = HORIZONS,
) -> dict[str, Any]:
    """
    y_true_raw, y_pred_raw, y_pers_raw: (B, N=33, H=4, D=7)
    """
    idx_tmax = TARGETS.index("temperature_2m_max")
    idx_tmin = TARGETS.index("temperature_2m_min")
    idx_tmean = TARGETS.index("temperature_2m_mean")
    idx_rain = PRECIP_TARGET_IDX
    idx_rh = TARGETS.index("relative_humidity_2m_mean")
    idx_wind = TARGETS.index("wind_speed_10m_mean")
    idx_sm = SOIL_TARGET_IDX

    tmax_m = _compute_regression_metrics(y_true_raw[..., idx_tmax], y_pred_raw[..., idx_tmax], y_pers_raw[..., idx_tmax])
    tmin_m = _compute_regression_metrics(y_true_raw[..., idx_tmin], y_pred_raw[..., idx_tmin], y_pers_raw[..., idx_tmin])
    tmean_m = _compute_regression_metrics(y_true_raw[..., idx_tmean], y_pred_raw[..., idx_tmean], y_pers_raw[..., idx_tmean])
    rain_m = _compute_regression_metrics(y_true_raw[..., idx_rain], y_pred_raw[..., idx_rain], y_pers_raw[..., idx_rain])
    rh_m = _compute_regression_metrics(y_true_raw[..., idx_rh], y_pred_raw[..., idx_rh], y_pers_raw[..., idx_rh])
    wind_m = _compute_regression_metrics(y_true_raw[..., idx_wind], y_pred_raw[..., idx_wind], y_pers_raw[..., idx_wind])
    sm_m = _compute_regression_metrics(y_true_raw[..., idx_sm], y_pred_raw[..., idx_sm], y_pers_raw[..., idx_sm])

    rain_ev = compute_event_detection_metrics(y_true_raw[..., idx_rain] >= 2.5, y_pred_raw[..., idx_rain] >= 2.5)

    # Horizon-wise breakdown
    horizon_rows = []
    for h_i, h_d in enumerate(horizons):
        tm_h = _compute_regression_metrics(y_true_raw[:, :, h_i, idx_tmax], y_pred_raw[:, :, h_i, idx_tmax], y_pers_raw[:, :, h_i, idx_tmax])
        tmean_h = _compute_regression_metrics(y_true_raw[:, :, h_i, idx_tmean], y_pred_raw[:, :, h_i, idx_tmean], y_pers_raw[:, :, h_i, idx_tmean])
        rn_h = _compute_regression_metrics(y_true_raw[:, :, h_i, idx_rain], y_pred_raw[:, :, h_i, idx_rain], y_pers_raw[:, :, h_i, idx_rain])
        rn_ev_h = compute_event_detection_metrics(y_true_raw[:, :, h_i, idx_rain] >= 2.5, y_pred_raw[:, :, h_i, idx_rain] >= 2.5)
        horizon_rows.append({
            "model": model_name,
            "horizon_days": h_d,
            "tmax_mae": tm_h["mae"],
            "tmax_rmse": tm_h["rmse"],
            "tmax_bias": tm_h["bias"],
            "tmax_skill_score": tm_h["skill_score"],
            "tmean_mae": tmean_h["mae"],
            "tmean_rmse": tmean_h["rmse"],
            "rain_mae": rn_h["mae"],
            "rain_rmse": rn_h["rmse"],
            "rain_bias": rn_h["bias"],
            "rain_skill_score": rn_h["skill_score"],
            "rain_csi_2_5mm": rn_ev_h["csi"],
        })

    # District-wise breakdown
    district_rows = []
    for n_i, did in enumerate(district_ids):
        tm_d = _compute_regression_metrics(y_true_raw[:, n_i, :, idx_tmax], y_pred_raw[:, n_i, :, idx_tmax], y_pers_raw[:, n_i, :, idx_tmax])
        rn_d = _compute_regression_metrics(y_true_raw[:, n_i, :, idx_rain], y_pred_raw[:, n_i, :, idx_rain], y_pers_raw[:, n_i, :, idx_rain])
        district_rows.append({
            "model": model_name,
            "district_id": did,
            "tmax_mae": tm_d["mae"],
            "tmax_rmse": tm_d["rmse"],
            "tmax_bias": tm_d["bias"],
            "rain_mae": rn_d["mae"],
            "rain_rmse": rn_d["rmse"],
        })

    return {
        "summary": {
            "model": model_name,
            "tmax_mae": tmax_m["mae"],
            "tmax_rmse": tmax_m["rmse"],
            "tmax_bias": tmax_m["bias"],
            "tmax_skill_score": tmax_m["skill_score"],
            "tmin_mae": tmin_m["mae"],
            "tmin_rmse": tmin_m["rmse"],
            "tmean_mae": tmean_m["mae"],
            "tmean_rmse": tmean_m["rmse"],
            "rain_mae": rain_m["mae"],
            "rain_rmse": rain_m["rmse"],
            "rain_bias": rain_m["bias"],
            "rain_skill_score": rain_m["skill_score"],
            "rain_csi_2_5mm": rain_ev["csi"],
            "rain_pod": rain_ev["pod"],
            "rain_far": rain_ev["far"],
            "rh_mae": rh_m["mae"],
            "wind_mae": wind_m["mae"],
            "soil_moisture_mae": sm_m["mae"],
        },
        "horizon_rows": horizon_rows,
        "district_rows": district_rows,
    }


def _train_flat_pytorch_model(
    model: nn.Module,
    X_tr: np.ndarray,
    Y_tr: np.ndarray,
    X_va: np.ndarray,
    Y_va: np.ndarray,
    epochs: int = 22,
    batch_size: int = 512,
    lr: float = 1e-3,
    ckpt_path: Path | None = None,
    device: str = "cpu",
) -> dict[str, Any]:
    """Train node-independent flat PyTorch model (MultiHorizonLSTM or MultiHorizonGRU)."""
    model = model.to(device)
    tr_loader = DataLoader(
        TensorDataset(torch.tensor(X_tr), torch.tensor(Y_tr)),
        batch_size=batch_size,
        shuffle=True,
    )
    va_loader = DataLoader(
        TensorDataset(torch.tensor(X_va), torch.tensor(Y_va)),
        batch_size=1024,
        shuffle=False,
    )
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)
    loss_fn = nn.SmoothL1Loss(beta=0.5)

    best_val = float("inf")
    history = []
    best_state = None
    patience = 6
    no_imp = 0

    for ep in range(1, epochs + 1):
        model.train()
        tl = 0.0
        for xb, yb in tr_loader:
            xb, yb = xb.to(device), yb.to(device)
            opt.zero_grad()
            loss = loss_fn(model(xb), yb)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            tl += loss.item()
        sched.step()
        tl /= max(1, len(tr_loader))

        model.eval()
        vl = 0.0
        with torch.no_grad():
            for xb, yb in va_loader:
                vl += loss_fn(model(xb.to(device)), yb.to(device)).item()
        vl /= max(1, len(va_loader))
        history.append({"epoch": ep, "train_loss": round(tl, 5), "val_loss": round(vl, 5)})
        if vl < best_val:
            best_val = vl
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
            no_imp = 0
        else:
            no_imp += 1
            if no_imp >= patience:
                break

    if best_state is not None:
        model.load_state_dict(best_state)
        if ckpt_path is not None:
            torch.save(best_state, ckpt_path)
    return {"best_val_loss": round(best_val, 5), "history": history}


def _predict_flat_pytorch(model: nn.Module, X_flat: np.ndarray, device: str = "cpu") -> np.ndarray:
    model.eval()
    preds = []
    with torch.no_grad():
        for i in range(0, len(X_flat), 1024):
            xb = torch.tensor(X_flat[i : i + 1024], dtype=torch.float32, device=device)
            preds.append(model(xb).cpu().numpy())
    return np.concatenate(preds, axis=0)


def _train_stgnn_model(
    model: STGNNLSTM,
    X_tr: np.ndarray,
    Y_tr: np.ndarray,
    X_va: np.ndarray,
    Y_va: np.ndarray,
    static_feats: np.ndarray,
    adj_norm: np.ndarray,
    epochs: int = 28,
    batch_size: int = 32,
    lr: float = 1.2e-3,
    node_mask_train: np.ndarray | None = None,
    ckpt_path: Path | None = None,
    device: str = "cpu",
) -> dict[str, Any]:
    """Train spatio-temporal graph model (B, N=33, T, F) with Pinball + Huber loss."""
    model = model.to(device)
    s_t = torch.tensor(static_feats, dtype=torch.float32, device=device)
    a_t = torch.tensor(adj_norm, dtype=torch.float32, device=device)
    adj_mask = (a_t > 0).float()

    tr_loader = DataLoader(TensorDataset(torch.tensor(X_tr), torch.tensor(Y_tr)), batch_size=batch_size, shuffle=True)
    va_loader = DataLoader(TensorDataset(torch.tensor(X_va), torch.tensor(Y_va)), batch_size=64, shuffle=False)

    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=2e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)

    # Slightly emphasize shorter horizons while maintaining full 7-day learning
    h_weights = torch.tensor([1.15, 1.05, 0.95, 0.85], dtype=torch.float32, device=device).view(1, 1, 4, 1)
    n_mask_t = torch.tensor(node_mask_train, dtype=torch.bool, device=device) if node_mask_train is not None else None

    best_val = float("inf")
    best_state = None
    history = []
    no_imp = 0
    patience = 7

    for ep in range(1, epochs + 1):
        model.train()
        tl = 0.0
        for xb, yb in tr_loader:
            xb, yb = xb.to(device), yb.to(device)
            if n_mask_t is not None:
                # Zero out held-out districts' dynamic history during spatial generalization training
                xb = xb.clone()
                xb[:, ~n_mask_t, :, :] = 0.0
            opt.zero_grad()
            preds = model(xb, s_t, a_t, adj_mask)
            if n_mask_t is not None:
                loss = pinball_loss(preds[:, n_mask_t], yb[:, n_mask_t], horizon_weights=h_weights)
            else:
                loss = pinball_loss(preds, yb, horizon_weights=h_weights)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            tl += loss.item()
        sched.step()
        tl /= max(1, len(tr_loader))

        model.eval()
        vl = 0.0
        with torch.no_grad():
            for xb, yb in va_loader:
                xb, yb = xb.to(device), yb.to(device)
                preds = model(xb, s_t, a_t, adj_mask)
                if n_mask_t is not None:
                    vl += pinball_loss(preds[:, n_mask_t], yb[:, n_mask_t]).item()
                else:
                    vl += pinball_loss(preds, yb).item()
        vl /= max(1, len(va_loader))
        history.append({"epoch": ep, "train_loss": round(tl, 5), "val_loss": round(vl, 5)})
        if vl < best_val:
            best_val = vl
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
            no_imp = 0
        else:
            no_imp += 1
            if no_imp >= patience:
                break

    if best_state is not None:
        model.load_state_dict(best_state)
        if ckpt_path is not None:
            torch.save(best_state, ckpt_path)
    return {"best_val_loss": round(best_val, 5), "history": history}


def _predict_stgnn(
    model: STGNNLSTM,
    X_cube: np.ndarray,
    static_feats: np.ndarray,
    adj_norm: np.ndarray,
    device: str = "cpu",
    return_attention: bool = False,
) -> tuple[np.ndarray, np.ndarray | None]:
    model.eval()
    s_t = torch.tensor(static_feats, dtype=torch.float32, device=device)
    a_t = torch.tensor(adj_norm, dtype=torch.float32, device=device)
    adj_mask = (a_t > 0).float()

    preds = []
    attns = []
    with torch.no_grad():
        for i in range(0, len(X_cube), 64):
            xb = torch.tensor(X_cube[i : i + 64], dtype=torch.float32, device=device)
            if return_attention and i == 0:
                pb, att = model(xb, s_t, a_t, adj_mask, return_attention=True)
                attns.append(att.cpu().numpy())
            else:
                pb = model(xb, s_t, a_t, adj_mask)
            preds.append(pb.cpu().numpy())
    q_preds = np.concatenate(preds, axis=0)
    attn_mean = attns[0].mean(axis=(0, 1)) if attns else None
    return q_preds, attn_mean


def run_all_experiments(fetch_modis_if_missing: bool = False) -> dict[str, Any]:
    """Run Experiments 1–6 end-to-end and export CSV/JSON artifacts."""
    t_start = time.time()
    set_seed(SEED)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    CKPT_DIR.mkdir(parents=True, exist_ok=True)

    # Ensure optional MODIS & NWP 2025 are fetched if requested/cached
    if fetch_modis_if_missing:
        fetch_modis_ndvi_window(start_cal_date="2024-01-01", end_cal_date="2026-09-13")

    df_fused, qc_report = build_fused_research_dataset(include_modis=False, force_refresh=False)
    ds = prepare_chronological_dataset(df_fused)
    graph = ds.graph
    district_ids = graph["district_ids"]
    N = len(district_ids)

    # Save scalers & metadata for reproducible inference
    joblib.dump(ds.feature_scaler, CKPT_DIR / "feature_scaler.pkl")
    joblib.dump(ds.target_scaler, CKPT_DIR / "target_scaler.pkl")

    tr = ds.splits["train"]
    va = ds.splits["val"]
    ca = ds.splits["calib"]
    te = ds.splits["test"]

    B_tr, _, T, F_dyn = tr["X_scaled"].shape
    B_va = va["X_scaled"].shape[0]
    B_ca = ca["X_scaled"].shape[0]
    B_te = te["X_scaled"].shape[0]
    H, D = len(HORIZONS), len(TARGETS)

    X_tr_flat = tr["X_scaled"].reshape(B_tr * N, T, F_dyn)
    Y_tr_flat = tr["Y_scaled"].reshape(B_tr * N, H, D)
    X_va_flat = va["X_scaled"].reshape(B_va * N, T, F_dyn)
    Y_va_flat = va["Y_scaled"].reshape(B_va * N, H, D)
    X_te_flat = te["X_scaled"].reshape(B_te * N, T, F_dyn)

    Y_ca_raw = ca["Y_raw"]  # (B_ca, N, H, D)
    Y_te_raw = te["Y_raw"]  # (B_te, N, H, D)

    # =========================================================================
    # EXPERIMENT 1 & 2: Model Comparison & Multi-Horizon Analysis (7 Models)
    # Also executes multi-seed runs [42, 101, 202] for ML/DL variance & 95% CIs
    # =========================================================================
    predictions_raw: dict[str, np.ndarray] = {}

    # 1. Persistence Baseline
    pers = PersistenceBaseline(TARGET_IN_FEATURE_IDX, HORIZONS).fit()
    y_pers_te = pers.predict(te["X_raw"].reshape(B_te * N, T, F_dyn)).reshape(B_te, N, H, D)
    predictions_raw["Persistence"] = y_pers_te

    # 2. Seasonal Climatology Baseline (fit strictly on train split)
    tr_dids = np.tile(np.array(district_ids), B_tr)
    tr_doys = np.repeat(pd.to_datetime(tr["origin_dates"]).dayofyear.values, N)
    clim = SeasonalClimatologyBaseline(HORIZONS).fit(
        tr_dids, tr_doys, tr["Y_raw"][:, :, 0, :].reshape(B_tr * N, D)
    )
    te_dids = np.tile(np.array(district_ids), B_te)
    te_target_doys = np.repeat(te["target_doys"], N, axis=0)
    y_clim_te = clim.predict(te_dids, te_target_doys).reshape(B_te, N, H, D)
    predictions_raw["SeasonalClimatology"] = y_clim_te

    # Multi-seed training for stochastic ML/DL models (Seed 42 saved as primary model)
    SEEDS = [42, 101, 202]
    multiseed_records: list[dict[str, Any]] = []
    lstm_train_info: dict[str, Any] = {"best_val_loss": None, "history": []}
    gru_train_info: dict[str, Any] = {"best_val_loss": None, "history": []}
    stgnn_train_info: dict[str, Any] = {"best_val_loss": None, "history": []}
    stgnn_model: STGNNLSTM | None = None
    xgb_primary: XGBoostForecaster | None = None
    q_stgnn_ca_raw: np.ndarray | None = None
    q_stgnn_te_raw: np.ndarray | None = None
    gat_attn: np.ndarray | None = None

    for seed_val in SEEDS:
        is_primary = (seed_val == SEED)
        set_seed(seed_val)
        dl_epochs = 24 if is_primary else 16

        # 3. Random Forest
        rf = RandomForestForecaster(n_estimators=70, max_depth=14, random_state=seed_val)
        rf.fit(X_tr_flat[::2], Y_tr_flat[::2])
        y_rf_s = _inverse_targets(rf.predict(X_te_flat).reshape(B_te, N, H, D), ds.target_scaler)
        ev_rf = _evaluate_model_predictions("RandomForest", Y_te_raw, y_rf_s, y_pers_te, district_ids)["summary"]
        multiseed_records.append({"seed": seed_val, **ev_rf})
        if is_primary:
            predictions_raw["RandomForest"] = y_rf_s

        # 4. XGBoost
        xgb = XGBoostForecaster(n_estimators=110, max_depth=6, learning_rate=0.06, random_state=seed_val)
        xgb.fit(X_tr_flat, Y_tr_flat)
        y_xgb_s = _inverse_targets(xgb.predict(X_te_flat).reshape(B_te, N, H, D), ds.target_scaler)
        ev_xgb = _evaluate_model_predictions("XGBoost", Y_te_raw, y_xgb_s, y_pers_te, district_ids)["summary"]
        multiseed_records.append({"seed": seed_val, **ev_xgb})
        if is_primary:
            xgb_primary = xgb
            joblib.dump(xgb, CKPT_DIR / "xgboost_forecaster.pkl")
            predictions_raw["XGBoost"] = y_xgb_s

        # 5. Chronological ClimateLSTM Baseline
        set_seed(seed_val)
        lstm_m = STGNNLSTM(
            input_size=F_dyn, static_size=graph["static_features"].shape[1],
            hidden_size=96, lstm_layers=2, num_horizons=H, output_size=D,
            dropout=0.2, use_spatial_graph=False, use_gat=False,
        )
        l_info = _train_stgnn_model(
            lstm_m, tr["X_scaled"], tr["Y_scaled"], va["X_scaled"], va["Y_scaled"],
            graph["static_features"], graph["adj_norm"], epochs=dl_epochs,
            ckpt_path=(CKPT_DIR / "ablation_lstm_only.pth") if is_primary else None,
        )
        q_lstm_s, _ = _predict_stgnn(lstm_m, te["X_scaled"], graph["static_features"], graph["adj_norm"])
        y_lstm_s = _inverse_targets(q_lstm_s[..., 1], ds.target_scaler)
        ev_lstm_s = _evaluate_model_predictions("ClimateLSTM", Y_te_raw, y_lstm_s, y_pers_te, district_ids)["summary"]
        multiseed_records.append({"seed": seed_val, **ev_lstm_s})
        if is_primary:
            lstm_train_info = l_info
            predictions_raw["ClimateLSTM"] = y_lstm_s

        # 6. GRU Baseline
        set_seed(seed_val)
        gru_m = MultiHorizonGRU(input_size=F_dyn, hidden_size=96, num_layers=2, num_horizons=H, output_size=D)
        g_info = _train_flat_pytorch_model(
            gru_m, X_tr_flat, Y_tr_flat, X_va_flat, Y_va_flat,
            epochs=20 if is_primary else 14,
            ckpt_path=(CKPT_DIR / "gru_baseline.pth") if is_primary else None,
        )
        y_gru_s = _inverse_targets(_predict_flat_pytorch(gru_m, X_te_flat).reshape(B_te, N, H, D), ds.target_scaler)
        ev_gru_s = _evaluate_model_predictions("GRU", Y_te_raw, y_gru_s, y_pers_te, district_ids)["summary"]
        multiseed_records.append({"seed": seed_val, **ev_gru_s})
        if is_primary:
            gru_train_info = g_info
            predictions_raw["GRU"] = y_gru_s

        # 7. Proposed ST-GNN + LSTM (Graph Attention + LSTM + Quantiles)
        set_seed(seed_val)
        sg_m = STGNNLSTM(
            input_size=F_dyn, static_size=graph["static_features"].shape[1],
            hidden_size=96, lstm_layers=2, num_heads=4, num_horizons=H, output_size=D,
            dropout=0.2, use_spatial_graph=True, use_gat=True,
        )
        sg_info = _train_stgnn_model(
            sg_m, tr["X_scaled"], tr["Y_scaled"], va["X_scaled"], va["Y_scaled"],
            graph["static_features"], graph["adj_norm"], epochs=28 if is_primary else 16,
            ckpt_path=(CKPT_DIR / "st_gnn_lstm_best.pth") if is_primary else None,
        )
        q_ca_sc_s, _ = _predict_stgnn(sg_m, ca["X_scaled"], graph["static_features"], graph["adj_norm"])
        q_te_sc_s, attn_s = _predict_stgnn(
            sg_m, te["X_scaled"], graph["static_features"], graph["adj_norm"], return_attention=is_primary
        )
        q_ca_raw_s = _inverse_targets(q_ca_sc_s, ds.target_scaler)
        q_te_raw_s = _inverse_targets(q_te_sc_s, ds.target_scaler)

        # Disjoint Conformalized Quantile Regression (CQR) calibrated STRICTLY on Calibration split (`ca`)
        cqr_s = fit_conformal_quantile_adjustments(Y_ca_raw, q_ca_raw_s, alpha=0.20)
        q_te_cal_s = apply_conformal_adjustments(
            q_te_raw_s, cqr_s, non_negative_target_indices=[PRECIP_TARGET_IDX, SOIL_TARGET_IDX]
        )
        ev_sg_s = _evaluate_model_predictions("ST-GNN+LSTM", Y_te_raw, q_te_cal_s[..., 1], y_pers_te, district_ids)["summary"]
        multiseed_records.append({"seed": seed_val, **ev_sg_s})
        if is_primary:
            stgnn_model = sg_m
            stgnn_train_info = sg_info
            q_stgnn_ca_raw = q_ca_raw_s
            q_stgnn_te_raw = q_te_raw_s
            gat_attn = attn_s
            np.save(CKPT_DIR / "cqr_offsets.npy", cqr_s)
            q_stgnn_te_cal = q_te_cal_s
            predictions_raw["ST-GNN+LSTM"] = q_te_cal_s[..., 1]

    set_seed(SEED)
    assert stgnn_model is not None and xgb_primary is not None

    # Save multi-seed raw runs and mean ± std + 95% CI summary (df = len(SEEDS)-1 -> t_0.975 = 4.3027 for n=3)
    df_ms = pd.DataFrame(multiseed_records)
    df_ms.to_csv(RESULTS_DIR / "exp1_multiseed_runs.csv", index=False)
    ci_t = 4.3027 if len(SEEDS) == 3 else 1.96
    ms_summary_rows = []
    metric_cols = ["tmax_mae", "tmax_rmse", "tmax_skill_score", "tmean_mae", "rain_mae", "rain_rmse", "rain_csi_2_5mm", "soil_moisture_mae"]
    for mname, grp in df_ms.groupby("model", sort=False):
        row: dict[str, Any] = {"model": mname, "n_seeds": int(len(grp))}
        for col in metric_cols:
            vals = grp[col].astype(float).values
            mean_v = float(np.mean(vals))
            std_v = float(np.std(vals, ddof=1)) if len(vals) > 1 else 0.0
            ci_hw = float(ci_t * std_v / np.sqrt(len(vals))) if len(vals) > 1 else 0.0
            row[f"{col}_mean"] = round(mean_v, 4)
            row[f"{col}_std"] = round(std_v, 4)
            row[f"{col}_ci95"] = round(ci_hw, 4)
        ms_summary_rows.append(row)
    pd.DataFrame(ms_summary_rows).to_csv(RESULTS_DIR / "exp1_multiseed_summary.csv", index=False)

    # Compile Exp 1 & Exp 2 tables (Primary Seed 42 on locked Test set)
    model_summaries = []
    horizon_rows_all = []
    district_rows_all = []
    for mname, y_pred in predictions_raw.items():
        ev = _evaluate_model_predictions(mname, Y_te_raw, y_pred, y_pers_te, district_ids)
        model_summaries.append(ev["summary"])
        horizon_rows_all.extend(ev["horizon_rows"])
        district_rows_all.extend(ev["district_rows"])

    pd.DataFrame(model_summaries).to_csv(RESULTS_DIR / "exp1_model_comparison.csv", index=False)
    pd.DataFrame(horizon_rows_all).to_csv(RESULTS_DIR / "exp2_horizon_comparison.csv", index=False)
    pd.DataFrame(district_rows_all).to_csv(RESULTS_DIR / "exp1_district_performance.csv", index=False)

    # Uncertainty Validation (Before vs After Disjoint Conformal Calibration, incl. Seasonal & Extreme Regimes)
    unc_raw = evaluate_uncertainty_metrics(
        Y_te_raw, q_stgnn_te_raw, TARGETS, HORIZONS, district_ids, origin_dates=te["origin_dates"]
    )
    unc_cal = evaluate_uncertainty_metrics(
        Y_te_raw, q_stgnn_te_cal, TARGETS, HORIZONS, district_ids, origin_dates=te["origin_dates"]
    )
    (RESULTS_DIR / "uncertainty_validation.json").write_text(
        json.dumps({"calibration_split_samples": int(B_ca * N), "uncalibrated": unc_raw, "conformal_calibrated": unc_cal}, indent=2),
        encoding="utf-8",
    )

    # =========================================================================
    # Fair NWP (1-day & 3-day Previous Runs) & IMD 2025 Cross-Comparison
    # =========================================================================
    imd_val = validate_against_imd(df_fused)
    nwp_df = fetch_historical_nwp_comparison()
    nwp_comparison = None
    if nwp_df is not None and not nwp_df.empty and "nwp_tmax_prev1d" in nwp_df.columns:
        idx_tmax = TARGETS.index("temperature_2m_max")
        idx_rain = PRECIP_TARGET_IDX

        # 1-day forecast comparison: ML horizon_idx=0 (1d lead) vs Open-Meteo previous_day1
        target_dates_1d = (pd.to_datetime(te["origin_dates"]) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
        rec_1d = []
        for k, td in enumerate(target_dates_1d):
            if not td.startswith("2025-"):
                continue
            for n_i, did in enumerate(district_ids):
                rec_1d.append({
                    "date": td, "district_id": did,
                    "obs_tmax": float(Y_te_raw[k, n_i, 0, idx_tmax]),
                    "obs_rain": float(Y_te_raw[k, n_i, 0, idx_rain]),
                    "stgnn_tmax": float(predictions_raw["ST-GNN+LSTM"][k, n_i, 0, idx_tmax]),
                    "stgnn_rain": float(predictions_raw["ST-GNN+LSTM"][k, n_i, 0, idx_rain]),
                    "lstm_tmax": float(predictions_raw["ClimateLSTM"][k, n_i, 0, idx_tmax]),
                    "lstm_rain": float(predictions_raw["ClimateLSTM"][k, n_i, 0, idx_rain]),
                    "xgb_tmax": float(predictions_raw["XGBoost"][k, n_i, 0, idx_tmax]),
                })

        # 3-day forecast comparison: ML horizon_idx=1 (3d lead) vs Open-Meteo previous_day3
        target_dates_3d = (pd.to_datetime(te["origin_dates"]) + pd.Timedelta(days=3)).strftime("%Y-%m-%d")
        rec_3d = []
        for k, td in enumerate(target_dates_3d):
            if not td.startswith("2025-"):
                continue
            for n_i, did in enumerate(district_ids):
                rec_3d.append({
                    "date": td, "district_id": did,
                    "obs_tmax": float(Y_te_raw[k, n_i, 1, idx_tmax]),
                    "obs_rain": float(Y_te_raw[k, n_i, 1, idx_rain]),
                    "stgnn_tmax": float(predictions_raw["ST-GNN+LSTM"][k, n_i, 1, idx_tmax]),
                    "stgnn_rain": float(predictions_raw["ST-GNN+LSTM"][k, n_i, 1, idx_rain]),
                    "lstm_tmax": float(predictions_raw["ClimateLSTM"][k, n_i, 1, idx_tmax]),
                    "lstm_rain": float(predictions_raw["ClimateLSTM"][k, n_i, 1, idx_rain]),
                    "xgb_tmax": float(predictions_raw["XGBoost"][k, n_i, 1, idx_tmax]),
                })

        if rec_1d and rec_3d:
            m1 = pd.DataFrame(rec_1d).merge(nwp_df, on=["district_id", "date"], how="inner").dropna(subset=["nwp_tmax_prev1d", "nwp_rain_prev1d"])
            m3 = pd.DataFrame(rec_3d).merge(nwp_df, on=["district_id", "date"], how="inner").dropna(subset=["nwp_tmax_prev3d", "nwp_rain_prev3d"])
            if not m1.empty and not m3.empty:
                nwp_comparison = {
                    "year": 2025,
                    "protocol": "Fair Lead Comparison: ML 1d/3d lead vs Open-Meteo Previous-Runs previous_day1/previous_day3",
                    "lead_1d": {
                        "n_matched_samples": int(len(m1)),
                        "nwp_prev1d_tmax_mae": round(float(np.abs(m1["nwp_tmax_prev1d"] - m1["obs_tmax"]).mean()), 3),
                        "stgnn_1d_tmax_mae": round(float(np.abs(m1["stgnn_tmax"] - m1["obs_tmax"]).mean()), 3),
                        "lstm_1d_tmax_mae": round(float(np.abs(m1["lstm_tmax"] - m1["obs_tmax"]).mean()), 3),
                        "xgb_1d_tmax_mae": round(float(np.abs(m1["xgb_tmax"] - m1["obs_tmax"]).mean()), 3),
                        "nwp_prev1d_rain_mae": round(float(np.abs(m1["nwp_rain_prev1d"] - m1["obs_rain"]).mean()), 3),
                        "stgnn_1d_rain_mae": round(float(np.abs(m1["stgnn_rain"] - m1["obs_rain"]).mean()), 3),
                        "lstm_1d_rain_mae": round(float(np.abs(m1["lstm_rain"] - m1["obs_rain"]).mean()), 3),
                    },
                    "lead_3d": {
                        "n_matched_samples": int(len(m3)),
                        "nwp_prev3d_tmax_mae": round(float(np.abs(m3["nwp_tmax_prev3d"] - m3["obs_tmax"]).mean()), 3),
                        "stgnn_3d_tmax_mae": round(float(np.abs(m3["stgnn_tmax"] - m3["obs_tmax"]).mean()), 3),
                        "lstm_3d_tmax_mae": round(float(np.abs(m3["lstm_tmax"] - m3["obs_tmax"]).mean()), 3),
                        "xgb_3d_tmax_mae": round(float(np.abs(m3["xgb_tmax"] - m3["obs_tmax"]).mean()), 3),
                        "nwp_prev3d_rain_mae": round(float(np.abs(m3["nwp_rain_prev3d"] - m3["obs_rain"]).mean()), 3),
                        "stgnn_3d_rain_mae": round(float(np.abs(m3["stgnn_rain"] - m3["obs_rain"]).mean()), 3),
                        "lstm_3d_rain_mae": round(float(np.abs(m3["lstm_rain"] - m3["obs_rain"]).mean()), 3),
                    },
                }

    # =========================================================================
    # EXPERIMENT 3: Spatial Generalization (6 Geographically Held-Out Districts)
    # Protocol: Dynamic inputs of the 6 held-out nodes are masked (0.0) at inference
    # to simulate unmonitored / sensor-outage stations while neighbors remain observed.
    # =========================================================================
    exp3_csv = RESULTS_DIR / "exp3_spatial_generalization.csv"
    idx_tmax = TARGETS.index("temperature_2m_max")
    idx_tmean = TARGETS.index("temperature_2m_mean")
    idx_rain = PRECIP_TARGET_IDX

    held_out_ids = ["surguja", "jashpur", "durg", "raigarh", "bastar", "bijapur"]
    node_mask_train = np.array([did not in held_out_ids for did in district_ids], dtype=bool)
    held_out_indices = [i for i, did in enumerate(district_ids) if did in held_out_ids]

    stgnn_spatial_holdout = STGNNLSTM(
        input_size=F_dyn, static_size=graph["static_features"].shape[1],
        hidden_size=96, lstm_layers=2, num_heads=4, num_horizons=H, output_size=D,
        dropout=0.2, use_spatial_graph=True, use_gat=True,
    )
    _train_stgnn_model(
        stgnn_spatial_holdout, tr["X_scaled"], tr["Y_scaled"], va["X_scaled"], va["Y_scaled"],
        graph["static_features"], graph["adj_norm"], epochs=22, node_mask_train=node_mask_train,
    )
    X_te_zero_heldout = te["X_scaled"].copy()
    X_te_zero_heldout[:, held_out_indices, :, :] = 0.0
    q_ho_stgnn_sc, _ = _predict_stgnn(
        stgnn_spatial_holdout, X_te_zero_heldout, graph["static_features"], graph["adj_norm"]
    )
    y_ho_stgnn_raw = _inverse_targets(q_ho_stgnn_sc[..., 1], ds.target_scaler)

    lstm_spatial_holdout = STGNNLSTM(
        input_size=F_dyn, static_size=graph["static_features"].shape[1],
        hidden_size=96, lstm_layers=2, num_horizons=H, output_size=D,
        dropout=0.2, use_spatial_graph=False, use_gat=False,
    )
    _train_stgnn_model(
        lstm_spatial_holdout, tr["X_scaled"], tr["Y_scaled"], va["X_scaled"], va["Y_scaled"],
        graph["static_features"], graph["adj_norm"], epochs=22, node_mask_train=node_mask_train,
    )
    q_ho_lstm_sc, _ = _predict_stgnn(
        lstm_spatial_holdout, X_te_zero_heldout, graph["static_features"], graph["adj_norm"]
    )
    y_ho_lstm_raw = _inverse_targets(q_ho_lstm_sc[..., 1], ds.target_scaler)

    spatial_gen_rows = []
    for idx in held_out_indices:
        did = district_ids[idx]
        for mlabel, ypred in (("ST-GNN+LSTM (Spatial Transfer)", y_ho_stgnn_raw), ("LSTM (No Spatial Graph)", y_ho_lstm_raw)):
            tm_m = _compute_regression_metrics(Y_te_raw[:, idx, :, idx_tmax], ypred[:, idx, :, idx_tmax])
            tmean_m = _compute_regression_metrics(Y_te_raw[:, idx, :, idx_tmean], ypred[:, idx, :, idx_tmean])
            rn_m = _compute_regression_metrics(Y_te_raw[:, idx, :, idx_rain], ypred[:, idx, :, idx_rain])
            spatial_gen_rows.append({
                "district_id": did,
                "model": mlabel,
                "tmax_mae": tm_m["mae"],
                "tmax_rmse": tm_m["rmse"],
                "tmean_mae": tmean_m["mae"],
                "rain_mae": rn_m["mae"],
                "rain_rmse": rn_m["rmse"],
            })
    pd.DataFrame(spatial_gen_rows).to_csv(exp3_csv, index=False)

    # =========================================================================
    # EXPERIMENT 4: Causal Digital Twin Data Assimilation (EnKF vs Rolling Bias Correction Baseline)
    # Strictly causal: update at origin date k uses only observations <= origin date k.
    # =========================================================================
    enkf = LocalizedEnKF(dist_km=graph["dist_km"], n_vars=D, cutoff_km=180.0, seed=SEED)
    target_feat_indices = TARGET_IN_FEATURE_IDX

    X_no_assim = te["X_scaled"][1:].copy()
    X_bias_corr = te["X_scaled"][1:].copy()
    X_with_assim = te["X_scaled"][1:].copy()
    Y_assim_true = te["Y_raw"][1:]

    prior_q_raw = q_stgnn_te_cal[:-1, :, 0, :, :]  # 1-day forecast issued at k-1 for date k
    prior_mean_raw = prior_q_raw[..., 1]
    prior_spread_raw = np.maximum(0.05, (prior_q_raw[..., 2] - prior_q_raw[..., 0]) / 2.563)
    obs_origin_raw = te["Y_raw"][:-1, :, 0, :]     # observation realized at date k

    ana_states_raw = np.zeros_like(prior_mean_raw)
    bias_corr_states_raw = np.zeros_like(prior_mean_raw)
    running_ema_bias = np.zeros((N, D), dtype=np.float32)  # Causal 14-day EMA bias baseline

    bg_rmse_list, ana_rmse_list = [], []
    for k in range(len(prior_mean_raw)):
        ens_bg = generate_background_ensemble(
            prior_mean_raw[k], prior_spread_raw[k], enkf.spatial_chol, n_members=32, rng=enkf.rng
        )
        res_k = enkf.assimilate(ens_bg, obs_origin_raw[k])
        ana_states_raw[k] = res_k["analysis_mean"]

        # Causal bias correction baseline: blend 0.6*obs + 0.4*(prior + past_ema_bias) then update EMA bias from obs_k
        bias_adjusted_prior = np.clip(prior_mean_raw[k] + running_ema_bias, -10.0, 60.0)
        bias_adjusted_prior[:, PRECIP_TARGET_IDX] = np.maximum(0.0, bias_adjusted_prior[:, PRECIP_TARGET_IDX])
        bias_adjusted_prior[:, SOIL_TARGET_IDX] = np.clip(bias_adjusted_prior[:, SOIL_TARGET_IDX], 0.02, 0.70)
        bias_corr_states_raw[k] = bias_adjusted_prior
        running_ema_bias = 0.85 * running_ema_bias + 0.15 * (obs_origin_raw[k] - prior_mean_raw[k])

        bg_rmse_list.append(float(np.sqrt(np.mean((res_k["background_mean"][:, 0] - obs_origin_raw[k, :, 0]) ** 2))))
        ana_rmse_list.append(float(np.sqrt(np.mean((res_k["analysis_mean"][:, 0] - obs_origin_raw[k, :, 0]) ** 2))))

    prior_mean_sc = ds.target_scaler.transform(prior_mean_raw.reshape(-1, D)).reshape(len(prior_mean_raw), N, D)
    bc_mean_sc = ds.target_scaler.transform(bias_corr_states_raw.reshape(-1, D)).reshape(len(bias_corr_states_raw), N, D)
    ana_mean_sc = ds.target_scaler.transform(ana_states_raw.reshape(-1, D)).reshape(len(ana_states_raw), N, D)

    for j_t, f_idx in enumerate(target_feat_indices):
        X_no_assim[:, :, -1, f_idx] = prior_mean_sc[:, :, j_t]
        X_bias_corr[:, :, -1, f_idx] = bc_mean_sc[:, :, j_t]
        X_with_assim[:, :, -1, f_idx] = ana_mean_sc[:, :, j_t]

    q_no_assim_sc, _ = _predict_stgnn(stgnn_model, X_no_assim, graph["static_features"], graph["adj_norm"])
    q_bc_sc, _ = _predict_stgnn(stgnn_model, X_bias_corr, graph["static_features"], graph["adj_norm"])
    q_with_assim_sc, _ = _predict_stgnn(stgnn_model, X_with_assim, graph["static_features"], graph["adj_norm"])
    y_no_assim_raw = _inverse_targets(q_no_assim_sc[..., 1], ds.target_scaler)
    y_bc_raw = _inverse_targets(q_bc_sc[..., 1], ds.target_scaler)
    y_with_assim_raw = _inverse_targets(q_with_assim_sc[..., 1], ds.target_scaler)

    assim_horizon_rows = []
    for h_i, h_d in enumerate(HORIZONS):
        m_before = _compute_regression_metrics(Y_assim_true[:, :, h_i, idx_tmax], y_no_assim_raw[:, :, h_i, idx_tmax])
        m_bc = _compute_regression_metrics(Y_assim_true[:, :, h_i, idx_tmax], y_bc_raw[:, :, h_i, idx_tmax])
        m_after = _compute_regression_metrics(Y_assim_true[:, :, h_i, idx_tmax], y_with_assim_raw[:, :, h_i, idx_tmax])
        r_before = _compute_regression_metrics(Y_assim_true[:, :, h_i, idx_rain], y_no_assim_raw[:, :, h_i, idx_rain])
        r_bc = _compute_regression_metrics(Y_assim_true[:, :, h_i, idx_rain], y_bc_raw[:, :, h_i, idx_rain])
        r_after = _compute_regression_metrics(Y_assim_true[:, :, h_i, idx_rain], y_with_assim_raw[:, :, h_i, idx_rain])
        sm_before = _compute_regression_metrics(Y_assim_true[:, :, h_i, SOIL_TARGET_IDX], y_no_assim_raw[:, :, h_i, SOIL_TARGET_IDX])
        sm_bc = _compute_regression_metrics(Y_assim_true[:, :, h_i, SOIL_TARGET_IDX], y_bc_raw[:, :, h_i, SOIL_TARGET_IDX])
        sm_after = _compute_regression_metrics(Y_assim_true[:, :, h_i, SOIL_TARGET_IDX], y_with_assim_raw[:, :, h_i, SOIL_TARGET_IDX])

        # Paired 95% CI on daily district-mean Tmax MAE reduction (EnKF vs No-Assim & EnKF vs Bias-Corr)
        daily_err_before = np.abs(y_no_assim_raw[:, :, h_i, idx_tmax] - Y_assim_true[:, :, h_i, idx_tmax]).mean(axis=1)
        daily_err_bc = np.abs(y_bc_raw[:, :, h_i, idx_tmax] - Y_assim_true[:, :, h_i, idx_tmax]).mean(axis=1)
        daily_err_after = np.abs(y_with_assim_raw[:, :, h_i, idx_tmax] - Y_assim_true[:, :, h_i, idx_tmax]).mean(axis=1)
        diff_vs_no = daily_err_before - daily_err_after
        diff_vs_bc = daily_err_bc - daily_err_after
        ci95_vs_no = 1.96 * float(np.std(diff_vs_no, ddof=1) / np.sqrt(len(diff_vs_no)))
        ci95_vs_bc = 1.96 * float(np.std(diff_vs_bc, ddof=1) / np.sqrt(len(diff_vs_bc)))

        assim_horizon_rows.append({
            "horizon_days": h_d,
            "tmax_mae_before": m_before["mae"],
            "tmax_mae_bias_corr": m_bc["mae"],
            "tmax_mae_after_enkf": m_after["mae"],
            "tmax_mae_reduction_pct": round(100.0 * (m_before["mae"] - m_after["mae"]) / max(m_before["mae"], 1e-6), 2),
            "tmax_mae_diff_vs_no_ci95": round(ci95_vs_no, 4),
            "tmax_mae_diff_vs_bc_mean": round(float(np.mean(diff_vs_bc)), 4),
            "tmax_mae_diff_vs_bc_ci95": round(ci95_vs_bc, 4),
            "rain_mae_before": r_before["mae"],
            "rain_mae_bias_corr": r_bc["mae"],
            "rain_mae_after_enkf": r_after["mae"],
            "rain_mae_reduction_pct": round(100.0 * (r_before["mae"] - r_after["mae"]) / max(r_before["mae"], 1e-6), 2),
            "sm_mae_before": sm_before["mae"],
            "sm_mae_bias_corr": sm_bc["mae"],
            "sm_mae_after_enkf": sm_after["mae"],
        })

    assim_district_rows = []
    for n_i, did in enumerate(district_ids):
        mb = _compute_regression_metrics(Y_assim_true[:, n_i, :, idx_tmax], y_no_assim_raw[:, n_i, :, idx_tmax])
        mbc = _compute_regression_metrics(Y_assim_true[:, n_i, :, idx_tmax], y_bc_raw[:, n_i, :, idx_tmax])
        ma = _compute_regression_metrics(Y_assim_true[:, n_i, :, idx_tmax], y_with_assim_raw[:, n_i, :, idx_tmax])
        assim_district_rows.append({
            "district_id": did,
            "tmax_mae_before": mb["mae"],
            "tmax_mae_bias_corr": mbc["mae"],
            "tmax_mae_after_enkf": ma["mae"],
            "improvement_pct": round(100.0 * (mb["mae"] - ma["mae"]) / max(mb["mae"], 1e-6), 2),
        })

    pd.DataFrame(assim_horizon_rows).to_csv(RESULTS_DIR / "exp4_assimilation_horizons.csv", index=False)
    pd.DataFrame(assim_district_rows).to_csv(RESULTS_DIR / "exp4_assimilation_districts.csv", index=False)

    # =========================================================================
    # EXPERIMENT 5: Historical Extreme Climate Event Detection
    # Strictly separates Official IMD Heatwave from Heat Excess Event, plus
    # Agricultural Drought & Compound Heat-Drought, and saves district-wise CSV.
    # =========================================================================
    risk_engine = RegionalClimatologyRiskEngine().fit(df_fused, train_end="2022-06-30")
    df_risk = risk_engine.evaluate_dataframe(df_fused)
    df_risk["date_str"] = pd.to_datetime(df_risk["date"]).dt.strftime("%Y-%m-%d")

    risk_dict = {
        (str(r.district_id), str(r.date_str)): (
            bool(r.imd_heatwave),
            bool(r.heat_excess_event),
            bool(r.ag_drought),
            bool(r.compound_drought_heat),
            float(r.vegetation_z),
            float(r.spi_30),
        )
        for r in df_risk[
            ["district_id", "date_str", "imd_heatwave", "heat_excess_event", "ag_drought", "compound_drought_heat", "vegetation_z", "spi_30"]
        ].itertuples(index=False)
    }

    extreme_eval_rows = []
    extreme_district_acc: dict[tuple[str, str, str], list[list[bool]]] = {}
    for h_i, h_d in enumerate(HORIZONS):
        t_dates = (pd.to_datetime(te["origin_dates"]) + pd.Timedelta(days=h_d)).strftime("%Y-%m-%d")
        obs_imd_list, pred_imd_stgnn, pred_imd_lstm = [], [], []
        obs_hx_list, pred_hx_stgnn, pred_hx_lstm = [], [], []
        obs_ag_list, pred_ag_stgnn, pred_ag_lstm = [], [], []
        obs_cmp_list, pred_cmp_stgnn, pred_cmp_lstm = [], [], []

        for k, td in enumerate(t_dates):
            wk = int(np.clip((pd.Timestamp(str(td)).dayofyear - 1) // 7, 0, 52))
            for n_i, did in enumerate(district_ids):
                r_tup = risk_dict.get((did, td))
                if r_tup is None:
                    continue
                obs_imd, obs_hx, obs_ag, obs_cmp, veg_z_obs, spi30_obs = r_tup
                tmax_norm, tmax_std, tmax_p90 = risk_engine.tmax_stats.get((did, wk), (32.0, 2.5, 36.0))
                sm_m, sm_s = risk_engine.sm_stats.get((did, wk), (0.25, 0.06))
                elev = float(graph["elevations_m"].get(did, 320.0))
                thresh = 30.0 if elev >= 500.0 else 40.0

                obs_imd_list.append(obs_imd)
                obs_hx_list.append(obs_hx)
                obs_ag_list.append(obs_ag)
                obs_cmp_list.append(obs_cmp)

                for mname, ysrc, imd_acc, hx_acc, ag_acc, cmp_acc in (
                    ("ST-GNN+LSTM", predictions_raw["ST-GNN+LSTM"], pred_imd_stgnn, pred_hx_stgnn, pred_ag_stgnn, pred_cmp_stgnn),
                    ("ClimateLSTM", predictions_raw["ClimateLSTM"], pred_imd_lstm, pred_hx_lstm, pred_ag_lstm, pred_cmp_lstm),
                ):
                    ptmax = float(ysrc[k, n_i, h_i, idx_tmax])
                    psm = float(ysrc[k, n_i, h_i, SOIL_TARGET_IDX])
                    panom = ptmax - tmax_norm
                    is_imd = ((ptmax >= thresh) and (panom >= 4.5)) or (elev < 500.0 and ptmax >= 45.0)
                    is_hx = is_imd or ((ptmax >= tmax_p90) and (panom >= 3.5))
                    sm_z_pred = (psm - sm_m) / sm_s
                    ag_idx_pred = -0.65 * sm_z_pred - 0.35 * veg_z_obs
                    is_ag = ag_idx_pred >= 1.0

                    s_heat = float(np.clip((panom / max(tmax_std, 1.0)) / 2.5, 0.0, 1.0)) * (1.0 if ptmax >= 32.0 else 0.35)
                    s_rain = float(np.clip(-spi30_obs / 2.0, 0.0, 1.0))
                    s_soil = float(np.clip(-sm_z_pred / 2.0, 0.0, 1.0))
                    s_veg = float(np.clip(-veg_z_obs / 2.0, 0.0, 1.0))
                    is_cmp = (100.0 * (0.35 * s_heat + 0.25 * s_rain + 0.25 * s_soil + 0.15 * s_veg)) >= 55.0

                    imd_acc.append(bool(is_imd))
                    hx_acc.append(bool(is_hx))
                    ag_acc.append(bool(is_ag))
                    cmp_acc.append(bool(is_cmp))

                    for ev_lbl, ob_v, pr_v in (
                        ("Official_IMD_Heatwave", obs_imd, is_imd),
                        ("Heat_Excess_Event", obs_hx, is_hx),
                        ("Agricultural_Drought", obs_ag, is_ag),
                        ("Compound_Heat_Drought", obs_cmp, is_cmp),
                    ):
                        key_d = (ev_lbl, did, mname)
                        if key_d not in extreme_district_acc:
                            extreme_district_acc[key_d] = [[], []]
                        extreme_district_acc[key_d][0].append(bool(ob_v))
                        extreme_district_acc[key_d][1].append(bool(pr_v))

        for ev_name, obs_b, pred_s, pred_l in (
            ("Official_IMD_Heatwave", obs_imd_list, pred_imd_stgnn, pred_imd_lstm),
            ("Heat_Excess_Event", obs_hx_list, pred_hx_stgnn, pred_hx_lstm),
            ("Agricultural_Drought", obs_ag_list, pred_ag_stgnn, pred_ag_lstm),
            ("Compound_Heat_Drought", obs_cmp_list, pred_cmp_stgnn, pred_cmp_lstm),
        ):
            m_s = compute_event_detection_metrics(obs_b, pred_s)
            m_l = compute_event_detection_metrics(obs_b, pred_l)
            extreme_eval_rows.append({"event_type": ev_name, "horizon_days": h_d, "model": "ST-GNN+LSTM", **m_s})
            extreme_eval_rows.append({"event_type": ev_name, "horizon_days": h_d, "model": "ClimateLSTM", **m_l})

    pd.DataFrame(extreme_eval_rows).to_csv(RESULTS_DIR / "exp5_extreme_events.csv", index=False)

    extreme_dist_rows = []
    for (ev_lbl, did, mname), (obs_vec, pred_vec) in sorted(extreme_district_acc.items()):
        md = compute_event_detection_metrics(obs_vec, pred_vec)
        extreme_dist_rows.append({"event_type": ev_lbl, "district_id": did, "model": mname, **md})
    pd.DataFrame(extreme_dist_rows).to_csv(RESULTS_DIR / "exp5_extreme_events_districts.csv", index=False)

    # =========================================================================
    # EXPERIMENT 6: Ablation Study (Architecture + Feature Groups + Explainability)
    # =========================================================================
    gcn_ckpt = CKPT_DIR / "ablation_gcn_lstm.pth"
    gcn_model = STGNNLSTM(
        input_size=F_dyn, static_size=graph["static_features"].shape[1],
        hidden_size=96, lstm_layers=2, num_horizons=H, output_size=D,
        dropout=0.2, use_spatial_graph=True, use_gat=False,
    )
    _train_stgnn_model(
        gcn_model, tr["X_scaled"], tr["Y_scaled"], va["X_scaled"], va["Y_scaled"],
        graph["static_features"], graph["adj_norm"], epochs=24, ckpt_path=gcn_ckpt,
    )
    q_gcn_sc, _ = _predict_stgnn(gcn_model, te["X_scaled"], graph["static_features"], graph["adj_norm"])
    y_gcn_raw = _inverse_targets(q_gcn_sc[..., 1], ds.target_scaler)

    ev_lstm = _evaluate_model_predictions("1. LSTM (Temporal Only)", Y_te_raw, predictions_raw["ClimateLSTM"], y_pers_te, district_ids)["summary"]
    ev_gcn = _evaluate_model_predictions("2. LSTM + Spatial Graph (GCN)", Y_te_raw, y_gcn_raw, y_pers_te, district_ids)["summary"]
    ev_stgnn = _evaluate_model_predictions("3. ST-GNN (GAT) + LSTM", Y_te_raw, predictions_raw["ST-GNN+LSTM"], y_pers_te, district_ids)["summary"]
    ev_enkf = _evaluate_model_predictions("4. ST-GNN + LSTM + EnKF", Y_assim_true, y_with_assim_raw, y_pers_te[1:], district_ids)["summary"]

    ablation_rows = [
        {**ev_lstm, "picp_80": None, "crps": None},
        {**ev_gcn, "picp_80": None, "crps": None},
        {**ev_stgnn, "picp_80": unc_raw["overall"]["picp"], "crps": unc_raw["overall"]["crps"]},
        {**ev_stgnn, "model": "3b. ST-GNN + LSTM + CQR Uncertainty", "picp_80": unc_cal["overall"]["picp"], "crps": unc_cal["overall"]["crps"]},
        {**ev_enkf, "picp_80": unc_cal["overall"]["picp"], "crps": unc_cal["overall"]["crps"]},
    ]
    pd.DataFrame(ablation_rows).to_csv(RESULTS_DIR / "exp6_ablation_study.csv", index=False)

    # Explainability (Integrated Gradients + TreeSHAP + Feature-Group Ablation)
    ig_summary = build_global_and_seasonal_explainability(
        stgnn_model, te["X_scaled"], te["origin_dates"],
        graph["static_features"], graph["adj_norm"], ds.target_scaler,
    )
    xgb_shap = compute_xgboost_shap_summary(xgb_primary, X_te_flat)
    feat_ablation = run_feature_group_ablation(
        stgnn_model, te["X_scaled"], Y_te_raw,
        graph["static_features"], graph["adj_norm"], ds.target_scaler,
    )
    pd.DataFrame(feat_ablation).to_csv(RESULTS_DIR / "exp6_feature_ablation.csv", index=False)

    # Sample actual vs predicted time series for key districts (Raipur, Bastar, Surguja) at 1-day lead
    sample_series: dict[str, list[dict[str, Any]]] = {}
    for did in ("raipur", "bastar", "surguja"):
        n_idx = district_ids.index(did)
        rows_s = []
        start_k = max(0, B_te - 180)
        for k in range(start_k, B_te):
            target_d = (pd.Timestamp(str(te["origin_dates"][k])) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
            rows_s.append({
                "date": target_d,
                "actual_tmax": round(float(Y_te_raw[k, n_idx, 0, idx_tmax]), 2),
                "stgnn_p10_tmax": round(float(q_stgnn_te_cal[k, n_idx, 0, idx_tmax, 0]), 2),
                "stgnn_p50_tmax": round(float(q_stgnn_te_cal[k, n_idx, 0, idx_tmax, 1]), 2),
                "stgnn_p90_tmax": round(float(q_stgnn_te_cal[k, n_idx, 0, idx_tmax, 2]), 2),
                "lstm_tmax": round(float(predictions_raw["ClimateLSTM"][k, n_idx, 0, idx_tmax]), 2),
                "xgb_tmax": round(float(predictions_raw["XGBoost"][k, n_idx, 0, idx_tmax]), 2),
                "actual_rain": round(float(Y_te_raw[k, n_idx, 0, idx_rain]), 2),
                "stgnn_p50_rain": round(float(q_stgnn_te_cal[k, n_idx, 0, idx_rain, 1]), 2),
                "lstm_rain": round(float(predictions_raw["ClimateLSTM"][k, n_idx, 0, idx_rain]), 2),
            })
        sample_series[did] = rows_s

    master_results = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "seed": SEED,
        "multiseed_seeds": SEEDS,
        "runtime_seconds": round(time.time() - t_start, 2),
        "split_metadata": ds.split_metadata,
        "qc_summary": qc_report,
        "imd_2025_validation": imd_val,
        "nwp_2025_comparison": nwp_comparison,
        "exp1_model_comparison": model_summaries,
        "exp1_multiseed_summary": ms_summary_rows,
        "exp2_horizon_comparison": horizon_rows_all,
        "exp3_spatial_generalization": spatial_gen_rows,
        "exp4_assimilation_horizons": assim_horizon_rows,
        "exp4_assimilation_districts": assim_district_rows,
        "exp4_state_update_rmse": {
            "background_tmax_rmse_mean": round(float(np.mean(bg_rmse_list)), 4),
            "analysis_tmax_rmse_mean": round(float(np.mean(ana_rmse_list)), 4),
        },
        "exp5_extreme_events": extreme_eval_rows,
        "exp6_ablation_study": ablation_rows,
        "exp6_feature_ablation": feat_ablation,
        "uncertainty_uncalibrated": unc_raw,
        "uncertainty_conformal_calibrated": unc_cal,
        "explainability": {
            "integrated_gradients": ig_summary,
            "xgboost_treeshap": xgb_shap,
        },
        "training_histories": {
            "stgnn_lstm": stgnn_train_info["history"],
            "climate_lstm_chronological": lstm_train_info["history"],
            "gru_baseline": gru_train_info["history"],
        },
        "gat_mean_attention_shape": list(gat_attn.shape) if gat_attn is not None else None,
        "sample_actual_vs_predicted": sample_series,
    }

    (RESULTS_DIR / "master_research_results.json").write_text(
        json.dumps(master_results, indent=2),
        encoding="utf-8",
    )
    if gat_attn is not None:
        np.save(RESULTS_DIR / "gat_mean_attention.npy", gat_attn)

    return master_results


if __name__ == "__main__":
    res = run_all_experiments(fetch_modis_if_missing=False)
    print("Experiments completed in", res["runtime_seconds"], "s")
    print(pd.DataFrame(res["exp1_model_comparison"]).to_string(index=False))
