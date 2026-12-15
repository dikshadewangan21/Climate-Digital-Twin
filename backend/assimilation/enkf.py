"""
Localized Ensemble Kalman Filter (EnKF) for 33-District Regional Climate Digital Twin.

State-Space Formulation:
  At daily step t, the joint regional state vector across N = 33 districts and
  D = 7 assimilated state variables is:
      x_t in R^(N * D)
  where each district node carries:
      [T_max (°C), T_min (°C), T_mean (°C), Precip (mm), RH (%), Wind (km/h), SoilMoisture_0_7cm (m3/m3)]

  1. Forecast / Background Ensemble:
       X_b^(m) = f_model(X_{t-7:t-1}) + eta^(m),  m = 1..M
     calibrated with predictive quantile spread (P90 - P10) / 2.563 and spatial
     correlation structure across the 33-district graph.
  2. Spatial Covariance Localization (Gaspari-Cohn, radius L_loc = 180 km):
       B_loc = (A_b A_b^T) odot C_loc
     prevents spurious long-range sampling correlations across Chhattisgarh.
  3. Stochastic EnKF Analysis Update (Burgers et al., 1998):
       K = B_loc H^T (H B_loc H^T + R)^(-1)
       x_a^(m) = x_b^(m) + K (y_obs + eps^(m) - H x_b^(m)),   eps^(m) ~ N(0, R)
     followed by physical feasibility projection (R >= 0, RH in [5, 100], SM in [0.02, 0.65]).
  4. Causal Backtesting:
     At origin t, ONLY observations up to day t (y_t) are assimilated before issuing
     revised forecasts for t+1, t+3, t+5, t+7.
"""

from __future__ import annotations

import numpy as np


# Physical observation error standard deviations per state variable
DEFAULT_OBS_STD = np.array([
    0.75,   # temperature_2m_max (°C)
    0.75,   # temperature_2m_min (°C)
    0.60,   # temperature_2m_mean (°C)
    2.20,   # precipitation_sum (mm/day)
    4.50,   # relative_humidity_2m_mean (%)
    1.80,   # wind_speed_10m_mean (km/h)
    0.022,  # soil_moisture_0_to_7cm_mean (m3/m3)
], dtype=np.float64)


def gaspari_cohn(dist_km: np.ndarray, cutoff_km: float = 180.0) -> np.ndarray:
    """Compactly supported 5th-order piecewise rational correlation function (Gaspari & Cohn, 1999)."""
    c = cutoff_km / 2.0
    r = np.abs(dist_km) / max(c, 1e-6)
    rho = np.zeros_like(r, dtype=np.float64)

    m1 = r <= 1.0
    r1 = r[m1]
    rho[m1] = 1.0 - (5.0 / 3.0) * r1**2 + (5.0 / 8.0) * r1**3 + 0.5 * r1**4 - 0.25 * r1**5

    m2 = (r > 1.0) & (r <= 2.0)
    r2 = r[m2]
    rho[m2] = (
        4.0 - 5.0 * r2 + (5.0 / 3.0) * r2**2 + (5.0 / 8.0) * r2**3
        - 0.5 * r2**4 + (1.0 / 12.0) * r2**5 - (2.0 / (3.0 * r2))
    )
    return np.clip(rho, 0.0, 1.0)


def build_block_localization(dist_km: np.ndarray, n_vars: int, cutoff_km: float = 180.0) -> np.ndarray:
    """Expand (N, N) Gaspari-Cohn spatial localization matrix to (N*D, N*D)."""
    rho_spatial = gaspari_cohn(dist_km, cutoff_km=cutoff_km)
    return np.kron(rho_spatial, np.ones((n_vars, n_vars), dtype=np.float64))


def generate_background_ensemble(
    pred_mean: np.ndarray,
    pred_std: np.ndarray,
    spatial_corr_chol: np.ndarray,
    n_members: int = 32,
    rng: np.random.Generator | None = None,
) -> np.ndarray:
    """
    Generate spatially correlated background ensemble of shape (M, N, D).
    pred_mean: (N, D)
    pred_std:  (N, D)
    spatial_corr_chol: (N, N) Cholesky factor of spatial correlation matrix
    """
    rng = rng or np.random.default_rng(42)
    N, D = pred_mean.shape
    z = rng.standard_normal((n_members, N, D))
    # Impose spatial correlation across districts for each variable channel
    z_spat = np.einsum("ij,mjd->mid", spatial_corr_chol, z)
    ens = pred_mean[None, :, :] + z_spat * np.maximum(pred_std[None, :, :], 1e-4)
    return _enforce_physical_bounds(ens)


def _enforce_physical_bounds(state: np.ndarray) -> np.ndarray:
    """Clamp assimilated state tensor (..., 7) to physically valid domain."""
    s = state.copy()
    # [Tmax, Tmin, Tmean, Precip, RH, Wind, SM]
    s[..., 3] = np.maximum(0.0, s[..., 3])
    s[..., 4] = np.clip(s[..., 4], 5.0, 100.0)
    s[..., 5] = np.maximum(0.0, s[..., 5])
    s[..., 6] = np.clip(s[..., 6], 0.02, 0.65)
    # Thermal consistency: Tmin <= Tmean <= Tmax
    s[..., 1] = np.minimum(s[..., 1], s[..., 2])
    s[..., 0] = np.maximum(s[..., 0], s[..., 2])
    return s


