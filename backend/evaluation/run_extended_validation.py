"""
Extended Leakage-Free Scientific Validation Runner (Phase 2 & Phase 10 Completion).

Evaluates existing saved research checkpoints on the locked chronological Test split
(`2024-07-08 .. 2026-09-13`) without retraining or modifying any saved weights:
  1. Coefficient of Determination (R^2) across all 7 climate targets + valid-domain MAPE.
  2. Seasonal Breakdown (DJF_Winter, MAM_Summer, JJAS_Monsoon, ON_PostMonsoon) across all 7 models.
  3. Dry-Spell Detection Performance (single-day dry < 1.0 mm & multi-horizon dry spell).
  4. Group Permutation Feature Importance for ST-GNN+LSTM and XGBoost.
  5. Publication-grade 300-DPI figures (`fig18_seasonal_model_accuracy.png`, `fig19_permutation_importance.png`).
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import torch
from sklearn.metrics import r2_score

from data.district_graph import build_district_graph
from data.multi_source_fusion import FUSED_CSV
from explainability.shap_explainer import compute_permutation_importance
from models.baselines import (
    PersistenceBaseline,
    RandomForestForecaster,
    SeasonalClimatologyBaseline,
)
from models.gru_model import MultiHorizonGRU
from models.st_gnn_lstm import STGNNLSTM
from training.chronological_pipeline import (
    DYN_FEATURES,
    HORIZONS,
    PRECIP_TARGET_IDX,
    SOIL_TARGET_IDX,
    TARGETS,
    TARGET_IN_FEATURE_IDX,
    prepare_chronological_dataset,
)
from uncertainty.conformal import apply_conformal_adjustments

BASE_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BASE_DIR.parent
RESULTS_DIR = ROOT_DIR / "research" / "results"
FIG_DIR = ROOT_DIR / "research" / "figures"
CKPT_DIR = BASE_DIR / "saved_models_research"

SEASONS = ("DJF_Winter", "MAM_Summer", "JJAS_Monsoon", "ON_PostMonsoon")


def _season_from_date(date_str: str) -> str:
    m = int(str(date_str)[5:7])
    if m in (12, 1, 2):
        return "DJF_Winter"
    if m in (3, 4, 5):
        return "MAM_Summer"
    if m in (6, 7, 8, 9):
        return "JJAS_Monsoon"
    return "ON_PostMonsoon"


def _inverse_targets(y_scaled: np.ndarray, target_scaler: Any) -> np.ndarray:
    D = len(TARGETS)
    if y_scaled.shape[-1] == D:
        orig_shape = y_scaled.shape
        y_raw = target_scaler.inverse_transform(y_scaled.reshape(-1, D)).reshape(orig_shape)
        y_raw[..., PRECIP_TARGET_IDX] = np.maximum(0.0, y_raw[..., PRECIP_TARGET_IDX])
        y_raw[..., SOIL_TARGET_IDX] = np.clip(y_raw[..., SOIL_TARGET_IDX], 0.02, 0.70)
        return y_raw.astype(np.float32)
    swapped = np.moveaxis(y_scaled, -1, -2)
    inv = target_scaler.inverse_transform(swapped.reshape(-1, D)).reshape(swapped.shape)
    y_raw = np.moveaxis(inv, -2, -1)
    y_raw[..., PRECIP_TARGET_IDX, :] = np.maximum(0.0, y_raw[..., PRECIP_TARGET_IDX, :])
    y_raw[..., SOIL_TARGET_IDX, :] = np.clip(y_raw[..., SOIL_TARGET_IDX, :], 0.02, 0.70)
    return y_raw.astype(np.float32)


def _safe_mape(y_true: np.ndarray, y_pred: np.ndarray, min_denom: float = 1.0) -> float | None:
    mask = np.abs(y_true) >= min_denom
    if not np.any(mask):
        return None
    return round(float(np.mean(np.abs((y_true[mask] - y_pred[mask]) / y_true[mask])) * 100.0), 3)


def _binary_detection_metrics(y_true_bool: np.ndarray, y_pred_bool: np.ndarray) -> dict[str, float]:
    tp = int(np.sum(y_true_bool & y_pred_bool))
    fp = int(np.sum((~y_true_bool) & y_pred_bool))
    fn = int(np.sum(y_true_bool & (~y_pred_bool)))
    tn = int(np.sum((~y_true_bool) & (~y_pred_bool)))
    prec = tp / max(tp + fp, 1)
    rec = tp / max(tp + fn, 1)
    f1 = (2.0 * prec * rec) / max(prec + rec, 1e-9) if (prec + rec) > 0 else 0.0
    far = fp / max(tp + fp, 1)
    csi = tp / max(tp + fp + fn, 1)
    return {
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "f1": round(f1, 4),
        "far": round(far, 4),
        "csi": round(csi, 4),
        "support": int(tp + fn),
        "tn": tn,
    }


def _generate_extended_figures(
    seasonal_rows: list[dict[str, Any]],
    perm_out: dict[str, Any],
) -> list[str]:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "axes.titlesize": 11.5,
        "axes.titleweight": "bold",
        "figure.dpi": 300,
        "savefig.dpi": 300,
        "savefig.bbox": "tight",
    })
    created = []

    # Fig 18: Seasonal Model Accuracy (Tmax MAE & Rain MAE across models & seasons)
    df_s = pd.DataFrame(seasonal_rows)
    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.2))
    focus_models = ["Persistence", "SeasonalClimatology", "RandomForest", "XGBoost", "ClimateLSTM", "GRU", "ST-GNN+LSTM"]
    colors = ["#94a3b8", "#64748b", "#f59e0b", "#10b981", "#3b82f6", "#8b5cf6", "#0f766e"]
    x = np.arange(len(SEASONS))
    w = 0.11

    for idx_m, mname in enumerate(focus_models):
        sub = df_s[df_s["model"] == mname].set_index("season")
        vals_t = [float(sub.loc[s, "tmax_mae_c"]) if s in sub.index else 0.0 for s in SEASONS]
        vals_r = [float(sub.loc[s, "rain_mae_mm"]) if s in sub.index else 0.0 for s in SEASONS]
        offset = (idx_m - (len(focus_models) - 1) / 2.0) * w
        axes[0].bar(x + offset, vals_t, width=w, label=mname, color=colors[idx_m])
        axes[1].bar(x + offset, vals_r, width=w, label=mname, color=colors[idx_m])

    short_labels = ["DJF\n(Winter)", "MAM\n(Summer)", "JJAS\n(Monsoon)", "ON\n(Post-Monsoon)"]
    axes[0].set_title("Seasonal Tmax MAE (°C) — Unseen Test Split (2024–2026)")
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(short_labels)
    axes[0].set_ylabel("MAE (°C) [Lower is better]")
    axes[0].grid(axis="y", alpha=0.25)

    axes[1].set_title("Seasonal Rainfall MAE (mm/day) — Unseen Test Split")
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(short_labels)
    axes[1].set_ylabel("MAE (mm/day) [Lower is better]")
    axes[1].grid(axis="y", alpha=0.25)
    axes[1].legend(loc="upper left", fontsize=8, frameon=True)

    fig.suptitle("ClimateTwin AI — Seasonal Generalization Across All 7 Benchmarked Models", fontweight="bold", y=1.02)
    f18 = FIG_DIR / "fig18_seasonal_model_accuracy.png"
    fig.savefig(f18)
    plt.close(fig)
    created.append(f18.name)

    # Fig 19: Group Permutation Feature Importance
    groups = perm_out.get("groups", [])
    if groups:
        g_labels = [g["feature_group"].replace("_", " ").title() for g in groups]
        y_pos = np.arange(len(g_labels))
        st_tmax = [g["stgnn_delta_tmax_mae_c"] for g in groups]
        xgb_tmax = [g.get("xgboost_delta_tmax_mae_c", 0.0) for g in groups]
        st_rain = [g["stgnn_delta_rain_mae_mm"] for g in groups]
        xgb_rain = [g.get("xgboost_delta_rain_mae_mm", 0.0) for g in groups]

        fig, axes = plt.subplots(1, 2, figsize=(13.0, 5.0))
        h = 0.36
        axes[0].barh(y_pos - h / 2, st_tmax, height=h, label="ST-GNN+LSTM", color="#0f766e")
        axes[0].barh(y_pos + h / 2, xgb_tmax, height=h, label="XGBoost", color="#10b981")
        axes[0].set_yticks(y_pos)
        axes[0].set_yticklabels(g_labels)
        axes[0].invert_yaxis()
        axes[0].set_xlabel("Δ Tmax MAE (°C) when feature group permuted")
        axes[0].set_title("Permutation Importance — Max Temperature")
        axes[0].grid(axis="x", alpha=0.25)
        axes[0].legend(fontsize=8.5)

        axes[1].barh(y_pos - h / 2, st_rain, height=h, label="ST-GNN+LSTM", color="#0284c7")
        axes[1].barh(y_pos + h / 2, xgb_rain, height=h, label="XGBoost", color="#38bdf8")
        axes[1].set_yticks(y_pos)
        axes[1].set_yticklabels(g_labels)
        axes[1].invert_yaxis()
        axes[1].set_xlabel("Δ Rainfall MAE (mm/day) when feature group permuted")
        axes[1].set_title("Permutation Importance — Daily Rainfall")
        axes[1].grid(axis="x", alpha=0.25)
        axes[1].legend(fontsize=8.5)

        fig.suptitle("Held-Out Test Permutation Feature Importance (Correlational Predictive Dependence)", fontweight="bold", y=1.02)
        f19 = FIG_DIR / "fig19_permutation_importance.png"
        fig.savefig(f19)
        plt.close(fig)
        created.append(f19.name)

    return created


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(FUSED_CSV)
    ds = prepare_chronological_dataset(df)
    graph = ds.graph
    tr, te = ds.splits["train"], ds.splits["test"]
    district_ids = graph["district_ids"]
    B_tr, N, T, F_dyn = tr["X_scaled"].shape
    B_te, _, H, D = te["Y_raw"].shape

    # 1. Deterministic baselines + RandomForest (train split only)
    pers = PersistenceBaseline(TARGET_IN_FEATURE_IDX, HORIZONS).fit()
    y_pers = pers.predict(te["X_raw"].reshape(-1, T, F_dyn)).reshape(B_te, N, H, D)

    # Reconstruct exact SeasonalClimatology matching run_experiments.py (`work[work['date'] <= '2022-06-30']`)
    work = df[df["district_id"].isin(district_ids)].copy()
    work["date"] = pd.to_datetime(work["date"]).dt.strftime("%Y-%m-%d")
    work_tr = work[work["date"] <= "2022-06-30"].copy()
    clim_doys = pd.to_datetime(work_tr["date"]).dt.dayofyear.values.astype(np.int32)
    clim = SeasonalClimatologyBaseline(HORIZONS).fit(
        work_tr["district_id"].values, clim_doys, work_tr[TARGETS].values.astype(np.float32)
    )
    te_dids = np.repeat(np.array(district_ids)[None, :], B_te, axis=0).reshape(-1)
    te_doys = np.repeat(te["target_doys"][:, None, :], N, axis=1).reshape(-1, H)
    y_clim = clim.predict(te_dids, te_doys).reshape(B_te, N, H, D)

    rf = RandomForestForecaster(n_estimators=70, max_depth=14, random_state=42)
    rf.fit(tr["X_scaled"].reshape(-1, T, F_dyn)[::2], tr["Y_scaled"].reshape(-1, H, D)[::2])
    y_rf = _inverse_targets(rf.predict(te["X_scaled"].reshape(-1, T, F_dyn)).reshape(B_te, N, H, D), ds.target_scaler)

    # 2. Load frozen Seed-42 saved checkpoints from CKPT_DIR
    xgb = joblib.load(CKPT_DIR / "xgboost_forecaster.pkl")
    y_xgb = _inverse_targets(xgb.predict(te["X_scaled"].reshape(-1, T, F_dyn)).reshape(B_te, N, H, D), ds.target_scaler)

    s_dim = graph["static_features"].shape[1]
    s_t = torch.tensor(graph["static_features"], dtype=torch.float32)
    a_t = torch.tensor(graph["adj_norm"], dtype=torch.float32)
    adj_mask = (a_t > 0).float()

    lstm_m = STGNNLSTM(
        input_size=F_dyn, static_size=s_dim, hidden_size=96, lstm_layers=2,
        num_horizons=H, output_size=D, use_spatial_graph=False, use_gat=False,
    )
    lstm_m.load_state_dict(torch.load(CKPT_DIR / "ablation_lstm_only.pth", map_location="cpu", weights_only=True))
    lstm_m.eval()

    gru_m = MultiHorizonGRU(input_size=F_dyn, hidden_size=96, num_layers=2, num_horizons=H, output_size=D)
    gru_m.load_state_dict(torch.load(CKPT_DIR / "gru_baseline.pth", map_location="cpu", weights_only=True))
    gru_m.eval()

    stgnn_m = STGNNLSTM(
        input_size=F_dyn, static_size=s_dim, hidden_size=96, lstm_layers=2,
        num_heads=4, num_horizons=H, output_size=D, use_spatial_graph=True, use_gat=True,
    )
    stgnn_m.load_state_dict(torch.load(CKPT_DIR / "st_gnn_lstm_best.pth", map_location="cpu", weights_only=True))
    stgnn_m.eval()
    cqr_offsets = np.load(CKPT_DIR / "cqr_offsets.npy")

    def _run_st(m: STGNNLSTM) -> np.ndarray:
        out = []
        with torch.no_grad():
            for i in range(0, B_te, 32):
                xb = torch.tensor(te["X_scaled"][i : i + 32], dtype=torch.float32)
                out.append(m(xb, s_t, a_t, adj_mask).numpy())
        return np.concatenate(out, axis=0)

    y_lstm = _inverse_targets(_run_st(lstm_m)[..., 1], ds.target_scaler)

    gru_out = []
    X_te_flat = te["X_scaled"].reshape(-1, T, F_dyn)
    with torch.no_grad():
        for i in range(0, len(X_te_flat), 1024):
            gru_out.append(gru_m(torch.tensor(X_te_flat[i : i + 1024], dtype=torch.float32)).numpy())
    y_gru = _inverse_targets(np.concatenate(gru_out, axis=0).reshape(B_te, N, H, D), ds.target_scaler)

    q_stgnn_raw = _inverse_targets(_run_st(stgnn_m), ds.target_scaler)
    q_stgnn_cal = apply_conformal_adjustments(q_stgnn_raw, cqr_offsets, non_negative_target_indices=[PRECIP_TARGET_IDX, SOIL_TARGET_IDX])
    y_stgnn = q_stgnn_cal[..., 1]

    preds_by_model = {
        "Persistence": y_pers,
        "SeasonalClimatology": y_clim,
        "RandomForest": y_rf,
        "XGBoost": y_xgb,
        "ClimateLSTM": y_lstm,
        "GRU": y_gru,
        "ST-GNN+LSTM": y_stgnn,
    }

    Y_true = te["Y_raw"]
    idx_tmax = TARGETS.index("temperature_2m_max")
    idx_tmin = TARGETS.index("temperature_2m_min")
    idx_tmean = TARGETS.index("temperature_2m_mean")
    idx_rain = PRECIP_TARGET_IDX
    idx_rh = TARGETS.index("relative_humidity_2m_mean")
    idx_wind = TARGETS.index("wind_speed_10m_mean")
    idx_sm = SOIL_TARGET_IDX

    # Metric 1: R2 across all 7 targets + Valid-Domain MAPE
    r2_mape_rows = []
    for mname, yp in preds_by_model.items():
        r2_mape_rows.append({
            "model": mname,
            "tmax_r2": round(float(r2_score(Y_true[..., idx_tmax].ravel(), yp[..., idx_tmax].ravel())), 4),
            "tmin_r2": round(float(r2_score(Y_true[..., idx_tmin].ravel(), yp[..., idx_tmin].ravel())), 4),
            "tmean_r2": round(float(r2_score(Y_true[..., idx_tmean].ravel(), yp[..., idx_tmean].ravel())), 4),
            "rain_r2": round(float(r2_score(Y_true[..., idx_rain].ravel(), yp[..., idx_rain].ravel())), 4),
            "rh_r2": round(float(r2_score(Y_true[..., idx_rh].ravel(), yp[..., idx_rh].ravel())), 4),
            "wind_r2": round(float(r2_score(Y_true[..., idx_wind].ravel(), yp[..., idx_wind].ravel())), 4),
            "soil_moisture_r2": round(float(r2_score(Y_true[..., idx_sm].ravel(), yp[..., idx_sm].ravel())), 4),
            "tmax_mape_pct": _safe_mape(Y_true[..., idx_tmax], yp[..., idx_tmax], min_denom=5.0),
            "tmean_mape_pct": _safe_mape(Y_true[..., idx_tmean], yp[..., idx_tmean], min_denom=5.0),
            "rh_mape_pct": _safe_mape(Y_true[..., idx_rh], yp[..., idx_rh], min_denom=5.0),
            "precip_mape_pct": None,
        })

    # Metric 2: Seasonal breakdown
    te_seasons = np.array([_season_from_date(d) for d in te["origin_dates"]])
    seasonal_rows = []
    for mname, yp in preds_by_model.items():
        for sname in SEASONS:
            smask = te_seasons == sname
            yt_s, yp_s = Y_true[smask], yp[smask]
            seasonal_rows.append({
                "model": mname,
                "season": sname,
                "n_origin_days": int(np.sum(smask)),
                "tmax_mae_c": round(float(np.mean(np.abs(yp_s[..., idx_tmax] - yt_s[..., idx_tmax]))), 4),
                "tmax_rmse_c": round(float(np.sqrt(np.mean((yp_s[..., idx_tmax] - yt_s[..., idx_tmax]) ** 2))), 4),
                "tmax_r2": round(float(r2_score(yt_s[..., idx_tmax].ravel(), yp_s[..., idx_tmax].ravel())), 4),
                "rain_mae_mm": round(float(np.mean(np.abs(yp_s[..., idx_rain] - yt_s[..., idx_rain]))), 4),
                "rain_rmse_mm": round(float(np.sqrt(np.mean((yp_s[..., idx_rain] - yt_s[..., idx_rain]) ** 2))), 4),
                "rain_r2": round(float(r2_score(yt_s[..., idx_rain].ravel(), yp_s[..., idx_rain].ravel())), 4),
            })

    # Metric 3: Dry-spell detection (< 1.0 mm dry day & all-4-horizon dry window < 1.0 mm)
    dry_rows = []
    for mname, yp in preds_by_model.items():
        yt_dry_1d = Y_true[..., idx_rain] < 1.0
        yp_dry_1d = yp[..., idx_rain] < 1.0
        m1 = _binary_detection_metrics(yt_dry_1d, yp_dry_1d)

        yt_dry_win = np.all(Y_true[..., idx_rain] < 1.0, axis=2)  # (B, N)
        yp_dry_win = np.all(yp[..., idx_rain] < 1.0, axis=2)
        mw = _binary_detection_metrics(yt_dry_win, yp_dry_win)
        dry_rows.append({
            "model": mname,
            "single_day_dry_precision": m1["precision"],
            "single_day_dry_recall": m1["recall"],
            "single_day_dry_f1": m1["f1"],
            "single_day_dry_csi": m1["csi"],
            "multi_horizon_dry_spell_precision": mw["precision"],
            "multi_horizon_dry_spell_recall": mw["recall"],
            "multi_horizon_dry_spell_f1": mw["f1"],
            "multi_horizon_dry_spell_csi": mw["csi"],
            "multi_horizon_dry_support": mw["support"],
        })

    # Metric 4: Permutation Feature Importance (ST-GNN+LSTM & XGBoost on unseen Test split)
    perm_out = compute_permutation_importance(
        stgnn_model=stgnn_m,
        xgb_model=xgb,
        X_test_scaled=te["X_scaled"],
        Y_test_raw=Y_true,
        static_feats=graph["static_features"],
        adj_norm=graph["adj_norm"],
        target_scaler=ds.target_scaler,
        n_repeats=3,
        seed=42,
    )

    pd.DataFrame(r2_mape_rows).to_csv(RESULTS_DIR / "exp7_r2_mape_summary.csv", index=False)
    pd.DataFrame(seasonal_rows).to_csv(RESULTS_DIR / "exp8_seasonal_model_performance.csv", index=False)
    pd.DataFrame(dry_rows).to_csv(RESULTS_DIR / "exp9_dry_spell_detection.csv", index=False)
    pd.DataFrame(perm_out["groups"]).to_csv(RESULTS_DIR / "exp10_permutation_importance.csv", index=False)

    figs = _generate_extended_figures(seasonal_rows, perm_out)

    payload = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "test_origin_range": ds.split_metadata["test_origin_range"],
        "test_days": ds.split_metadata["test_days"],
        "num_districts": 33,
        "mape_note": (
            "MAPE is computed strictly on temperatures >= 5°C and relative humidity >= 5%. "
            "Rainfall MAPE (`precip_mape_pct`) is reported as null because daily precipitation is zero-inflated."
        ),
        "r2_and_mape_comparison": r2_mape_rows,
        "seasonal_model_performance": seasonal_rows,
        "dry_spell_detection": dry_rows,
        "permutation_importance": perm_out,
        "figures_generated": figs,
    }
    (RESULTS_DIR / "extended_validation_metrics.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps({"status": "ok", "figures": figs, "r2_models": len(r2_mape_rows), "perm_groups": len(perm_out["groups"])}))


if __name__ == "__main__":
    main()
