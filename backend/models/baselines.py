"""
Baseline Forecasting Models for Chhattisgarh 33-District Climate Benchmark:
  1. PersistenceBaseline: y(t + h) = y(t)
  2. SeasonalClimatologyBaseline: District x Month-Day (or Month) mean climatology fit strictly on training split
  3. RandomForestForecaster: Multi-horizon / multi-target scikit-learn RandomForestRegressor
  4. XGBoostForecaster: Multi-horizon / multi-target XGBRegressor
"""

from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.multioutput import MultiOutputRegressor
from xgboost import XGBRegressor


class PersistenceBaseline:
    """Predicts future horizon h equals the last observed day's target values."""

    def __init__(self, target_in_feature_indices: list[int], horizons: list[int] = [1, 3, 5, 7]):
        self.target_in_feature_indices = target_in_feature_indices
        self.horizons = horizons

    def fit(self, *args: Any, **kwargs: Any) -> "PersistenceBaseline":
        return self

    def predict(self, X_raw: np.ndarray) -> np.ndarray:
        """
        X_raw: (N_samples, T, F) in original physical units.
        Returns: (N_samples, H, D_targets)
        """
        last_obs = X_raw[:, -1, :][:, self.target_in_feature_indices]  # (N, D)
        return np.repeat(last_obs[:, None, :], len(self.horizons), axis=1)


class SeasonalClimatologyBaseline:
    """
    District x Day-of-Year smoothed climatological mean baseline,
    fit strictly on the training period (`2016-2022`).
    """

    def __init__(self, horizons: list[int] = [1, 3, 5, 7]):
        self.horizons = horizons
        self.lookup: dict[tuple[str, int], np.ndarray] = {}
        self.global_mean: np.ndarray | None = None

    def fit(
        self,
        district_ids: np.ndarray,
        doy: np.ndarray,
        targets_raw: np.ndarray,
    ) -> "SeasonalClimatologyBaseline":
        self.global_mean = np.nanmean(targets_raw, axis=0)
        # Group by (district_id, month-bucket or week-of-year [1..53]) for robust estimation
        weeks = np.clip((doy - 1) // 7, 0, 52)
        unique_dists = np.unique(district_ids)
        for did in unique_dists:
            d_mask = district_ids == did
            dist_fallback = np.nanmean(targets_raw[d_mask], axis=0)
            for w in range(53):
                w_mask = d_mask & (weeks == w)
                if np.any(w_mask):
                    self.lookup[(str(did), int(w))] = np.nanmean(targets_raw[w_mask], axis=0)
                else:
                    self.lookup[(str(did), int(w))] = dist_fallback
        return self

    def predict(self, district_ids: np.ndarray, target_doys: np.ndarray) -> np.ndarray:
        """
        target_doys: (N_samples, H) integer day-of-year [1..366] for each horizon.
        Returns: (N_samples, H, D_targets)
        """
        n_samples, n_h = target_doys.shape
        d_out = len(self.global_mean)
        preds = np.zeros((n_samples, n_h, d_out), dtype=np.float32)
        for i in range(n_samples):
            did = str(district_ids[i])
            for h_idx in range(n_h):
                w = int(np.clip((int(target_doys[i, h_idx]) - 1) // 7, 0, 52))
                preds[i, h_idx] = self.lookup.get((did, w), self.global_mean)
        return preds


def _flatten_temporal_features(X: np.ndarray) -> np.ndarray:
    """
    Convert (N, T, F) scaled window into tabular summary + recent lags:
    [last_day (F), prev_day (F), window_mean (F), window_std (F)] -> (N, 4*F).
    """
    last = X[:, -1, :]
    prev = X[:, -2, :] if X.shape[1] >= 2 else last
    mean = X.mean(axis=1)
    std = X.std(axis=1)
    return np.concatenate([last, prev, mean, std], axis=1).astype(np.float32)


class RandomForestForecaster:
    """Multi-horizon Random Forest regressor in scaled feature/target space."""

    def __init__(self, n_estimators: int = 80, max_depth: int = 14, random_state: int = 42):
        self.model = RandomForestRegressor(
            n_estimators=n_estimators,
            max_depth=max_depth,
            min_samples_leaf=5,
            n_jobs=-1,
            random_state=random_state,
        )
        self.n_horizons = 4
        self.n_targets = 7

    def fit(self, X_seq: np.ndarray, Y_multi: np.ndarray) -> "RandomForestForecaster":
        self.n_horizons = Y_multi.shape[1]
        self.n_targets = Y_multi.shape[2]
        Xf = _flatten_temporal_features(X_seq)
        Yf = Y_multi.reshape(len(Y_multi), -1)
        self.model.fit(Xf, Yf)
        return self

    def predict(self, X_seq: np.ndarray) -> np.ndarray:
        Xf = _flatten_temporal_features(X_seq)
        pred = self.model.predict(Xf)
        return pred.reshape(len(X_seq), self.n_horizons, self.n_targets).astype(np.float32)


class XGBoostForecaster:
    """Multi-horizon XGBoost regressor across (horizon x target) outputs."""

    def __init__(self, n_estimators: int = 120, max_depth: int = 6, learning_rate: float = 0.06, random_state: int = 42):
        base = XGBRegressor(
            n_estimators=n_estimators,
            max_depth=max_depth,
            learning_rate=learning_rate,
            subsample=0.85,
            colsample_bytree=0.85,
            tree_method="hist",
            n_jobs=-1,
            random_state=random_state,
            verbosity=0,
        )
        self.model = MultiOutputRegressor(base, n_jobs=1)
        self.n_horizons = 4
        self.n_targets = 7

    def fit(self, X_seq: np.ndarray, Y_multi: np.ndarray) -> "XGBoostForecaster":
        self.n_horizons = Y_multi.shape[1]
        self.n_targets = Y_multi.shape[2]
        Xf = _flatten_temporal_features(X_seq)
        Yf = Y_multi.reshape(len(Y_multi), -1)
        self.model.fit(Xf, Yf)
        return self

    def predict(self, X_seq: np.ndarray) -> np.ndarray:
        Xf = _flatten_temporal_features(X_seq)
        pred = self.model.predict(Xf)
        return pred.reshape(len(X_seq), self.n_horizons, self.n_targets).astype(np.float32)
