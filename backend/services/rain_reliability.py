"""
Module 1 — Rainfall Exceedance Probability, Brier Verification & Regime-Conditional CQR Analysis.

Derivation Methodology (Documented for API Consumers & Research Reproducibility):
  Given non-negative Conformalized Quantile Regression (CQR) forecast quantiles
  [P10, P50, P90] corresponding to cumulative probabilities [0.10, 0.50, 0.90]:
    1. Interior Piecewise-Linear Quantile CDF Interpolation (0 <= x <= P90):
       - For 0 <= x <= P10 (when P10 > 0):  F(x) = 0.10 * (x / P10)
       - For P10 < x <= P50 (when P50 > P10): F(x) = 0.10 + 0.40 * ((x - P10) / (P50 - P10))
       - For P50 < x <= P90 (when P90 > P50): F(x) = 0.50 + 0.40 * ((x - P50) / (P90 - P50))
       If flat zero quantiles occur (e.g. P10 == P50 == 0), probability mass concentrates at 0
       so F(0) = 0.50 (or 0.90 when P90 == 0) before entering the upper tail.
    2. Upper-Tail Heavy-Rain Shifted Exponential Survival Function (x > P90):
       Because Chhattisgarh storm totals (>35 mm, >64.5 mm IMD Heavy Rain) exceed standard
       P90 thresholds, truncating CDF at 1.0 would assign zero probability to extreme events.
       Instead, above P90 we join a shifted exponential survival tail anchored at F(P90) = 0.90:
           P(R > x | x > P90) = 0.10 * exp(-(x - P90) / max(1.5, P90 - P50))
       where 1.5 mm is the minimum noise floor scale for dry/near-zero intervals.
       This guarantees strict monotonicity P(>15) >= P(>35) >= P(>64.5) within [0, 1].
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import torch

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BACKEND_DIR.parent
RESULTS_DIR = ROOT_DIR / "research" / "results"
RAIN_REGIME_JSON = RESULTS_DIR / "rainfall_regime_calibration.json"

RAINFALL_THRESHOLDS_MM = (15.0, 35.0, 64.5)

EXCEEDANCE_METHODOLOGY: dict[str, Any] = {
    "method": "Piecewise-Linear Quantile CDF Interpolation (0..P90) + Shifted Exponential Upper-Tail Survival (>P90)",
    "quantile_levels": [0.10, 0.50, 0.90],
    "upper_tail_equation": "P(R > x | x > P90) = 0.10 * exp(-(x - P90) / max(1.5, P90 - P50))",
    "noise_floor_scale_mm": 1.5,
    "thresholds_mm": {
        "gt_15mm": 15.0,
        "gt_35mm": 35.0,
        "gt_64_5mm": 64.5,
    },
    "note": "Heavy rainfall (>64.5 mm) reflects IMD pluvial extreme threshold, not a hydrodynamic riverine flood model.",
}


def classify_rain_regime(obs_rain_mm: float) -> str:
    val = max(0.0, float(obs_rain_mm))
    if val >= 15.0:
        return "heavy"
    if val >= 2.5:
        return "moderate"
    return "light"


def _exceedance_prob_single(x_mm: float, p10: float, p50: float, p90: float) -> float:
    """Compute P(R > x_mm) from monotone non-negative (p10, p50, p90) quantiles."""
    p10 = max(0.0, float(p10))
    p50 = max(p10, float(p50))
    p90 = max(p50, float(p90))
    x = float(x_mm)

    if x <= 0.0:
        return 1.0 if p10 > 0.0 else 0.5

    if x <= p90:
        if x <= p10 and p10 > 1e-6:
            cdf = 0.10 * (x / p10)
        elif x <= p50 and (p50 - p10) > 1e-6:
            cdf = 0.10 + 0.40 * ((x - p10) / (p50 - p10))
        elif (p90 - p50) > 1e-6:
            base = 0.50 if p50 > 0.0 or x > p50 else 0.50
            cdf = base + 0.40 * ((x - p50) / (p90 - p50))
        else:
            cdf = 0.90
        return float(max(0.0, min(1.0, 1.0 - cdf)))

    scale = max(1.5, p90 - p50)
    surv = 0.10 * math.exp(-(x - p90) / scale)
    return float(max(0.0, min(0.10, surv)))


def compute_rain_exceedance_probs(p10: float, p50: float, p90: float) -> dict[str, Any]:
    """Return calibrated threshold exceedance probabilities and plain-language explanation."""
    p15 = round(_exceedance_prob_single(15.0, p10, p50, p90), 4)
    p35 = min(p15, round(_exceedance_prob_single(35.0, p10, p50, p90), 4))
    p64 = min(p35, round(_exceedance_prob_single(64.5, p10, p50, p90), 4))

    spread = round(max(0.0, float(p90) - float(p10)), 2)
    if p64 >= 0.15:
        summary = f"Elevated IMD heavy-rain tail signal ({round(p64 * 100, 1)}% >64.5 mm); wide spread ({spread} mm)."
    elif p15 >= 0.25:
        summary = f"Moderate convective rain risk ({round(p15 * 100, 1)}% chance of >=15 mm within P10–P90 spread of {spread} mm)."
    else:
        summary = f"Low heavy-rain probability ({round(p15 * 100, 1)}% >15 mm); 80% of expected outcomes fall between {round(p10, 1)}–{round(p90, 1)} mm."

    return {
        "gt_15mm": p15,
        "gt_35mm": p35,
        "gt_64_5mm": p64,
        "gt_15mm_pct": round(p15 * 100.0, 1),
        "gt_35mm_pct": round(p35 * 100.0, 1),
        "gt_64_5mm_pct": round(p64 * 100.0, 1),
        "interval_width_mm": spread,
        "plain_language_summary": summary,
    }


def _vectorized_exceedance_prob(threshold_mm: float, q_arr: np.ndarray) -> np.ndarray:
    """Fast vectorized P(R > threshold_mm) for shape (..., 3) quantile arrays."""
    p10 = np.maximum(0.0, q_arr[..., 0])
    p50 = np.maximum(p10, q_arr[..., 1])
    p90 = np.maximum(p50, q_arr[..., 2])
    x = float(threshold_mm)

    cdf = np.full(p10.shape, 0.90, dtype=np.float64)
    in_0_10 = (x <= p10) & (p10 > 1e-6)
    in_10_50 = (~in_0_10) & (x <= p50) & ((p50 - p10) > 1e-6)
    in_50_90 = (~in_0_10) & (~in_10_50) & (x <= p90) & ((p90 - p50) > 1e-6)

    cdf = np.where(in_0_10, 0.10 * (x / np.maximum(p10, 1e-6)), cdf)
    cdf = np.where(in_10_50, 0.10 + 0.40 * ((x - p10) / np.maximum(p50 - p10, 1e-6)), cdf)
    cdf = np.where(in_50_90, 0.50 + 0.40 * ((x - p50) / np.maximum(p90 - p50, 1e-6)), cdf)

    surv_interior = np.clip(1.0 - cdf, 0.0, 1.0)
    scale = np.maximum(1.5, p90 - p50)
    surv_tail = 0.10 * np.exp(-np.maximum(0.0, x - p90) / scale)
    return np.where(x <= p90, surv_interior, surv_tail)


def evaluate_regime_metrics(y_true: np.ndarray, q_rain: np.ndarray) -> dict[str, Any]:
    """
    Evaluate rainfall forecast MAE, P10-P90 PICP, MPIW, and Brier scores (15/35/64.5 mm)
    overall and broken down by light (<2.5), moderate (2.5-15), and heavy (>=15) regimes.
    y_true: (...), q_rain: (..., 3)
    """
    p10 = q_rain[..., 0]
    p50 = q_rain[..., 1]
    p90 = q_rain[..., 2]

    prob15 = _vectorized_exceedance_prob(15.0, q_rain)
    prob35 = np.minimum(prob15, _vectorized_exceedance_prob(35.0, q_rain))
    prob64 = np.minimum(prob35, _vectorized_exceedance_prob(64.5, q_rain))

    ind15 = (y_true > 15.0).astype(np.float64)
    ind35 = (y_true > 35.0).astype(np.float64)
    ind64 = (y_true > 64.5).astype(np.float64)

    regimes = {
        "overall": np.ones_like(y_true, dtype=bool),
        "light_lt_2_5mm": y_true < 2.5,
        "moderate_2_5_to_15mm": (y_true >= 2.5) & (y_true < 15.0),
        "heavy_ge_15mm": y_true >= 15.0,
        "very_heavy_ge_35mm": y_true >= 35.0,
        "imd_heavy_ge_64_5mm": y_true >= 64.5,
    }

    breakdown: dict[str, Any] = {}
    for key, mask in regimes.items():
        n = int(np.sum(mask))
        if n == 0:
            breakdown[key] = {"n_samples": 0}
            continue
        yt = y_true[mask]
        l_bound = p10[mask]
        med = p50[mask]
        u_bound = p90[mask]
        breakdown[key] = {
            "n_samples": n,
            "pct_of_samples": round(100.0 * n / y_true.size, 2),
            "mae_mm": round(float(np.mean(np.abs(med - yt))), 3),
            "bias_mm": round(float(np.mean(med - yt)), 3),
            "picp_80_pct": round(100.0 * float(np.mean((yt >= l_bound) & (yt <= u_bound))), 2),
            "mpiw_mm": round(float(np.mean(u_bound - l_bound)), 3),
        }

    brier_scores = {
        "brier_gt_15mm": round(float(np.mean((prob15 - ind15) ** 2)), 5),
        "brier_gt_35mm": round(float(np.mean((prob35 - ind35) ** 2)), 5),
        "brier_gt_64_5mm": round(float(np.mean((prob64 - ind64) ** 2)), 5),
        "climatology_base_rate_15mm": round(float(np.mean(ind15)), 4),
        "climatology_base_rate_35mm": round(float(np.mean(ind35)), 4),
        "climatology_base_rate_64_5mm": round(float(np.mean(ind64)), 4),
    }

    return {"regimes": breakdown, "brier_scores": brier_scores}


def run_and_cache_rainfall_regime_analysis() -> dict[str, Any]:
    """
    Evaluate locked trained `st_gnn_lstm_best.pth` on disjoint Calibration (2023-07-08..2024-06-30)
    and locked Test (2024-07-08..2026-09-13) splits cleanly without test leakage:
      1. Standard Global Additive CQR (current deployed offsets)
      2. Ex-Ante Wet-Regime Multiplicative CQR (scale quantile fit strictly on Calibration
         for ex-ante predicted wet/monsoon conditions: pred P90 >= 4.0 mm OR month in JJAS)
    """
    from data.multi_source_fusion import build_fused_research_dataset
    from models.st_gnn_lstm import STGNNLSTM
    from training.chronological_pipeline import (
        DYN_FEATURES,
        HORIZONS,
        PRECIP_TARGET_IDX,
        SEQ_LEN,
        SOIL_TARGET_IDX,
        TARGETS,
        prepare_chronological_dataset,
    )
    from uncertainty.conformal import apply_conformal_adjustments, fit_conformal_quantile_adjustments

    ckpt_dir = BACKEND_DIR / "saved_models_research"
    df_fused, _ = build_fused_research_dataset(include_modis=False, force_refresh=False)
    ds = prepare_chronological_dataset(df_fused)
    graph = ds.graph
    fs = joblib.load(ckpt_dir / "feature_scaler.pkl")
    ts = joblib.load(ckpt_dir / "target_scaler.pkl")

    model = STGNNLSTM(
        input_size=len(DYN_FEATURES),
        static_size=graph["static_features"].shape[1],
        hidden_size=96,
        lstm_layers=2,
        num_horizons=len(HORIZONS),
        output_size=len(TARGETS),
        dropout=0.2,
        use_spatial_graph=True,
        use_gat=True,
    )
    model.load_state_dict(torch.load(ckpt_dir / "st_gnn_lstm_best.pth", map_location="cpu", weights_only=True))
    model.eval()

    def _predict_q(X_raw: np.ndarray) -> np.ndarray:
        B, N = X_raw.shape[0], X_raw.shape[1]
        X_sc = fs.transform(X_raw.reshape(-1, len(DYN_FEATURES))).astype(np.float32).reshape(B, N, SEQ_LEN, len(DYN_FEATURES))
        s_t = torch.tensor(graph["static_features"], dtype=torch.float32)
        a_t = torch.tensor(graph["adj_norm"], dtype=torch.float32)
        adj_mask = (a_t > 0).float()
        preds = []
        with torch.no_grad():
            for i in range(0, B, 64):
                out = model(torch.tensor(X_sc[i : i + 64]), s_t, a_t, adj_mask).numpy()
                preds.append(out)
        q_sc = np.concatenate(preds, axis=0)
        sw = np.moveaxis(q_sc, -1, -2)
        inv = ts.inverse_transform(sw.reshape(-1, len(TARGETS))).reshape(sw.shape)
        return np.moveaxis(inv, -2, -1)

    ca = ds.splits["calib"]
    te = ds.splits["test"]

    q_ca_raw = _predict_q(ca["X_raw"])
    q_te_raw = _predict_q(te["X_raw"])
    Y_ca_raw = ca["Y_raw"]
    Y_te_raw = te["Y_raw"]

    # Track 1: Existing Global Additive CQR
    global_offsets = np.load(ckpt_dir / "cqr_offsets.npy")
    q_te_std = apply_conformal_adjustments(q_te_raw, global_offsets, non_negative_target_indices=[PRECIP_TARGET_IDX, SOIL_TARGET_IDX])

    # Track 2: Leakage-Free Ex-Ante Wet-Regime Scaled CQR fit strictly on Calibration
    # Ex-ante regime condition depends ONLY on predicted P90 >= 4.0 mm or JJAS monsoon month.
    ca_months = np.array([int(str(d)[5:7]) for d in ca["origin_dates"]])[:, None, None]
    te_months = np.array([int(str(d)[5:7]) for d in te["origin_dates"]])[:, None, None]

    y_ca_r = Y_ca_raw[..., PRECIP_TARGET_IDX]
    q_ca_r = np.maximum(0.0, q_ca_raw[..., PRECIP_TARGET_IDX, :])
    y_te_r = Y_te_raw[..., PRECIP_TARGET_IDX]
    q_te_r_std = q_te_std[..., PRECIP_TARGET_IDX, :]
    q_te_r_raw = np.maximum(0.0, q_te_raw[..., PRECIP_TARGET_IDX, :])

    exante_wet_ca = (q_ca_r[..., 2] >= 4.0) | np.isin(ca_months, [6, 7, 8, 9])
    exante_wet_te = (q_te_r_raw[..., 2] >= 4.0) | np.isin(te_months, [6, 7, 8, 9])

    # Fit upper residual quantile separately on ex-ante dry vs wet calibration strata (per horizon H)
    H = len(HORIZONS)
    wet_offsets = np.zeros(H, dtype=np.float32)
    dry_offsets = np.zeros(H, dtype=np.float32)
    q_level = 0.80
    for h in range(H):
        scores_h = y_ca_r[:, :, h] - q_ca_r[:, :, h, 2]
        w_mask = exante_wet_ca[:, :, h]
        d_mask = ~w_mask
        wet_offsets[h] = float(np.quantile(scores_h[w_mask], min(1.0, q_level * (1.0 + 1.0 / max(1, int(np.sum(w_mask))))))) if np.any(w_mask) else 0.0
        dry_offsets[h] = float(np.quantile(scores_h[d_mask], min(1.0, q_level * (1.0 + 1.0 / max(1, int(np.sum(d_mask))))))) if np.any(d_mask) else 0.0

    q_te_r_cond = q_te_r_raw.copy()
    for h in range(H):
        adj = np.where(exante_wet_te[:, :, h], wet_offsets[h], dry_offsets[h])
        q_te_r_cond[:, :, h, 2] = np.maximum(q_te_r_cond[:, :, h, 1], q_te_r_cond[:, :, h, 2] + adj)
        q_te_r_cond[:, :, h, 0] = np.maximum(0.0, np.minimum(q_te_r_cond[:, :, h, 0], q_te_r_cond[:, :, h, 1]))

    std_eval = evaluate_regime_metrics(y_te_r, q_te_r_std)
    cond_eval = evaluate_regime_metrics(y_te_r, q_te_r_cond)

    payload = {
        "evaluation_split": "Locked Chronological Test (2024-07-08 to 2026-09-13)",
        "calibration_split": "Disjoint CQR Calibration (2023-07-08 to 2024-06-30)",
        "ex_ante_wet_condition": "predicted P90 >= 4.0 mm OR calendar JJAS monsoon month (zero test leakage)",
        "calibration_offsets_mm": {
            "dry_regime_per_horizon": [round(float(x), 3) for x in dry_offsets],
            "wet_regime_per_horizon": [round(float(x), 3) for x in wet_offsets],
        },
        "standard_additive_cqr": std_eval,
        "ex_ante_wet_conditional_cqr": cond_eval,
    }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    RAIN_REGIME_JSON.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def load_rainfall_regime_benchmark() -> dict[str, Any]:
    if RAIN_REGIME_JSON.exists():
        return json.loads(RAIN_REGIME_JSON.read_text(encoding="utf-8"))
    return run_and_cache_rainfall_regime_analysis()
