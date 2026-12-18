"""
Explainable AI (XAI) Engine for ClimateTwin AI.

Provides genuine model-derived attributions (never hardcoded):
  1. **Integrated Gradients (Sundararajan et al., 2017)** on the trained `STGNNLSTM`
     neural network, attributing temperature, rainfall, and soil-moisture forecasts
     across all 16 dynamic features, 7 lag days, and seasonal splits.
  2. **TreeSHAP** on the trained `XGBoostForecaster` for fast global & local
     tabular verification across feature groups.
  3. **Feature-Group Ablation**: Quantifies actual test MAE/RMSE degradation when
     individual feature groups (`thermal`, `precipitation_moisture`, `wind_pressure_cloud`,
     `radiation_et0`, `soil_moisture_satellite`, `calendar_seasonality`) are masked.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import shap
import torch

from training.chronological_pipeline import DYN_FEATURES, TARGETS

FEATURE_GROUPS: dict[str, list[str]] = {
    "thermal": ["temperature_2m_mean", "temperature_2m_max", "temperature_2m_min"],
    "precipitation_moisture": ["precipitation_sum", "relative_humidity_2m_mean"],
    "wind_pressure_cloud": ["wind_speed_10m_mean", "surface_pressure_mean", "cloud_cover_mean"],
    "radiation_et0": ["shortwave_radiation_sum", "et0_fao_evapotranspiration"],
    "soil_moisture_satellite": [
        "soil_moisture_0_to_7cm_mean", "soil_moisture_7_to_28cm_mean",
        "soil_temperature_0_to_7cm_mean", "nasa_gwetroot",
    ],
    "calendar_seasonality": ["doy_sin", "doy_cos"],
}

FEATURE_LABELS: dict[str, str] = {
    "temperature_2m_mean": "Mean Temp (2m)",
    "temperature_2m_max": "Max Temp (2m)",
    "temperature_2m_min": "Min Temp (2m)",
    "precipitation_sum": "Rainfall",
    "relative_humidity_2m_mean": "Relative Humidity",
    "wind_speed_10m_mean": "Wind Speed (10m)",
    "surface_pressure_mean": "Surface Pressure",
    "cloud_cover_mean": "Cloud Cover",
    "shortwave_radiation_sum": "Solar Radiation",
    "et0_fao_evapotranspiration": "Evapotranspiration (ET0)",
    "soil_moisture_0_to_7cm_mean": "Soil Moisture (0–7 cm)",
    "soil_moisture_7_to_28cm_mean": "Soil Moisture (7–28 cm)",
    "soil_temperature_0_to_7cm_mean": "Soil Temp (0–7 cm)",
    "nasa_gwetroot": "NASA Root-Zone Wetness",
    "doy_sin": "Seasonality (sin DOY)",
    "doy_cos": "Seasonality (cos DOY)",
}


def _season_from_date(date_str: str) -> str:
    m = int(str(date_str)[5:7])
    if m in (12, 1, 2):
        return "DJF_Winter"
    if m in (3, 4, 5):
        return "MAM_Summer"
    if m in (6, 7, 8, 9):
        return "JJAS_Monsoon"
    return "ON_PostMonsoon"


def compute_stgnn_integrated_gradients(
    model: torch.nn.Module,
    X_sample: np.ndarray,
    static_feats: np.ndarray,
    adj_norm: np.ndarray,
    target_idx: int = 0,
    horizon_idx: int = 0,
    n_steps: int = 16,
    device: str = "cpu",
) -> np.ndarray:
    """
    Compute Integrated Gradients attribution over `X_sample` of shape (B, N, T, F).
    Uses zero baseline (which corresponds to training mean in z-score space).
    Returns attribution array of shape (B, N, T, F).
    """
    model.eval()
    x_t = torch.tensor(X_sample, dtype=torch.float32, device=device)
    baseline = torch.zeros_like(x_t)
    s_t = torch.tensor(static_feats, dtype=torch.float32, device=device)
    a_t = torch.tensor(adj_norm, dtype=torch.float32, device=device)
    adj_mask = (a_t > 0).float()

    total_grad = torch.zeros_like(x_t)
    alphas = torch.linspace(0.0, 1.0, n_steps, device=device)

    for alpha in alphas:
        x_interp = (baseline + alpha * (x_t - baseline)).detach().requires_grad_(True)
        preds = model(x_interp, s_t, a_t, adj_mask)  # (B, N, H, D, Q)
        # Attribute P50 median forecast summed across batch & districts
        target_scalar = preds[:, :, horizon_idx, target_idx, 1].sum()
        model.zero_grad()
        target_scalar.backward()
        if x_interp.grad is not None:
            total_grad += x_interp.grad.detach()

    avg_grad = total_grad / float(n_steps)
    ig = (x_t - baseline) * avg_grad
    return ig.detach().cpu().numpy()


def build_global_and_seasonal_explainability(
    model: torch.nn.Module,
    X_test: np.ndarray,
    origin_dates: np.ndarray,
    static_feats: np.ndarray,
    adj_norm: np.ndarray,
    target_scaler: Any,
    max_samples: int = 120,
    device: str = "cpu",
) -> dict[str, Any]:
    """
    Compute global, variable-wise, and seasonal Integrated Gradients importance
    for Max Temperature (`temperature_2m_max`), Rainfall (`precipitation_sum`),
    and Soil Moisture (`soil_moisture_0_to_7cm_mean`).
    """
    step = max(1, len(X_test) // max_samples)
    idx = np.arange(0, len(X_test), step)[:max_samples]
    X_sub = X_test[idx]
    dates_sub = origin_dates[idx]
    seasons = np.array([_season_from_date(d) for d in dates_sub])

    target_map = {
        "temperature_2m_max": TARGETS.index("temperature_2m_max"),
        "precipitation_sum": TARGETS.index("precipitation_sum"),
        "soil_moisture_0_to_7cm_mean": TARGETS.index("soil_moisture_0_to_7cm_mean"),
    }

    out: dict[str, Any] = {
        "method": "Integrated Gradients (ST-GNN+LSTM P50, 16-step path integral from training-mean baseline)",
        "num_explained_days": int(len(idx)),
        "targets": {},
    }

    for tname, tidx in target_map.items():
        ig = compute_stgnn_integrated_gradients(
            model, X_sub, static_feats, adj_norm,
            target_idx=tidx, horizon_idx=0, n_steps=16, device=device,
        )  # (B_sub, N, T, F)
        abs_ig_feat = np.mean(np.abs(ig), axis=(1, 2))  # (B_sub, F)
        global_scores = np.mean(abs_ig_feat, axis=0)
        norm_sum = float(np.sum(global_scores)) or 1.0
        global_pct = (global_scores / norm_sum) * 100.0

        ranking = sorted(
            [
                {
                    "feature": fname,
                    "label": FEATURE_LABELS.get(fname, fname),
                    "mean_abs_attribution": round(float(global_scores[f_i]), 5),
                    "importance_pct": round(float(global_pct[f_i]), 2),
                }
                for f_i, fname in enumerate(DYN_FEATURES)
            ],
            key=lambda r: r["importance_pct"],
            reverse=True,
        )

        # Seasonal breakdown
        seasonal_out: dict[str, list[dict[str, Any]]] = {}
        for s_name in ("DJF_Winter", "MAM_Summer", "JJAS_Monsoon", "ON_PostMonsoon"):
            s_mask = seasons == s_name
            if not np.any(s_mask):
                continue
            s_scores = np.mean(abs_ig_feat[s_mask], axis=0)
            s_sum = float(np.sum(s_scores)) or 1.0
            s_pct = (s_scores / s_sum) * 100.0
            seasonal_out[s_name] = sorted(
                [
                    {
                        "feature": fname,
                        "label": FEATURE_LABELS.get(fname, fname),
                        "importance_pct": round(float(s_pct[f_i]), 2),
                    }
                    for f_i, fname in enumerate(DYN_FEATURES)
                ],
                key=lambda r: r["importance_pct"],
                reverse=True,
            )[:6]

        # Group-level aggregation
        group_importance = []
        for gname, gcols in FEATURE_GROUPS.items():
            g_pct = sum(
                global_pct[DYN_FEATURES.index(c)] for c in gcols if c in DYN_FEATURES
            )
            group_importance.append({"group": gname, "importance_pct": round(float(g_pct), 2)})
        group_importance.sort(key=lambda x: x["importance_pct"], reverse=True)

        out["targets"][tname] = {
            "global_feature_ranking": ranking,
            "feature_group_importance": group_importance,
            "seasonal_top_drivers": seasonal_out,
        }

    return out


def explain_single_district(
    model: torch.nn.Module,
    X_window_33: np.ndarray,
    district_idx: int,
    static_feats: np.ndarray,
    adj_norm: np.ndarray,
    target_scaler: Any,
    target_name: str = "temperature_2m_max",
    horizon_idx: int = 0,
    device: str = "cpu",
) -> dict[str, Any]:
    """
    Explain a single district's forecast (signed feature contributions summed over the
    7-day lookback window, scaled into physical units).
    """
    tidx = TARGETS.index(target_name)
    model.eval()
    x_t = torch.tensor(X_window_33[None, ...], dtype=torch.float32, device=device)
    baseline = torch.zeros_like(x_t)
    s_t = torch.tensor(static_feats, dtype=torch.float32, device=device)
    a_t = torch.tensor(adj_norm, dtype=torch.float32, device=device)
    adj_mask = (a_t > 0).float()

    total_grad = torch.zeros_like(x_t)
    for alpha in torch.linspace(0.0, 1.0, 16, device=device):
        x_in = (baseline + alpha * (x_t - baseline)).detach().requires_grad_(True)
        preds = model(x_in, s_t, a_t, adj_mask)
        val = preds[0, district_idx, horizon_idx, tidx, 1]
        model.zero_grad()
        val.backward()
        if x_in.grad is not None:
            total_grad += x_in.grad.detach()

    ig = ((x_t - baseline) * (total_grad / 16.0))[0, district_idx].detach().cpu().numpy()  # (T, F)
    scale_std = float(target_scaler.scale_[tidx])
    feat_contrib = ig.sum(axis=0) * scale_std  # approximate physical contribution relative to climatological mean

    drivers = sorted(
        [
            {
                "feature": fname,
                "label": FEATURE_LABELS.get(fname, fname),
                "contribution": round(float(feat_contrib[i]), 3),
                "abs_contribution": round(abs(float(feat_contrib[i])), 3),
                "direction": "increases" if feat_contrib[i] >= 0 else "decreases",
            }
            for i, fname in enumerate(DYN_FEATURES)
        ],
        key=lambda r: r["abs_contribution"],
        reverse=True,
    )
    return {
        "target": target_name,
        "horizon_idx": horizon_idx,
        "top_drivers": drivers[:8],
    }


def run_feature_group_ablation(
    model: torch.nn.Module,
    X_test: np.ndarray,
    Y_test_raw: np.ndarray,
    static_feats: np.ndarray,
    adj_norm: np.ndarray,
    target_scaler: Any,
    device: str = "cpu",
) -> list[dict[str, Any]]:
    """
    Evaluate degradation on unseen test data when each feature group is ablated
    (masked to training mean = 0.0 in z-score space).
    """
    model.eval()
    s_t = torch.tensor(static_feats, dtype=torch.float32, device=device)
    a_t = torch.tensor(adj_norm, dtype=torch.float32, device=device)
    adj_mask = (a_t > 0).float()

    tmax_idx = TARGETS.index("temperature_2m_max")
    rain_idx = TARGETS.index("precipitation_sum")

    def _eval_masked(mask_cols: list[int]) -> tuple[float, float, float, float]:
        Xm = X_test.copy()
        if mask_cols:
            Xm[:, :, :, mask_cols] = 0.0
        preds_list = []
        with torch.no_grad():
            for i in range(0, len(Xm), 32):
                xb = torch.tensor(Xm[i : i + 32], dtype=torch.float32, device=device)
                pb = model(xb, s_t, a_t, adj_mask)[..., 1].cpu().numpy()  # P50: (b, N, H, D)
                preds_list.append(pb)
        p_sc = np.concatenate(preds_list, axis=0)
        B, N, H, D = p_sc.shape
        p_rw = target_scaler.inverse_transform(p_sc.reshape(-1, D)).reshape(B, N, H, D)
        p_rw[..., rain_idx] = np.maximum(0.0, p_rw[..., rain_idx])
        tmax_mae = float(np.mean(np.abs(p_rw[..., tmax_idx] - Y_test_raw[..., tmax_idx])))
        tmax_rmse = float(np.sqrt(np.mean((p_rw[..., tmax_idx] - Y_test_raw[..., tmax_idx]) ** 2)))
        rain_mae = float(np.mean(np.abs(p_rw[..., rain_idx] - Y_test_raw[..., rain_idx])))
        rain_rmse = float(np.sqrt(np.mean((p_rw[..., rain_idx] - Y_test_raw[..., rain_idx]) ** 2)))
        return tmax_mae, tmax_rmse, rain_mae, rain_rmse

    base_tm, base_tr, base_rm, base_rr = _eval_masked([])
    rows = [{
        "ablated_group": "none (full_features)",
        "tmax_mae_c": round(base_tm, 4),
        "tmax_rmse_c": round(base_tr, 4),
        "rain_mae_mm": round(base_rm, 4),
        "rain_rmse_mm": round(base_rr, 4),
        "delta_tmax_mae_c": 0.0,
        "delta_rain_mae_mm": 0.0,
    }]
    for gname, cols in FEATURE_GROUPS.items():
        col_indices = [DYN_FEATURES.index(c) for c in cols if c in DYN_FEATURES]
        tm, tr, rm, rr = _eval_masked(col_indices)
        rows.append({
            "ablated_group": gname,
            "tmax_mae_c": round(tm, 4),
            "tmax_rmse_c": round(tr, 4),
            "rain_mae_mm": round(rm, 4),
            "rain_rmse_mm": round(rr, 4),
            "delta_tmax_mae_c": round(tm - base_tm, 4),
            "delta_rain_mae_mm": round(rm - base_rm, 4),
        })
    return rows


def compute_xgboost_shap_summary(
    xgb_model: Any,
    X_test_flat: np.ndarray,
    max_samples: int = 400,
) -> dict[str, Any]:
    """Compute exact TreeSHAP feature importance on the 1-day Max-Temp XGBoost estimator."""
    from models.baselines import _flatten_temporal_features

    step = max(1, len(X_test_flat) // max_samples)
    X_tab = _flatten_temporal_features(X_test_flat[::step][:max_samples])
    # Estimator index 0 corresponds to (horizon=1d, target=temperature_2m_max)
    est = xgb_model.model.estimators_[0]
    explainer = shap.TreeExplainer(est)
    sv = explainer.shap_values(X_tab)  # (M, 4*F)
    n_f = len(DYN_FEATURES)
    # Collapse [last, prev, mean, std] back to original 16 climate variables
    sv_abs_grouped = np.mean(np.abs(sv).reshape(len(sv), 4, n_f), axis=(0, 1))
    total = float(np.sum(sv_abs_grouped)) or 1.0
    ranking = sorted(
        [
            {
                "feature": fname,
                "label": FEATURE_LABELS.get(fname, fname),
                "mean_abs_shap": round(float(sv_abs_grouped[i]), 5),
                "importance_pct": round(float(sv_abs_grouped[i] / total * 100.0), 2),
            }
            for i, fname in enumerate(DYN_FEATURES)
        ],
        key=lambda r: r["importance_pct"],
        reverse=True,
    )
    return {
        "method": "TreeSHAP (XGBoost 1-day Tmax)",
        "num_samples": int(len(X_tab)),
        "ranking": ranking,
    }


def compute_permutation_importance(
    stgnn_model: torch.nn.Module,
    xgb_model: Any | None,
    X_test_scaled: np.ndarray,
    Y_test_raw: np.ndarray,
    static_feats: np.ndarray,
    adj_norm: np.ndarray,
    target_scaler: Any,
    n_repeats: int = 3,
    seed: int = 42,
    device: str = "cpu",
) -> dict[str, Any]:
    """
    Model-agnostic Permutation Feature Importance across feature groups on the
    unseen chronological Test split (`2024-07-08..2026-09-13`).
    Permutes each feature group's columns across test samples (preserving marginal
    distribution while breaking temporal/cross-feature signal) without retraining.
    """
    rng = np.random.default_rng(seed)
    stgnn_model.eval()
    s_t = torch.tensor(static_feats, dtype=torch.float32, device=device)
    a_t = torch.tensor(adj_norm, dtype=torch.float32, device=device)
    adj_mask = (a_t > 0).float()

    tmax_idx = TARGETS.index("temperature_2m_max")
    rain_idx = TARGETS.index("precipitation_sum")

    def _eval_stgnn(X_in: np.ndarray) -> tuple[float, float, float, float]:
        preds_list = []
        with torch.no_grad():
            for i in range(0, len(X_in), 32):
                xb = torch.tensor(X_in[i : i + 32], dtype=torch.float32, device=device)
                pb = stgnn_model(xb, s_t, a_t, adj_mask)[..., 1].cpu().numpy()
                preds_list.append(pb)
        p_sc = np.concatenate(preds_list, axis=0)
        B, N, H, D = p_sc.shape
        p_rw = target_scaler.inverse_transform(p_sc.reshape(-1, D)).reshape(B, N, H, D)
        p_rw[..., rain_idx] = np.maximum(0.0, p_rw[..., rain_idx])
        tm_mae = float(np.mean(np.abs(p_rw[..., tmax_idx] - Y_test_raw[..., tmax_idx])))
        tm_rmse = float(np.sqrt(np.mean((p_rw[..., tmax_idx] - Y_test_raw[..., tmax_idx]) ** 2)))
        rn_mae = float(np.mean(np.abs(p_rw[..., rain_idx] - Y_test_raw[..., rain_idx])))
        rn_rmse = float(np.sqrt(np.mean((p_rw[..., rain_idx] - Y_test_raw[..., rain_idx]) ** 2)))
        return tm_mae, tm_rmse, rn_mae, rn_rmse

    def _eval_xgb(X_in: np.ndarray) -> tuple[float, float] | None:
        if xgb_model is None:
            return None
        B, N, T, F = X_in.shape
        p_sc = xgb_model.predict(X_in.reshape(B * N, T, F)).reshape(B, N, len(xgb_model.model.estimators_) // len(TARGETS), len(TARGETS))
        D = len(TARGETS)
        p_rw = target_scaler.inverse_transform(p_sc.reshape(-1, D)).reshape(B, N, -1, D)
        p_rw[..., rain_idx] = np.maximum(0.0, p_rw[..., rain_idx])
        tm_mae = float(np.mean(np.abs(p_rw[..., tmax_idx] - Y_test_raw[..., tmax_idx])))
        rn_mae = float(np.mean(np.abs(p_rw[..., rain_idx] - Y_test_raw[..., rain_idx])))
        return tm_mae, rn_mae

    base_tm, base_tr, base_rm, base_rr = _eval_stgnn(X_test_scaled)
    xgb_base = _eval_xgb(X_test_scaled)

    group_rows: list[dict[str, Any]] = []
    for gname, cols in FEATURE_GROUPS.items():
        col_indices = [DYN_FEATURES.index(c) for c in cols if c in DYN_FEATURES]
        if not col_indices:
            continue
        tm_deltas, tr_deltas, rm_deltas, rr_deltas = [], [], [], []
        xgb_tm_deltas, xgb_rm_deltas = [], []
        for _ in range(n_repeats):
            Xp = X_test_scaled.copy()
            perm_idx = rng.permutation(len(Xp))
            for ci in col_indices:
                Xp[:, :, :, ci] = Xp[perm_idx, :, :, ci]
            tm, tr, rm, rr = _eval_stgnn(Xp)
            tm_deltas.append(tm - base_tm)
            tr_deltas.append(tr - base_tr)
            rm_deltas.append(rm - base_rm)
            rr_deltas.append(rr - base_rr)
            if xgb_base is not None:
                xm = _eval_xgb(Xp)
                if xm is not None:
                    xgb_tm_deltas.append(xm[0] - xgb_base[0])
                    xgb_rm_deltas.append(xm[1] - xgb_base[1])

        row: dict[str, Any] = {
            "feature_group": gname,
            "num_features": len(col_indices),
            "stgnn_delta_tmax_mae_c": round(float(np.mean(tm_deltas)), 4),
            "stgnn_delta_tmax_mae_std": round(float(np.std(tm_deltas)), 4),
            "stgnn_delta_tmax_rmse_c": round(float(np.mean(tr_deltas)), 4),
            "stgnn_delta_rain_mae_mm": round(float(np.mean(rm_deltas)), 4),
            "stgnn_delta_rain_rmse_mm": round(float(np.mean(rr_deltas)), 4),
        }
        if xgb_tm_deltas:
            row["xgboost_delta_tmax_mae_c"] = round(float(np.mean(xgb_tm_deltas)), 4)
            row["xgboost_delta_rain_mae_mm"] = round(float(np.mean(xgb_rm_deltas)), 4)
        group_rows.append(row)

    group_rows.sort(key=lambda r: r["stgnn_delta_tmax_mae_c"], reverse=True)
    return {
        "method": "Group Permutation Importance (n_repeats=3, unseen Test split)",
        "baseline_stgnn": {
            "tmax_mae_c": round(base_tm, 4),
            "tmax_rmse_c": round(base_tr, 4),
            "rain_mae_mm": round(base_rm, 4),
            "rain_rmse_mm": round(base_rr, 4),
        },
        "groups": group_rows,
        "scientific_note": "Permutation importance reflects predictive dependence in held-out testing and is correlational, not causal proof.",
    }

