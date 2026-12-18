"""
Automated Publication-Quality Research Figure Generator.

Reads verified experimental outputs from `research/results/` and graph artifacts
from `backend/datasets/graph/` and generates 10 publication-grade figures (300 DPI)
saved to `research/figures/`.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np
import pandas as pd

from data.district_graph import PHYSIOGRAPHIC_ZONE, build_district_graph

BASE_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BASE_DIR.parent
RESULTS_DIR = ROOT_DIR / "research" / "results"
FIG_DIR = ROOT_DIR / "research" / "figures"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "axes.titlesize": 11.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 10,
    "xtick.labelsize": 8.5,
    "ytick.labelsize": 8.5,
    "legend.fontsize": 8.5,
    "figure.dpi": 300,
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
})


def _draw_box(ax, x, y, w, h, title, subtitle="", fc="#e0f2fe", ec="#0284c7"):
    box = patches.FancyBboxPatch(
        (x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.02",
        facecolor=fc, edgecolor=ec, linewidth=1.6,
    )
    ax.add_patch(box)
    if subtitle:
        ax.text(x + w / 2, y + h * 0.63, title, ha="center", va="center", fontweight="bold", fontsize=9.5, color="#0f172a")
        ax.text(x + w / 2, y + h * 0.28, subtitle, ha="center", va="center", fontsize=7.5, color="#334155")
    else:
        ax.text(x + w / 2, y + h / 2, title, ha="center", va="center", fontweight="bold", fontsize=9.5, color="#0f172a")


def _arrow(ax, x1, y1, x2, y2, color="#475569"):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle="-|>", color=color, lw=1.6))


def fig01_system_architecture() -> Path:
    fig, ax = plt.subplots(figsize=(12, 6.2))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.set_title("ClimateTwin AI — Multi-Source Spatio-Temporal Digital Twin Architecture", pad=12)

    _draw_box(ax, 0.03, 0.72, 0.28, 0.20, "Multi-Source Climate Ingestion",
              "ERA5 Atmos • ERA5-Land Soil • NASA POWER\nOpen-Meteo Live/NWP • IMD 2025 Validation", "#ecfeff", "#0891b2")
    _draw_box(ax, 0.36, 0.72, 0.28, 0.20, "QC, Provenance & Graph Fusion",
              "Duplicate/Range/Thermal QC • 33-District Graph\nLeakage-Free Chronological Split", "#eff6ff", "#2563eb")
    _draw_box(ax, 0.69, 0.72, 0.28, 0.20, "ST-GNN + LSTM & CQR Engine",
              "Multi-Head GAT + 2L LSTM • 1/3/5/7d Horizons\nConformal P10 / P50 / P90 Quantiles", "#f0fdf4", "#16a34a")

    _draw_box(ax, 0.14, 0.38, 0.32, 0.20, "Digital Twin EnKF Assimilation",
              "Localized Stochastic EnKF (M=32, L=180 km)\nBackground Forecast + Observation Update", "#fefce8", "#ca8a04")
    _draw_box(ax, 0.54, 0.38, 0.34, 0.20, "Risk, XAI & What-If Engines",
              "IMD Heatwave • SPI-30 & Soil Drought • Compound\nIntegrated Gradients + TreeSHAP • Sensitivity", "#fff1f2", "#e11d48")

    _draw_box(ax, 0.22, 0.07, 0.56, 0.18, "FastAPI Research Backend & React 19 Geospatial Cockpit",
              "33-District Explorer • Forecast Uncertainty • Assimilation Monitor • Analytics & Scenario Lab", "#f8fafc", "#334155")

    _arrow(ax, 0.31, 0.82, 0.36, 0.82)
    _arrow(ax, 0.64, 0.82, 0.69, 0.82)
    _arrow(ax, 0.76, 0.72, 0.36, 0.58)
    _arrow(ax, 0.83, 0.72, 0.72, 0.58)
    _arrow(ax, 0.30, 0.38, 0.42, 0.25)
    _arrow(ax, 0.71, 0.38, 0.58, 0.25)

    out = FIG_DIR / "fig01_system_architecture.png"
    fig.savefig(out)
    plt.close(fig)
    return out


def fig02_stgnn_lstm_architecture() -> Path:
    fig, ax = plt.subplots(figsize=(12, 5.5))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.set_title("Proposed ST-GNN + LSTM Architecture with Non-Crossing Quantile Heads", pad=12)

    _draw_box(ax, 0.03, 0.58, 0.20, 0.26, "Dynamic Inputs\nX in R^(B x 33 x 7 x 16)",
              "Temp, Rain, RH, Wind, Press,\nRad, ET0, SoilM, GWET, DOY", "#eff6ff", "#2563eb")
    _draw_box(ax, 0.03, 0.16, 0.20, 0.24, "Static Node Features\nS in R^(33 x 6)",
              "Lat, Lon, Elevation,\n3 Physiographic Zones", "#f0fdf4", "#16a34a")

    _draw_box(ax, 0.28, 0.58, 0.19, 0.26, "2-Layer LSTM\nTemporal Encoder",
              "H_temp in R^(B x 33 x 96)\nLayerNorm + Dropout(0.2)", "#ecfeff", "#0891b2")
    _draw_box(ax, 0.28, 0.16, 0.19, 0.24, "Static MLP\nConditioning",
              "Linear-GELU-Linear\nE_stat in R^(33 x 32)", "#f0fdf4", "#16a34a")

    _draw_box(ax, 0.52, 0.36, 0.20, 0.34, "2-Layer Spatial GAT\n(4 Attention Heads)",
              "33-Node Graph + A_hat Bias\nResidual Spatial Context\nH_spat in R^(B x 33 x 96)", "#fefce8", "#ca8a04")

    _draw_box(ax, 0.77, 0.32, 0.20, 0.42, "Fusion & Multi-Horizon\nQuantile Decoder",
              "Cat[H_temp, H_spat, E_stat]\nHorizons: 1d, 3d, 5d, 7d\nP50 +/- Softplus(P10, P90)\n+ CQR Calibration", "#fff1f2", "#e11d48")

    _arrow(ax, 0.23, 0.71, 0.28, 0.71)
    _arrow(ax, 0.23, 0.28, 0.28, 0.28)
    _arrow(ax, 0.47, 0.68, 0.52, 0.58)
    _arrow(ax, 0.47, 0.28, 0.52, 0.46)
    _arrow(ax, 0.72, 0.53, 0.77, 0.53)

    out = FIG_DIR / "fig02_stgnn_lstm_architecture.png"
    fig.savefig(out)
    plt.close(fig)
    return out


def fig03_enkf_workflow() -> Path:
    fig, ax = plt.subplots(figsize=(11.5, 4.8))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.set_title("Digital Twin Localized Ensemble Kalman Filter (EnKF) State Updating Loop", pad=12)

    _draw_box(ax, 0.03, 0.55, 0.20, 0.28, "1. Prior State Ensemble",
              "M=32 Members from\nST-GNN+LSTM (P50, spread)\nSpatially Correlated", "#eff6ff", "#2563eb")
    _draw_box(ax, 0.28, 0.55, 0.20, 0.28, "2. New Observations",
              "Live Open-Meteo / Sensor\nState y_t (33 x 7)\nObservation Operator H", "#ecfeff", "#0891b2")
    _draw_box(ax, 0.53, 0.55, 0.21, 0.28, "3. Localized Kalman Gain",
              "Gaspari-Cohn (L=180 km)\nB_loc = B odot C_loc\nK = B_loc H^T (H B_loc H^T + R)^-1", "#fefce8", "#ca8a04")
    _draw_box(ax, 0.78, 0.55, 0.19, 0.28, "4. Analysis Update",
              "x_a^(m) = x_b^(m) + K(y - Hx_b)\nPhysical Bounds Clamp\nRecord Sync Timestamp", "#f0fdf4", "#16a34a")
    _draw_box(ax, 0.30, 0.12, 0.40, 0.24, "5. Revised Multi-Horizon Forecast (1d, 3d, 5d, 7d)",
              "Inject Analysis Mean x_a into Twin Window -> Re-run ST-GNN+LSTM", "#fff1f2", "#e11d48")

    _arrow(ax, 0.23, 0.69, 0.28, 0.69)
    _arrow(ax, 0.48, 0.69, 0.53, 0.69)
    _arrow(ax, 0.74, 0.69, 0.78, 0.69)
    _arrow(ax, 0.87, 0.55, 0.70, 0.24)
    _arrow(ax, 0.30, 0.24, 0.13, 0.55)

    out = FIG_DIR / "fig03_enkf_data_assimilation_workflow.png"
    fig.savefig(out)
    plt.close(fig)
    return out


def fig04_district_graph(master: dict[str, Any]) -> Path:
    graph = build_district_graph()
    dists = graph["districts"]
    adj = graph["adj_binary"]
    lats = np.array([d["lat"] for d in dists])
    lons = np.array([d["lon"] for d in dists])

    zone_colors = {1: "#0284c7", 2: "#16a34a", 3: "#d97706"}
    zone_names = {1: "Northern Hills", 2: "Central Plains", 3: "Bastar Plateau"}

    fig, ax = plt.subplots(figsize=(8.2, 9.2))
    n = len(dists)
    for i in range(n):
        for j in range(i + 1, n):
            if adj[i, j] > 0:
                w = float(graph["adj_weighted"][i, j])
                ax.plot([lons[i], lons[j]], [lats[i], lats[j]],
                        color="#94a3b8", alpha=0.25 + 0.55 * w, linewidth=0.6 + 1.8 * w, zorder=1)

    for z_id in (1, 2, 3):
        mask = np.array([PHYSIOGRAPHIC_ZONE.get(d["id"], 2) == z_id for d in dists])
        ax.scatter(lons[mask], lats[mask], s=95, c=zone_colors[z_id], edgecolors="#0f172a",
                   linewidths=0.9, label=zone_names[z_id], zorder=3)

    for i, d in enumerate(dists):
        short = d["name"].split("-")[0].split(" ")[0]
        ax.text(lons[i] + 0.05, lats[i] + 0.04, short, fontsize=7, color="#0f172a", zorder=4)

    ax.set_xlabel("Longitude (°E)")
    ax.set_ylabel("Latitude (°N)")
    ax.set_title(
        f"Chhattisgarh 33-District Spatial Graph (132 Undirected Edges, R=115 km + 4-NN)"
    )
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.legend(loc="lower right", frameon=True)

    out = FIG_DIR / "fig04_district_spatial_graph.png"
    fig.savefig(out)
    plt.close(fig)
    return out


def fig05_actual_vs_predicted(master: dict[str, Any]) -> Path:
    samples = master["sample_actual_vs_predicted"]
    fig, axes = plt.subplots(3, 2, figsize=(13, 9.5), sharex=False)
    dists = [("raipur", "Raipur (Central Plains)"), ("bastar", "Bastar (Southern Plateau)"), ("surguja", "Surguja (Northern Hills)")]

    for row_i, (did, title) in enumerate(dists):
        df_s = pd.DataFrame(samples[did]).tail(120)
        x = np.arange(len(df_s))

        ax_t = axes[row_i, 0]
        ax_t.fill_between(x, df_s["stgnn_p10_tmax"], df_s["stgnn_p90_tmax"], color="#bae6fd", alpha=0.65, label="ST-GNN+LSTM P10–P90")
        ax_t.plot(x, df_s["actual_tmax"], color="#0f172a", lw=1.4, label="Observed Tmax")
        ax_t.plot(x, df_s["stgnn_p50_tmax"], color="#0284c7", lw=1.3, ls="--", label="ST-GNN+LSTM P50")
        ax_t.plot(x, df_s["lstm_tmax"], color="#ea580c", lw=1.0, alpha=0.75, label="ClimateLSTM")
        ax_t.set_title(f"{title} — 1-Day Tmax (°C)")
        ax_t.set_ylabel("Temp (°C)")
        ax_t.grid(True, alpha=0.25)
        if row_i == 0:
            ax_t.legend(loc="upper right", ncol=2, fontsize=7.5)

        ax_r = axes[row_i, 1]
        ax_r.bar(x, df_s["actual_rain"], color="#334155", alpha=0.45, label="Observed Rain")
        ax_r.plot(x, df_s["stgnn_p50_rain"], color="#0284c7", lw=1.3, label="ST-GNN+LSTM P50")
        ax_r.plot(x, df_s["lstm_rain"], color="#ea580c", lw=1.0, alpha=0.8, label="ClimateLSTM")
        ax_r.set_title(f"{title} — 1-Day Rainfall (mm)")
        ax_r.set_ylabel("Rainfall (mm)")
        ax_r.grid(True, alpha=0.25)
        if row_i == 0:
            ax_r.legend(loc="upper right", fontsize=7.5)

        for ax in (ax_t, ax_r):
            ticks = np.linspace(0, len(df_s) - 1, 5, dtype=int)
            ax.set_xticks(ticks)
            ax.set_xticklabels([df_s["date"].iloc[k][5:] for k in ticks])

    fig.suptitle("Unseen Test Period (Last 120 Days): Actual vs Predicted with CQR Intervals", fontweight="bold", y=1.01)
    fig.tight_layout()
    out = FIG_DIR / "fig05_actual_vs_predicted.png"
    fig.savefig(out)
    plt.close(fig)
    return out


def fig06_model_comparison(master: dict[str, Any]) -> Path:
    df1 = pd.DataFrame(master["exp1_model_comparison"])
    df2 = pd.DataFrame(master["exp2_horizon_comparison"])

    fig, axes = plt.subplots(1, 3, figsize=(14.5, 4.6))
    models = df1["model"].tolist()
    y_pos = np.arange(len(models))
    colors = ["#94a3b8" if m != "ST-GNN+LSTM" else "#0284c7" for m in models]

    axes[0].barh(y_pos, df1["tmax_mae"], color=colors, edgecolor="#1e293b", linewidth=0.6)
    axes[0].set_yticks(y_pos)
    axes[0].set_yticklabels(models)
    axes[0].invert_yaxis()
    axes[0].set_xlabel("Tmax MAE (°C)")
    axes[0].set_title("Overall Tmax MAE (Test 2024–2026)")
    axes[0].grid(axis="x", alpha=0.3)

    axes[1].barh(y_pos, df1["rain_mae"], color=colors, edgecolor="#1e293b", linewidth=0.6)
    axes[1].set_yticks(y_pos)
    axes[1].set_yticklabels([])
    axes[1].invert_yaxis()
    axes[1].set_xlabel("Rainfall MAE (mm/day)")
    axes[1].set_title("Overall Rainfall MAE (Test 2024–2026)")
    axes[1].grid(axis="x", alpha=0.3)

    for m in ["Persistence", "SeasonalClimatology", "XGBoost", "ClimateLSTM", "GRU", "ST-GNN+LSTM"]:
        sub = df2[df2["model"] == m].sort_values("horizon_days")
        lw = 2.4 if m == "ST-GNN+LSTM" else 1.4
        axes[2].plot(sub["horizon_days"], sub["tmax_rmse"], marker="o", lw=lw, label=m)
    axes[2].set_xticks([1, 3, 5, 7])
    axes[2].set_xlabel("Forecast Lead Time (Days)")
    axes[2].set_ylabel("Tmax RMSE (°C)")
    axes[2].set_title("Horizon-Wise Tmax RMSE (1–7 Days)")
    axes[2].grid(True, alpha=0.3)
    axes[2].legend(fontsize=7.5)

    fig.tight_layout()
    out = FIG_DIR / "fig06_model_comparison.png"
    fig.savefig(out)
    plt.close(fig)
    return out


def fig07_ablation_and_xai(master: dict[str, Any]) -> Path:
    df_abl = pd.DataFrame(master["exp6_ablation_study"])
    df_feat = pd.DataFrame(master["exp6_feature_ablation"])
    ig_rank = pd.DataFrame(master["explainability"]["integrated_gradients"]["targets"]["temperature_2m_max"]["global_feature_ranking"]).head(10)

    fig, axes = plt.subplots(1, 3, figsize=(15, 4.8))

    # Architecture ablation
    y1 = np.arange(len(df_abl))
    axes[0].barh(y1, df_abl["tmax_mae"], color="#0ea5e9", edgecolor="#0f172a", lw=0.6)
    axes[0].set_yticks(y1)
    axes[0].set_yticklabels(df_abl["model"], fontsize=8)
    axes[0].invert_yaxis()
    axes[0].set_xlabel("Tmax MAE (°C)")
    axes[0].set_title("Experiment 6: Architecture Ablation")
    axes[0].grid(axis="x", alpha=0.3)

    # Feature-group ablation delta
    sub_f = df_feat[df_feat["ablated_group"] != "none (full_features)"]
    y2 = np.arange(len(sub_f))
    axes[1].barh(y2, sub_f["delta_tmax_mae_c"], color="#f97316", edgecolor="#0f172a", lw=0.6)
    axes[1].set_yticks(y2)
    axes[1].set_yticklabels(sub_f["ablated_group"], fontsize=8)
    axes[1].invert_yaxis()
    axes[1].set_xlabel("Δ Tmax MAE when Masked (°C)")
    axes[1].set_title("Feature-Group Ablation Impact")
    axes[1].grid(axis="x", alpha=0.3)

    # Integrated Gradients Top 10
    y3 = np.arange(len(ig_rank))
    axes[2].barh(y3, ig_rank["importance_pct"], color="#10b981", edgecolor="#0f172a", lw=0.6)
    axes[2].set_yticks(y3)
    axes[2].set_yticklabels(ig_rank["label"], fontsize=8)
    axes[2].invert_yaxis()
    axes[2].set_xlabel("Relative Attribution (%)")
    axes[2].set_title("Integrated Gradients (Tmax Top 10)")
    axes[2].grid(axis="x", alpha=0.3)

    fig.tight_layout()
    out = FIG_DIR / "fig07_ablation_study.png"
    fig.savefig(out)
    plt.close(fig)
    return out


def fig08_district_error_heatmap(master: dict[str, Any]) -> Path:
    df_d = pd.read_csv(RESULTS_DIR / "exp1_district_performance.csv")
    piv = df_d.pivot(index="district_id", columns="model", values="tmax_mae")
    cols = [c for c in ["Persistence", "SeasonalClimatology", "RandomForest", "XGBoost", "ClimateLSTM", "GRU", "ST-GNN+LSTM"] if c in piv.columns]
    piv = piv[cols].sort_values("ST-GNN+LSTM")

    fig, ax = plt.subplots(figsize=(10.5, 9.5))
    im = ax.imshow(piv.values, aspect="auto", cmap="YlOrRd")
    ax.set_xticks(np.arange(len(cols)))
    ax.set_xticklabels(cols, rotation=30, ha="right")
    ax.set_yticks(np.arange(len(piv.index)))
    ax.set_yticklabels(piv.index, fontsize=7.5)
    for i in range(piv.shape[0]):
        for j in range(piv.shape[1]):
            ax.text(j, i, f"{piv.values[i, j]:.2f}", ha="center", va="center", fontsize=6.5, color="#0f172a")
    fig.colorbar(im, ax=ax, label="Tmax MAE (°C)")
    ax.set_title("District-Wise Tmax MAE (°C) Across All 33 Chhattisgarh Districts")
    fig.tight_layout()
    out = FIG_DIR / "fig08_district_error_heatmap.png"
    fig.savefig(out)
    plt.close(fig)
    return out


def fig09_uncertainty_calibration(master: dict[str, Any]) -> Path:
    unc_raw = master["uncertainty_uncalibrated"]["per_horizon"]
    unc_cal = master["uncertainty_conformal_calibrated"]["per_horizon"]
    horizons = ["1d", "3d", "5d", "7d"]

    picp_raw = [unc_raw[h]["picp"] * 100 for h in horizons]
    picp_cal = [unc_cal[h]["picp"] * 100 for h in horizons]
    crps_cal = [unc_cal[h]["crps"] for h in horizons]
    mpiw_cal = [unc_cal[h]["mpiw"] for h in horizons]

    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.4))
    x = np.arange(len(horizons))
    w = 0.35

    axes[0].bar(x - w / 2, picp_raw, width=w, color="#94a3b8", label="Uncalibrated Quantiles")
    axes[0].bar(x + w / 2, picp_cal, width=w, color="#0284c7", label="CQR Calibrated")
    axes[0].axhline(80.0, color="#dc2626", ls="--", lw=1.4, label="Nominal Target (80%)")
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(horizons)
    axes[0].set_ylabel("Coverage PICP (%)")
    axes[0].set_ylim(0, 100)
    axes[0].set_title("P10–P90 Interval Coverage Before vs After CQR")
    axes[0].legend()
    axes[0].grid(axis="y", alpha=0.3)

    ax2 = axes[1].twinx()
    axes[1].plot(x, mpiw_cal, marker="o", color="#0891b2", lw=2, label="Mean Interval Width (MPIW)")
    ax2.plot(x, crps_cal, marker="s", color="#ea580c", lw=2, label="CRPS")
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(horizons)
    axes[1].set_ylabel("Normalized MPIW", color="#0891b2")
    ax2.set_ylabel("CRPS", color="#ea580c")
    axes[1].set_title("Calibrated Interval Width & CRPS Across Horizons")
    axes[1].grid(True, alpha=0.3)

    fig.tight_layout()
    out = FIG_DIR / "fig09_uncertainty_calibration.png"
    fig.savefig(out)
    plt.close(fig)
    return out


def fig10_extreme_events_and_assimilation(master: dict[str, Any]) -> Path:
    df_ev = pd.DataFrame(master["exp5_extreme_events"])
    df_as = pd.DataFrame(master["exp4_assimilation_horizons"])

    fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.6))

    sub_hw = df_ev[(df_ev["event_type"] == "Heat_Excess_Event") & (df_ev["model"] == "ST-GNN+LSTM")]
    sub_ag = df_ev[(df_ev["event_type"] == "Agricultural_Drought") & (df_ev["model"] == "ST-GNN+LSTM")]
    x = np.arange(len(sub_hw))
    axes[0].plot(sub_hw["horizon_days"], sub_hw["csi"], marker="o", lw=2, color="#e11d48", label="Heat-Excess CSI")
    axes[0].plot(sub_hw["horizon_days"], sub_hw["f1_score"], marker="^", lw=1.6, ls="--", color="#fb7185", label="Heat-Excess F1")
    axes[0].plot(sub_ag["horizon_days"], sub_ag["csi"], marker="s", lw=2, color="#d97706", label="Ag-Drought CSI")
    axes[0].plot(sub_ag["horizon_days"], sub_ag["f1_score"], marker="d", lw=1.6, ls="--", color="#fbbf24", label="Ag-Drought F1")
    axes[0].set_xticks([1, 3, 5, 7])
    axes[0].set_xlabel("Forecast Horizon (Days)")
    axes[0].set_ylabel("Detection Score (0–1)")
    axes[0].set_title("Experiment 5: Extreme Event Detection Skill")
    axes[0].grid(True, alpha=0.3)
    axes[0].legend(fontsize=8)

    w = 0.27
    x2 = np.arange(len(df_as))
    axes[1].bar(x2 - w, df_as["tmax_mae_before"], width=w, color="#94a3b8", label="No Assimilation")
    if "tmax_mae_bias_corr" in df_as.columns:
        axes[1].bar(x2, df_as["tmax_mae_bias_corr"], width=w, color="#f59e0b", label="Causal EMA Bias-Corr")
    axes[1].bar(x2 + w, df_as["tmax_mae_after_enkf"], width=w, color="#16a34a", label="Localized EnKF Update")
    axes[1].set_xticks(x2)
    axes[1].set_xticklabels([f"{h}d" for h in df_as["horizon_days"]])
    axes[1].set_xlabel("Forecast Horizon")
    axes[1].set_ylabel("Tmax MAE (°C)")
    axes[1].set_title("Experiment 4: Digital Twin EnKF vs Bias-Correction")
    axes[1].grid(axis="y", alpha=0.3)
    axes[1].legend(fontsize=8)

    fig.tight_layout()
    out = FIG_DIR / "fig10_extreme_events_evaluation.png"
    fig.savefig(out)
    plt.close(fig)
    return out


def fig11_industrial_vulnerability() -> Path | None:
    p_csv = RESULTS_DIR / "nexus_exp1_industrial_vulnerability.csv"
    if not p_csv.exists():
        return None
    df = pd.read_csv(p_csv).sort_values("vulnerability_index", ascending=True)
    fig, ax = plt.subplots(figsize=(11.5, 6.4))
    colors = [
        "#ef4444" if c == "coal_mine" else
        "#f97316" if c == "thermal_power" else
        "#0284c7" if c == "integrated_steel" else
        "#9333ea" if c == "aluminium_smelter_cpp" else "#eab308"
        for c in df["category"]
    ]
    bars = ax.barh(df["name"], df["vulnerability_index"], color=colors, edgecolor="#1e293b", linewidth=0.5)
    for bar, v in zip(bars, df["vulnerability_index"]):
        ax.text(v + 0.6, bar.get_y() + bar.get_height() / 2, f"{v:.1f}", va="center", fontsize=8)
    ax.set_xlim(0, 92)
    ax.set_xlabel("IPCC H-E-S-AC Industrial Climate Vulnerability Index (0–100)")
    ax.set_title("Nexus N1: Climate Vulnerability Across 16 Verified Chhattisgarh Industrial Facilities")
    ax.grid(axis="x", alpha=0.3)
    fig.tight_layout()
    out = FIG_DIR / "fig11_industrial_vulnerability.png"
    fig.savefig(out)
    plt.close(fig)
    return out


def fig12_agricultural_crop_stages(nexus: dict[str, Any]) -> Path:
    st = pd.DataFrame(nexus["exp_n2_agricultural"]["state_stage_summary"])
    df_d = pd.read_csv(RESULTS_DIR / "nexus_exp2_agricultural_stress.csv").head(12)

    fig, axes = plt.subplots(1, 2, figsize=(13, 4.8))
    x = np.arange(len(st))
    w = 0.36
    axes[0].bar(x - w / 2, st["state_mean_stress"], width=w, color="#10b981", label="33-District Mean")
    axes[0].bar(x + w / 2, st["state_max_stress"], width=w, color="#f59e0b", label="Peak District Stress")
    axes[0].set_xticks(x)
    axes[0].set_xticklabels([s.replace(" (", "\n(") for s in st["label"]], fontsize=8, rotation=12)
    axes[0].set_ylabel("Phenological Stress Index (0–100)")
    axes[0].set_title("Nexus N2: Kharif Paddy Growth-Stage Climate Stress")
    axes[0].legend()
    axes[0].grid(axis="y", alpha=0.3)

    axes[1].barh(df_d["district_name"][::-1], df_d["kharif_stress_index"][::-1], color="#059669", label="Kharif Stage Index")
    axes[1].set_xlabel("Mean Kharif Stress Index (0–100)")
    axes[1].set_title("Top 12 Vulnerable Kharif Paddy Districts (2024–2026)")
    axes[1].grid(axis="x", alpha=0.3)

    fig.tight_layout()
    out = FIG_DIR / "fig12_agricultural_crop_stages.png"
    fig.savefig(out)
    plt.close(fig)
    return out


def fig13_shared_water_stress_regimes(nexus: dict[str, Any]) -> Path:
    df_r = pd.DataFrame(nexus["exp_n3_water_stress"]["regime_comparison"])
    df_w = pd.read_csv(RESULTS_DIR / "nexus_exp3_water_stress_districts.csv").head(10)

    fig, axes = plt.subplots(1, 2, figsize=(13, 4.8))
    x = np.arange(len(df_r))
    axes[0].plot(x, df_r["state_mean_stress"], marker="o", lw=2.2, color="#0284c7", label="33-District Mean")
    axes[0].plot(x, df_r["industrial_corridor_mean_stress"], marker="s", lw=2.2, color="#f97316", label="Industrial Corridors")
    axes[0].set_xticks(x)
    axes[0].set_xticklabels([f"R{i+1}" for i in x])
    axes[0].set_xlabel("Hydro-Climatic & Demand Regime (R1 Normal -> R5 Combined -> R6 Efficiency)")
    axes[0].set_ylabel("Demand/Supply Water Stress Proxy (0–100)")
    axes[0].set_title("Nexus N3: Shared Industry–Agriculture Water Stress Regimes")
    axes[0].legend()
    axes[0].grid(True, alpha=0.3)

    y_pos = np.arange(len(df_w))
    h = 0.36
    axes[1].barh(y_pos + h / 2, df_w["combined_stress"][::-1], height=h, color="#e11d48", label="Combined Pressure (R5)")
    axes[1].barh(y_pos - h / 2, df_w["efficiency_stress"][::-1], height=h, color="#10b981", label="Improved Efficiency (R6)")
    axes[1].set_yticks(y_pos)
    axes[1].set_yticklabels(df_w["district_name"][::-1], fontsize=8.5)
    axes[1].set_xlabel("Water Stress Proxy (0–100)")
    axes[1].set_title("Top 10 Basin Hotspots: R5 Combined vs R6 Efficiency Mitigation")
    axes[1].legend(fontsize=8)
    axes[1].grid(axis="x", alpha=0.3)

    fig.tight_layout()
    out = FIG_DIR / "fig13_shared_water_stress_regimes.png"
    fig.savefig(out)
    plt.close(fig)
    return out


def fig14_compound_nexus_and_adaptation(nexus: dict[str, Any]) -> Path:
    df_c = pd.read_csv(RESULTS_DIR / "nexus_exp4_compound_risk.csv").head(10)
    df_a = pd.DataFrame(nexus["exp_n5_adaptation"])

    fig, axes = plt.subplots(1, 2, figsize=(13, 4.8))
    axes[0].barh(df_c["district_name"][::-1], df_c["compound_nexus_index"][::-1], color="#be123c")
    axes[0].set_xlabel("Probabilistic Multi-Sector Nexus Index (0–100)")
    axes[0].set_title("Nexus N4: Top 10 Compound Climate–Industry–Agri Hotspots")
    axes[0].grid(axis="x", alpha=0.3)

    x = np.arange(len(df_a))
    axes[1].bar(x, df_a["state_compound_risk"], width=0.45, color=["#f59e0b", "#ef4444", "#3b82f6", "#0ea5e9", "#10b981"])
    axes[1].set_xticks(x)
    axes[1].set_xticklabels([f"S{i+1}" for i in x])
    axes[1].set_xlabel("Adaptation Scenario (S1 Mod -> S2 Severe -> S3 Irr -> S4 Ind -> S5 Joint)")
    axes[1].set_ylabel("Statewide Mean Compound Risk (0–100)")
    axes[1].set_title("Nexus N5: Counterfactual Sensitivity & Adaptation Scenarios")
    axes[1].grid(axis="y", alpha=0.3)

    fig.tight_layout()
    out = FIG_DIR / "fig14_compound_nexus_and_adaptation.png"
    fig.savefig(out)
    plt.close(fig)
    return out


def fig15_historical_climate_and_soil_trends() -> Path | None:
    fused_csv = BASE_DIR / "datasets" / "fused_chhattisgarh_research.csv"
    if not fused_csv.exists():
        return None
    df = pd.read_csv(fused_csv, usecols=["date", "district_id", "temperature_2m_max", "precipitation_sum", "soil_moisture_0_to_7cm_mean"])
    df["year"] = pd.to_datetime(df["date"]).dt.year
    ann = df[(df["year"] >= 2017) & (df["year"] <= 2025)].groupby("year").agg(
        tmax_mean=("temperature_2m_max", "mean"),
        rain_annual=("precipitation_sum", lambda s: float(s.sum()) / 33.0),
        sm_mean=("soil_moisture_0_to_7cm_mean", "mean"),
    ).reset_index()

    fig, axes = plt.subplots(1, 3, figsize=(14.5, 4.3))
    axes[0].plot(ann["year"], ann["tmax_mean"], marker="o", color="#dc2626", lw=2)
    axes[0].set_title("Annual Mean Tmax Trend (2017–2025)")
    axes[0].set_ylabel("Temperature (°C)")
    axes[0].grid(alpha=0.3)

    axes[1].bar(ann["year"], ann["rain_annual"], color="#0284c7", alpha=0.85)
    axes[1].set_title("Mean Annual District Rainfall")
    axes[1].set_ylabel("Precipitation (mm/yr)")
    axes[1].grid(axis="y", alpha=0.3)

    axes[2].plot(ann["year"], ann["sm_mean"], marker="s", color="#10b981", lw=2)
    axes[2].set_title("ERA5-Land Topsoil Moisture (0–7 cm)")
    axes[2].set_ylabel("Volumetric Moisture (m³/m³)")
    axes[2].grid(alpha=0.3)

    fig.suptitle("Chhattisgarh Historical Multi-Year Climate & Soil Moisture Trends (33-District Mean)", fontweight="bold")
    fig.tight_layout()
    out = FIG_DIR / "fig15_historical_climate_and_soil_trends.png"
    fig.savefig(out)
    plt.close(fig)
    return out


def fig16_modis_2025_ndvi_trajectory() -> Path | None:
    modis_csv = BASE_DIR / "datasets" / "modis_ndvi_chhattisgarh.csv"
    if not modis_csv.exists():
        return None
    mdf = pd.read_csv(modis_csv)
    env = mdf.groupby("date")["modis_ndvi"].agg(["mean", "min", "max"]).sort_index().reset_index()

    fig, ax = plt.subplots(figsize=(11.5, 4.6))
    x = np.arange(len(env))
    ax.fill_between(x, env["min"], env["max"], color="#10b981", alpha=0.18, label="33-District Min–Max Envelope")
    ax.plot(x, env["mean"], color="#059669", lw=2.3, marker="o", ms=4, label="Statewide 33-District Mean")
    for did, color, lbl in [("bastar", "#2563eb", "Bastar (Plateau Forest)"), ("korba", "#f97316", "Korba (Industrial Belt)"), ("raipur", "#dc2626", "Raipur (Central Plain)")]:
        sub = mdf[mdf["district_id"] == did].sort_values("date")
        if len(sub) == len(env):
            ax.plot(x, sub["modis_ndvi"].values, lw=1.5, ls="--", color=color, label=lbl)

    tick_idx = x[::3]
    ax.set_xticks(tick_idx)
    ax.set_xticklabels([str(env["date"].iloc[i])[5:] for i in tick_idx], rotation=20)
    ax.set_ylabel("MODIS MOD13Q1 NDVI (0–1)")
    ax.set_xlabel("2025 16-Day Composite Date")
    ax.set_title("2025 Satellite Vegetation Trajectory (NASA MODIS MOD13Q1 v061 — 759 Composites)")
    ax.legend(loc="upper left", fontsize=8.5)
    ax.grid(alpha=0.3)

    fig.tight_layout()
    out = FIG_DIR / "fig16_modis_2025_ndvi_trajectory.png"
    fig.savefig(out)
    plt.close(fig)
    return out


def fig17_verification_horizon_baselines() -> Path | None:
    exp2_csv = RESULTS_DIR / "exp2_horizon_comparison.csv"
    if not exp2_csv.exists():
        return None
    df = pd.read_csv(exp2_csv)
    models = ["Persistence", "SeasonalClimatology", "XGBoost", "GRU", "ST-GNN+LSTM"]
    colors = ["#64748b", "#94a3b8", "#f59e0b", "#3b82f6", "#10b981"]

    fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.6))
    for m, col in zip(models, colors):
        sub = df[df["model"] == m].sort_values("horizon_days")
        if sub.empty:
            continue
        axes[0].plot(sub["horizon_days"], sub["tmax_mae"], marker="o", lw=2 if m == "ST-GNN+LSTM" else 1.5, color=col, label=m)
        axes[1].plot(sub["horizon_days"], sub["rain_mae"], marker="s", lw=2 if m == "ST-GNN+LSTM" else 1.5, color=col, label=m)

    axes[0].set_title("Tmax MAE Across Lead Times (1d, 3d, 5d, 7d)")
    axes[0].set_xlabel("Forecast Horizon (Days)")
    axes[0].set_ylabel("Tmax MAE (°C)")
    axes[0].set_xticks([1, 3, 5, 7])
    axes[0].grid(alpha=0.3)
    axes[0].legend(fontsize=8)

    axes[1].set_title("Precipitation MAE Across Lead Times (1d, 3d, 5d, 7d)")
    axes[1].set_xlabel("Forecast Horizon (Days)")
    axes[1].set_ylabel("Rainfall MAE (mm)")
    axes[1].set_xticks([1, 3, 5, 7])
    axes[1].grid(alpha=0.3)
    axes[1].legend(fontsize=8)

    fig.suptitle("Multi-Horizon Out-of-Sample Forecast Verification vs Persistence & Climatology", fontweight="bold")
    fig.tight_layout()
    out = FIG_DIR / "fig17_verification_horizon_baselines.png"
    fig.savefig(out)
    plt.close(fig)
    return out


def generate_all_figures() -> list[str]:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    master = json.loads((RESULTS_DIR / "master_research_results.json").read_text(encoding="utf-8"))
    generated = [
        fig01_system_architecture(),
        fig02_stgnn_lstm_architecture(),
        fig03_enkf_workflow(),
        fig04_district_graph(master),
        fig05_actual_vs_predicted(master),
        fig06_model_comparison(master),
        fig07_ablation_and_xai(master),
        fig08_district_error_heatmap(master),
        fig09_uncertainty_calibration(master),
        fig10_extreme_events_and_assimilation(master),
    ]
    nexus_json = RESULTS_DIR / "nexus_experiments_results.json"
    if nexus_json.exists():
        nexus = json.loads(nexus_json.read_text(encoding="utf-8"))
        for maybe_p in (
            fig11_industrial_vulnerability(),
            fig12_agricultural_crop_stages(nexus),
            fig13_shared_water_stress_regimes(nexus),
            fig14_compound_nexus_and_adaptation(nexus),
        ):
            if maybe_p is not None:
                generated.append(maybe_p)
    for extra_p in (
        fig15_historical_climate_and_soil_trends(),
        fig16_modis_2025_ndvi_trajectory(),
        fig17_verification_horizon_baselines(),
    ):
        if extra_p is not None:
            generated.append(extra_p)
    return [str(p) for p in generated]


if __name__ == "__main__":
    paths = generate_all_figures()
    print(f"Generated {len(paths)} figures in {FIG_DIR}")
    for p in paths:
        print(" -", Path(p).name)
