"""
Digital Twin State Synchronization & Assimilation Manager.

Maintains live, predicted (background), and EnKF-assimilated (updated) regional state
vectors across all 33 Chhattisgarh districts, records synchronization timestamps,
and computes revised multi-horizon forecasts after state assimilation.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import numpy as np

from assimilation.enkf import DEFAULT_OBS_STD, LocalizedEnKF, generate_background_ensemble
from data.district_graph import build_district_graph
from data_locations import DISTRICTS

STATE_VARS = [
    "temperature_2m_max",
    "temperature_2m_min",
    "temperature_2m_mean",
    "precipitation_sum",
    "relative_humidity_2m_mean",
    "wind_speed_10m_mean",
    "soil_moisture_0_to_7cm_mean",
]


class DigitalTwinManager:
    """Manages state prediction, observation assimilation via EnKF, and sync history."""

    def __init__(self, cutoff_km: float = 180.0, n_members: int = 32):
        self.graph = build_district_graph()
        self.n_members = n_members
        self.enkf = LocalizedEnKF(
            dist_km=self.graph["dist_km"],
            n_vars=len(STATE_VARS),
            cutoff_km=cutoff_km,
            obs_std=DEFAULT_OBS_STD,
        )
        self.last_sync_utc: str | None = None
        self.last_state: dict[str, Any] | None = None
        self.sync_history: list[dict[str, Any]] = []

    def step_assimilate(
        self,
        predicted_state: np.ndarray,
        predicted_spread: np.ndarray,
        observed_state: np.ndarray,
        obs_mask: np.ndarray | None = None,
        timestamp_utc: str | None = None,
    ) -> dict[str, Any]:
        """
        Execute one Digital Twin assimilation cycle:
          1. Generate background ensemble from model prediction & uncertainty
          2. Assimilate incoming observations via Localized EnKF
          3. Store updated state, innovations, and sync timestamp
        """
        ts = timestamp_utc or datetime.now(timezone.utc).isoformat()
        ens_bg = generate_background_ensemble(
            pred_mean=predicted_state,
            pred_std=predicted_spread,
            spatial_corr_chol=self.enkf.spatial_chol,
            n_members=self.n_members,
        )
        res = self.enkf.assimilate(ens_bg, observed_state, obs_mask=obs_mask)
        self.last_sync_utc = ts

        districts_payload = []
        for idx, d in enumerate(DISTRICTS):
            bg = res["background_mean"][idx]
            obs = observed_state[idx]
            ana = res["analysis_mean"][idx]
            inc = res["increment"][idx]
            std = res["analysis_std"][idx]
            districts_payload.append({
                "district_id": d["id"],
                "district_name": d["name"],
                "lat": d["lat"],
                "lon": d["lon"],
                "predicted_state": {k: round(float(bg[j]), 3) for j, k in enumerate(STATE_VARS)},
                "observed_state": {
                    k: (None if np.isnan(obs[j]) else round(float(obs[j]), 3))
                    for j, k in enumerate(STATE_VARS)
                },
                "updated_state": {k: round(float(ana[j]), 3) for j, k in enumerate(STATE_VARS)},
                "state_correction": {k: round(float(inc[j]), 3) for j, k in enumerate(STATE_VARS)},
                "posterior_std": {k: round(float(std[j]), 3) for j, k in enumerate(STATE_VARS)},
            })

        # Compute innovation RMSE vs analysis-observation residual RMSE
        valid_t = ~np.isnan(observed_state[:, 2])
        bg_temp_rmse = float(np.sqrt(np.mean((res["background_mean"][valid_t, 2] - observed_state[valid_t, 2]) ** 2))) if np.any(valid_t) else 0.0
        ana_temp_rmse = float(np.sqrt(np.mean((res["analysis_mean"][valid_t, 2] - observed_state[valid_t, 2]) ** 2))) if np.any(valid_t) else 0.0

        valid_r = ~np.isnan(observed_state[:, 3])
        bg_rain_rmse = float(np.sqrt(np.mean((res["background_mean"][valid_r, 3] - observed_state[valid_r, 3]) ** 2))) if np.any(valid_r) else 0.0
        ana_rain_rmse = float(np.sqrt(np.mean((res["analysis_mean"][valid_r, 3] - observed_state[valid_r, 3]) ** 2))) if np.any(valid_r) else 0.0

        snapshot = {
            "sync_timestamp_utc": ts,
            "assimilation_method": "Localized Stochastic EnKF (M=32, Gaspari-Cohn L=180 km)",
            "state_variables": STATE_VARS,
            "diagnostics": {
                "background_temp_rmse_c": round(bg_temp_rmse, 3),
                "analysis_temp_rmse_c": round(ana_temp_rmse, 3),
                "background_rain_rmse_mm": round(bg_rain_rmse, 3),
                "analysis_rain_rmse_mm": round(ana_rain_rmse, 3),
                "mean_abs_temp_correction_c": round(float(np.mean(np.abs(res["increment"][:, 2]))), 3),
                "mean_abs_sm_correction": round(float(np.mean(np.abs(res["increment"][:, 6]))), 4),
            },
            "districts": districts_payload,
            "_raw_analysis": res["analysis_mean"],
        }
        self.last_state = snapshot
        self.sync_history.append({
            "sync_timestamp_utc": ts,
            "bg_temp_rmse_c": snapshot["diagnostics"]["background_temp_rmse_c"],
            "ana_temp_rmse_c": snapshot["diagnostics"]["analysis_temp_rmse_c"],
            "bg_rain_rmse_mm": snapshot["diagnostics"]["background_rain_rmse_mm"],
            "ana_rain_rmse_mm": snapshot["diagnostics"]["analysis_rain_rmse_mm"],
        })
        self.sync_history = self.sync_history[-30:]
        return snapshot
