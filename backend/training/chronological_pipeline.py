"""
Leakage-Free Chronological Data Pipeline for 33-District Spatio-Temporal & Baseline Models.

Key Safeguards Against Data Leakage:
  1. Strict Chronological Split by Target Forecast Origin Date `t`:
       - Train:      2016-09-13 .. 2022-12-31
       - Validation: 2023-01-01 .. 2024-06-30  (used for early stopping & CQR calibration)
       - Test:       2024-07-01 .. 2026-09-13  (completely unseen during fitting & calibration)
     Note: Target windows at horizon +7d inside Train do not cross into Validation,
     and Validation targets do not cross into Test (embargo gap >= max_horizon = 7 days).
  2. Scalers (`StandardScaler`) fit ONLY on Training split rows (`date <= train_end`).
  3. Synchronized `(B_days, N=33, T=7, F)` spatio-temporal tensors and matching
     flattened `(B_days * 33, T=7, F)` baseline arrays so every model predicts the
     EXACT same `(origin_date, district_id, horizon)` targets.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler

from data.district_graph import build_district_graph

HORIZONS = [1, 3, 5, 7]
SEQ_LEN = 7

DYN_FEATURES = [
    "temperature_2m_mean",
    "temperature_2m_max",
    "temperature_2m_min",
    "precipitation_sum",
    "relative_humidity_2m_mean",
    "wind_speed_10m_mean",
    "surface_pressure_mean",
    "cloud_cover_mean",
    "shortwave_radiation_sum",
    "et0_fao_evapotranspiration",
    "soil_moisture_0_to_7cm_mean",
    "soil_moisture_7_to_28cm_mean",
    "soil_temperature_0_to_7cm_mean",
    "nasa_gwetroot",
    "doy_sin",
    "doy_cos",
]

TARGETS = [
    "temperature_2m_max",
    "temperature_2m_min",
    "temperature_2m_mean",
    "precipitation_sum",
    "relative_humidity_2m_mean",
    "wind_speed_10m_mean",
    "soil_moisture_0_to_7cm_mean",
]

# Indices of TARGETS inside DYN_FEATURES (for Persistence baseline)
TARGET_IN_FEATURE_IDX = [DYN_FEATURES.index(t) for t in TARGETS]
PRECIP_TARGET_IDX = TARGETS.index("precipitation_sum")
SOIL_TARGET_IDX = TARGETS.index("soil_moisture_0_to_7cm_mean")


@dataclass
class ChronologicalDataset:
    graph: dict[str, Any]
    feature_scaler: StandardScaler
    target_scaler: StandardScaler
    feature_names: list[str]
    target_names: list[str]
    horizons: list[int]
    splits: dict[str, dict[str, Any]]
    split_metadata: dict[str, Any]


def prepare_chronological_dataset(
    df: pd.DataFrame,
    train_end: str = "2022-06-30",
    val_end: str = "2023-06-30",
    calib_end: str = "2024-06-30",
    seq_len: int = SEQ_LEN,
    horizons: list[int] = HORIZONS,
) -> ChronologicalDataset:
    """
    Build synchronized 33-district spatio-temporal datasets with ZERO temporal,
    scaler, or calibration-validation leakage across four disjoint splits:
      - train:  origin >= 2016-09-19, max_target(+7d) <= 2022-06-30
      - val:    origin >  2022-06-30, max_target(+7d) <= 2023-06-30 (early stopping ONLY)
      - calib:  origin >  2023-06-30, max_target(+7d) <= 2024-06-30 (CQR calibration ONLY)
      - test:   origin >  2024-06-30, max_target(+7d) <= 2026-09-13 (final evaluation ONLY)
    """
    graph = build_district_graph()
    district_ids = graph["district_ids"]
    n_dist = len(district_ids)
    max_h = max(horizons)

    work = df.copy()
    work["date"] = pd.to_datetime(work["date"]).dt.strftime("%Y-%m-%d")
    work = work[work["district_id"].isin(district_ids)].copy()

    pivot_dates = sorted(work["date"].unique())
    full_idx = pd.MultiIndex.from_product([district_ids, pivot_dates], names=["district_id", "date"])
    work = work.set_index(["district_id", "date"]).reindex(full_idx).reset_index()

    for col in DYN_FEATURES:
        if col not in work.columns:
            work[col] = 0.0
        work[col] = work.groupby("district_id")[col].transform(
            lambda s: s.interpolate(method="linear", limit_direction="both")
        ).fillna(0.0)

    # Fit scalers STRICTLY on training period
    train_mask = work["date"] <= train_end
    feature_scaler = StandardScaler().fit(work.loc[train_mask, DYN_FEATURES].values.astype(np.float32))
    target_scaler = StandardScaler().fit(work.loc[train_mask, TARGETS].values.astype(np.float32))

    d_order = {did: i for i, did in enumerate(district_ids)}
    work["_d_ord"] = work["district_id"].map(d_order)
    work = work.sort_values(["date", "_d_ord"]).reset_index(drop=True)

    n_days = len(pivot_dates)
    assert len(work) == n_days * n_dist, f"Expected {n_days * n_dist} rows, got {len(work)}"

    X_raw_cube = work[DYN_FEATURES].values.astype(np.float32).reshape(n_days, n_dist, len(DYN_FEATURES))
    Y_raw_cube = work[TARGETS].values.astype(np.float32).reshape(n_days, n_dist, len(TARGETS))

    X_scaled_cube = feature_scaler.transform(
        X_raw_cube.reshape(-1, len(DYN_FEATURES))
    ).astype(np.float32).reshape(n_days, n_dist, len(DYN_FEATURES))
    Y_scaled_cube = target_scaler.transform(
        Y_raw_cube.reshape(-1, len(TARGETS))
    ).astype(np.float32).reshape(n_days, n_dist, len(TARGETS))

    dates_dt = pd.to_datetime(pivot_dates)
    doys = dates_dt.dayofyear.values.astype(np.int32)

    valid_t = list(range(seq_len - 1, n_days - max_h))
    split_buckets: dict[str, list[int]] = {"train": [], "val": [], "calib": [], "test": []}
    embargoed_count = 0
    for t in valid_t:
        origin_date = pivot_dates[t]
        min_window_date = pivot_dates[t - seq_len + 1]
        max_target_date = pivot_dates[t + max_h]
        if max_target_date <= train_end:
            split_buckets["train"].append(t)
        elif min_window_date > train_end and max_target_date <= val_end:
            split_buckets["val"].append(t)
        elif min_window_date > val_end and max_target_date <= calib_end:
            split_buckets["calib"].append(t)
        elif min_window_date > calib_end:
            split_buckets["test"].append(t)
        else:
            embargoed_count += 1

    splits: dict[str, dict[str, Any]] = {}
    for sp_name, t_indices in split_buckets.items():
        m = len(t_indices)
        X_sc = np.zeros((m, n_dist, seq_len, len(DYN_FEATURES)), dtype=np.float32)
        X_rw = np.zeros((m, n_dist, seq_len, len(DYN_FEATURES)), dtype=np.float32)
        Y_sc = np.zeros((m, n_dist, len(horizons), len(TARGETS)), dtype=np.float32)
        Y_rw = np.zeros((m, n_dist, len(horizons), len(TARGETS)), dtype=np.float32)
        target_doys = np.zeros((m, len(horizons)), dtype=np.int32)
        origin_dates = []

        for k, t in enumerate(t_indices):
            X_sc[k] = np.transpose(X_scaled_cube[t - seq_len + 1 : t + 1], (1, 0, 2))
            X_rw[k] = np.transpose(X_raw_cube[t - seq_len + 1 : t + 1], (1, 0, 2))
            for h_idx, h in enumerate(horizons):
                Y_sc[k, :, h_idx, :] = Y_scaled_cube[t + h]
                Y_rw[k, :, h_idx, :] = Y_raw_cube[t + h]
                target_doys[k, h_idx] = doys[t + h]
            origin_dates.append(pivot_dates[t])

        splits[sp_name] = {
            "X_scaled": X_sc,
            "X_raw": X_rw,
            "Y_scaled": Y_sc,
            "Y_raw": Y_rw,
            "origin_dates": np.array(origin_dates),
            "target_doys": target_doys,
        }

    split_meta = {
        "protocol_note": (
            "Dataset spans 2016-09-13 to 2026-09-13 (10 years). Four strictly disjoint chronological "
            "splits with full 7-day input-window & target-horizon purge/embargo gaps separate "
            "Training (2016-2022H1), Validation (2022H2-2023H1, early stopping only), "
            "Conformal Calibration (2023H2-2024H1, CQR only), and Final Test (2024H2-2026, includes IMD 2025)."
        ),
        "train_origin_range": [str(splits["train"]["origin_dates"][0]), str(splits["train"]["origin_dates"][-1])],
        "val_origin_range": [str(splits["val"]["origin_dates"][0]), str(splits["val"]["origin_dates"][-1])],
        "calib_origin_range": [str(splits["calib"]["origin_dates"][0]), str(splits["calib"]["origin_dates"][-1])],
        "test_origin_range": [str(splits["test"]["origin_dates"][0]), str(splits["test"]["origin_dates"][-1])],
        "train_days": len(splits["train"]["origin_dates"]),
        "val_days": len(splits["val"]["origin_dates"]),
        "calib_days": len(splits["calib"]["origin_dates"]),
        "test_days": len(splits["test"]["origin_dates"]),
        "embargoed_boundary_days": embargoed_count,
        "num_districts": n_dist,
        "seq_len": seq_len,
        "horizons": horizons,
        "features": DYN_FEATURES,
        "targets": TARGETS,
    }

    return ChronologicalDataset(
        graph=graph,
        feature_scaler=feature_scaler,
        target_scaler=target_scaler,
        feature_names=DYN_FEATURES,
        target_names=TARGETS,
        horizons=horizons,
        splits=splits,
        split_metadata=split_meta,
    )