class LocalizedEnKF:
    """Localized Stochastic Ensemble Kalman Filter over 33 Chhattisgarh districts."""

    def __init__(
        self,
        dist_km: np.ndarray,
        n_vars: int = 7,
        cutoff_km: float = 180.0,
        obs_std: np.ndarray | None = None,
        inflation: float = 1.05,
        seed: int = 42,
    ):
        self.n_nodes = dist_km.shape[0]
        self.n_vars = n_vars
        self.state_dim = self.n_nodes * self.n_vars
        self.loc_matrix = build_block_localization(dist_km, n_vars, cutoff_km=cutoff_km)
        self.obs_std = obs_std if obs_std is not None else DEFAULT_OBS_STD
        self.inflation = inflation
        self.rng = np.random.default_rng(seed)

        # Smooth spatial Cholesky factor for ensemble perturbations
        rho = gaspari_cohn(dist_km, cutoff_km=cutoff_km) + 1e-3 * np.eye(self.n_nodes)
        self.spatial_chol = np.linalg.cholesky(rho)

    def assimilate(
        self,
        ensemble_bg: np.ndarray,
        obs: np.ndarray,
        obs_mask: np.ndarray | None = None,
    ) -> dict[str, np.ndarray]:
        """
        Perform one EnKF analysis cycle.

        ensemble_bg: (M, N, D) background state ensemble
        obs:         (N, D) observed state values (NaNs allowed if masked)
        obs_mask:    (N, D) boolean mask of available observations (default: ~isnan(obs))

        Returns dict with:
          - analysis_ensemble: (M, N, D)
          - analysis_mean:     (N, D)
          - analysis_std:      (N, D)
          - background_mean:   (N, D)
          - innovation:        (N, D) (obs - background_mean where observed)
          - increment:         (N, D) (analysis_mean - background_mean)
          - kalman_gain_diag:  (N, D) effective scalar shrinkage per variable
        """
        M, N, D = ensemble_bg.shape
        bg_flat = ensemble_bg.reshape(M, self.state_dim)
        bg_mean = bg_flat.mean(axis=0)

        # Multiplicative covariance inflation to prevent filter divergence
        anomalies = (bg_flat - bg_mean[None, :]) * self.inflation
        bg_inflated = bg_mean[None, :] + anomalies

        if obs_mask is None:
            obs_mask = ~np.isnan(obs)
        obs_flat_mask = obs_mask.reshape(-1)
        obs_indices = np.where(obs_flat_mask)[0]

        if len(obs_indices) == 0:
            return {
                "analysis_ensemble": ensemble_bg.copy(),
                "analysis_mean": bg_mean.reshape(N, D),
                "analysis_std": bg_flat.std(axis=0).reshape(N, D),
                "background_mean": bg_mean.reshape(N, D),
                "innovation": np.zeros((N, D), dtype=np.float64),
                "increment": np.zeros((N, D), dtype=np.float64),
                "kalman_gain_diag": np.zeros((N, D), dtype=np.float64),
            }

        # Localized background error covariance B_loc = (A^T A / (M-1)) * loc
        B = (anomalies.T @ anomalies) / max(1, M - 1)
        B_loc = B * self.loc_matrix

        # Subset to observed entries H (p x state_dim) via indexing
        B_HT = B_loc[:, obs_indices]                 # (state_dim, p)
        H_B_HT = B_loc[np.ix_(obs_indices, obs_indices)]  # (p, p)

        obs_std_full = np.tile(self.obs_std, N)
        R_diag = obs_std_full[obs_indices] ** 2
        S = H_B_HT + np.diag(R_diag) + 1e-6 * np.eye(len(obs_indices))

        # Solve K = B_HT @ S^-1 via linear system for numerical stability
        K = np.linalg.solve(S.T, B_HT.T).T  # (state_dim, p)

        y_obs = obs.reshape(-1)[obs_indices]
        eps = self.rng.normal(0.0, obs_std_full[obs_indices], size=(M, len(obs_indices)))
        y_pert = y_obs[None, :] + eps  # (M, p)

        innovations_ens = y_pert - bg_inflated[:, obs_indices]  # (M, p)
        ana_flat = bg_inflated + innovations_ens @ K.T
        ana_ens = _enforce_physical_bounds(ana_flat.reshape(M, N, D))

        ana_mean = ana_ens.mean(axis=0)
        ana_std = ana_ens.std(axis=0)
        bg_mean_2d = bg_mean.reshape(N, D)

        innov_2d = np.zeros((N, D), dtype=np.float64)
        innov_2d.reshape(-1)[obs_indices] = y_obs - bg_mean[obs_indices]

        k_diag = np.zeros(self.state_dim, dtype=np.float64)
        k_diag[obs_indices] = np.diag(K[obs_indices, :])

        return {
            "analysis_ensemble": ana_ens,
            "analysis_mean": ana_mean,
            "analysis_std": ana_std,
            "background_mean": bg_mean_2d,
            "innovation": innov_2d,
            "increment": ana_mean - bg_mean_2d,
            "kalman_gain_diag": k_diag.reshape(N, D),
        }
