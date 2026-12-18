"""
Persistent Autonomous Digital Twin Synchronization Engine & Multi-Worker Scheduler (Section 4).

Coordinates:
  - DB-backed SchedulerLock preventing concurrent duplicate syncs across workers/requests
  - Single-HTTP 33-district batch Open-Meteo Live Weather fetching
  - Dual-track Soil Moisture persistence (Open-Meteo hourly depth analysis + periodic ERA5-Land)
  - Time-aligned 24h observation building + outlier/staleness-gated EnKF assimilation
  - Persistent DistrictTwinSnapshot & SyncRun history surviving backend restarts
  - Multi-horizon CQR forecast persistence & realized 24h verification loop
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import socket
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import torch
from sqlalchemy import desc, select

from assimilation.twin_manager import DigitalTwinManager, STATE_VARS
from data.district_graph import build_district_graph
from data.multi_source_fusion import FUSED_CSV
from training.chronological_pipeline import (
    DYN_FEATURES,
    HORIZONS,
    PRECIP_TARGET_IDX,
    SEQ_LEN,
    SOIL_TARGET_IDX,
    TARGETS,
)
from data_locations import BY_ID, DISTRICTS
from db.models import DistrictTwinSnapshot, ProviderHealthEvent, SchedulerLock, SyncRun
from db.session import get_db, init_db_schema
from models.st_gnn_lstm import STGNNLSTM
from services.enkf_validator import compute_aligned_24h_observation, validate_and_mask_enkf_observations
from services.forecast_verifier import save_forecasts_to_db, verify_due_forecasts
from services.soil_moisture_service import (
    get_latest_soil_moisture_map,
    refresh_era5_land_soil_moisture,
    store_nwp_soil_analysis_from_batch,
)
from uncertainty.conformal import apply_conformal_adjustments
from weather_service import live_weather_all_33

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
CKPT_DIR = BASE_DIR / "saved_models_research"

DEFAULT_SYNC_INTERVAL_MINUTES = max(5, int(os.getenv("SYNC_INTERVAL_MINUTES", "30")))
ENABLE_BACKGROUND_SYNC = os.getenv("ENABLE_BACKGROUND_SYNC", "true").lower() in ("1", "true", "yes")
HOLDER_ID = f"{socket.gethostname()}:{os.getpid()}:{uuid.uuid4().hex[:8]}"

_RUNTIME_CACHE: dict[str, Any] = {}
_TWIN_MANAGER: DigitalTwinManager | None = None
_BG_TASK: asyncio.Task | None = None
_LAST_SCHEDULED_NEXT_UTC: str | None = None


def get_twin_manager() -> DigitalTwinManager:
    global _TWIN_MANAGER
    if _TWIN_MANAGER is None:
        _TWIN_MANAGER = DigitalTwinManager(cutoff_km=180.0, n_members=32)
    return _TWIN_MANAGER


def _load_fused_df() -> pd.DataFrame:
    if "fused_df" not in _RUNTIME_CACHE:
        _RUNTIME_CACHE["fused_df"] = pd.read_csv(FUSED_CSV)
    return _RUNTIME_CACHE["fused_df"]


def _load_stgnn_bundle() -> dict[str, Any]:
    if "stgnn_bundle" in _RUNTIME_CACHE:
        return _RUNTIME_CACHE["stgnn_bundle"]
    graph = build_district_graph()
    fs = joblib.load(CKPT_DIR / "feature_scaler.pkl")
    ts = joblib.load(CKPT_DIR / "target_scaler.pkl")
    cqr_offsets = np.load(CKPT_DIR / "cqr_offsets.npy")
    stgnn = STGNNLSTM(
        input_size=len(DYN_FEATURES),
        static_size=graph["static_features"].shape[1],
        hidden_size=96,
        lstm_layers=2,
        num_heads=4,
        num_horizons=len(HORIZONS),
        output_size=len(TARGETS),
        use_spatial_graph=True,
        use_gat=True,
    )
    stgnn.load_state_dict(torch.load(CKPT_DIR / "st_gnn_lstm_best.pth", map_location="cpu", weights_only=True))
    stgnn.eval()
    bundle = {
        "graph": graph,
        "feature_scaler": fs,
        "target_scaler": ts,
        "cqr_offsets": cqr_offsets,
        "stgnn": stgnn,
    }
    _RUNTIME_CACHE["stgnn_bundle"] = bundle
    return bundle


def run_stgnn_quantiles(bundle: dict[str, Any], X_raw_33: np.ndarray) -> np.ndarray:
    """Run trained ST-GNN+LSTM + calibrated CQR bounds on shape `(33, 7, 16)`."""
    n_dist, seq_len, f_dim = X_raw_33.shape
    X_sc = (
        bundle["feature_scaler"]
        .transform(X_raw_33.reshape(-1, f_dim))
        .astype(np.float32)
        .reshape(1, n_dist, seq_len, f_dim)
    )
    s_t = torch.tensor(bundle["graph"]["static_features"], dtype=torch.float32)
    a_t = torch.tensor(bundle["graph"]["adj_norm"], dtype=torch.float32)
    adj_mask = (a_t > 0).float()
    with torch.no_grad():
        q_sc = bundle["stgnn"](torch.tensor(X_sc), s_t, a_t, adj_mask)[0].numpy()  # (33, 4, 7, 3)

    ts = bundle["target_scaler"]
    swapped = np.moveaxis(q_sc, -1, -2)
    inv = ts.inverse_transform(swapped.reshape(-1, len(TARGETS))).reshape(swapped.shape)
    q_raw = np.moveaxis(inv, -2, -1)
    q_cal = apply_conformal_adjustments(
        q_raw, bundle["cqr_offsets"], non_negative_target_indices=[PRECIP_TARGET_IDX, SOIL_TARGET_IDX]
    )
    q_cal[:, :, SOIL_TARGET_IDX, :] = np.clip(q_cal[:, :, SOIL_TARGET_IDX, :], 0.02, 0.70)
    return q_cal


def acquire_db_lock(lock_name: str, holder_id: str, ttl_seconds: int = 180) -> bool:
    """Distributed-safe DB mutex lock using SQLAlchemy row expiry."""
    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()
    exp_iso = (now + timedelta(seconds=ttl_seconds)).isoformat()
    with get_db() as db:
        row = db.get(SchedulerLock, lock_name)
        if row is not None:
            if row.expires_at_utc > now_iso and row.holder_id != holder_id:
                return False
            row.holder_id = holder_id
            row.acquired_at_utc = now_iso
            row.expires_at_utc = exp_iso
        else:
            db.add(
                SchedulerLock(
                    lock_name=lock_name,
                    holder_id=holder_id,
                    acquired_at_utc=now_iso,
                    expires_at_utc=exp_iso,
                )
            )
    return True


def release_db_lock(lock_name: str, holder_id: str) -> None:
    with get_db() as db:
        row = db.get(SchedulerLock, lock_name)
        if row is not None and row.holder_id == holder_id:
            db.delete(row)


def build_aligned_33_window(
    use_live_overlay: bool = True,
    batch_weather: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """
    Construct the `(33, 7, 16)` input feature matrix and scientifically aligned `(33, 7)` observation
    matrix across all 33 Chhattisgarh districts.

    Guarantees:
      - Historical fallback payloads (`fallback_used=True`, `data_type="historical_fallback"`)
        NEVER masquerade as current observations or overwrite current dates.
      - Soil moisture (`X_raw[:, :, 10]` and `obs_latest[:, 6]`) uses persisted ERA5-Land / Open-Meteo
        soil moisture observations (`SoilMoistureObservation`), tracking exact observation date & age.
      - Daily mean temperature (`obs_latest[:, 2]`) uses 24-hour aligned trailing/daily mean from
        `compute_aligned_24h_observation()`, NEVER instantaneous 15:15 point temperature!
    """
    df = _load_fused_df()
    graph = build_district_graph()
    district_ids: list[str] = graph["district_ids"]
    d_map = {did: i for i, did in enumerate(district_ids)}

    sub = df.sort_values(["district_id", "date"]).groupby("district_id").tail(SEQ_LEN)
    X_raw = np.zeros((len(district_ids), SEQ_LEN, len(DYN_FEATURES)), dtype=np.float32)
    hist_tail_dates: list[str] = []
    for did, g in sub.groupby("district_id"):
        if did not in d_map:
            continue
        vals = g[DYN_FEATURES].values.astype(np.float32)
        if len(vals) < SEQ_LEN:
            pad = np.repeat(vals[:1], SEQ_LEN - len(vals), axis=0)
            vals = np.vstack([pad, vals])
        X_raw[d_map[did]] = vals[-SEQ_LEN:]
        hist_tail_dates.append(str(g["date"].iloc[-1]))

    obs_latest = np.full((len(district_ids), len(TARGETS)), np.nan, dtype=np.float32)
    obs_timestamps: list[str | None] = [None] * len(district_ids)
    district_freshness: dict[str, dict[str, Any]] = {}
    soil_ages_days = np.full((len(district_ids),), 999.0, dtype=np.float32)
    soil_map = get_latest_soil_moisture_map()

    today_utc = datetime.now(timezone.utc)
    today_date_str = today_utc.date().isoformat()
    sm_idx_0_7 = DYN_FEATURES.index("soil_moisture_0_to_7cm_mean")
    sm_idx_7_28 = DYN_FEATURES.index("soil_moisture_7_to_28cm_mean") if "soil_moisture_7_to_28cm_mean" in DYN_FEATURES else None

    for did, idx in d_map.items():
        sm_rec = soil_map.get(did)
        if sm_rec is not None:
            X_raw[idx, :, sm_idx_0_7] = float(sm_rec["soil_moisture_0_to_7cm"])
            if sm_idx_7_28 is not None and sm_rec.get("soil_moisture_7_to_28cm") is not None:
                X_raw[idx, :, sm_idx_7_28] = float(sm_rec["soil_moisture_7_to_28cm"])
            try:
                sm_dt = datetime.fromisoformat(str(sm_rec["observed_date"])[:10]).replace(tzinfo=timezone.utc)
                soil_ages_days[idx] = max(0.0, (today_utc - sm_dt).total_seconds() / 86400.0)
            except Exception:
                soil_ages_days[idx] = 999.0

    data_source_label = "Fused Historical Reference Tail (ended 2026-09-13)"
    live_count = 0
    failed_count = 0

    if use_live_overlay:
        weather_map = batch_weather or live_weather_all_33(past_days=7, forecast_days=8, include_hourly=True)
        for did, idx in d_map.items():
            payload = weather_map.get(did)
            if not payload or payload.get("fallback_used") or payload.get("data_type") == "historical_fallback":
                failed_count += 1
                district_freshness[did] = {
                    "source": (payload or {}).get("source", "Unavailable"),
                    "data_type": (payload or {}).get("data_type", "unavailable"),
                    "observed_at": (payload or {}).get("observed_at"),
                    "is_live": False,
                    "is_stale": True,
                    "fallback_used": True,
                }
                continue

            daily = payload.get("daily", {})
            times = daily.get("time", [])
            # Filter completed/current days `<= today` for causal trailing 7-day encoder input!
            obs_date_limit = str(payload.get("observed_at") or today_date_str)[:10]
            valid_indices = [i for i, dt in enumerate(times) if str(dt)[:10] <= obs_date_limit]
            if len(valid_indices) >= SEQ_LEN:
                live_count += 1
                tail_pos = valid_indices[-SEQ_LEN:]
                for k, pos in enumerate(tail_pos):
                    def _d(col: str) -> float | None:
                        arr = daily.get(col, [])
                        return float(arr[pos]) if pos < len(arr) and arr[pos] is not None else None

                    vals_map = {
                        0: _d("temperature_2m_mean"),
                        1: _d("temperature_2m_max"),
                        2: _d("temperature_2m_min"),
                        3: _d("precipitation_sum"),
                        4: _d("relative_humidity_2m_mean"),
                        5: _d("wind_speed_10m_mean"),
                        6: _d("surface_pressure_mean"),
                        7: _d("cloud_cover_mean"),
                        8: _d("shortwave_radiation_sum"),
                        9: _d("et0_fao_evapotranspiration"),
                    }
                    for f_i, val in vals_map.items():
                        if val is not None:
                            X_raw[idx, k, f_i] = val
                    doy = pd.Timestamp(times[pos]).dayofyear
                    X_raw[idx, k, 14] = float(np.sin(2.0 * np.pi * doy / 365.25))
                    X_raw[idx, k, 15] = float(np.cos(2.0 * np.pi * doy / 365.25))

            aligned = compute_aligned_24h_observation(payload)
            if aligned.get("valid"):
                obs_timestamps[idx] = aligned["observed_at"]
                if aligned["tmax"] is not None:
                    obs_latest[idx, 0] = float(aligned["tmax"])
                if aligned["tmin"] is not None:
                    obs_latest[idx, 1] = float(aligned["tmin"])
                if aligned["tmean"] is not None:
                    obs_latest[idx, 2] = float(aligned["tmean"])
                if aligned["rain"] is not None:
                    obs_latest[idx, 3] = float(aligned["rain"])
                if aligned["rh"] is not None:
                    obs_latest[idx, 4] = float(aligned["rh"])
                if aligned["wind"] is not None:
                    obs_latest[idx, 5] = float(aligned["wind"])
                sm_rec = soil_map.get(did)
                if sm_rec is not None:
                    obs_latest[idx, 6] = float(sm_rec["soil_moisture_0_to_7cm"])
                else:
                    obs_latest[idx, 6] = float(X_raw[idx, -1, sm_idx_0_7])

            district_freshness[did] = {
                "source": payload.get("source"),
                "data_type": payload.get("data_type"),
                "observed_at": payload.get("observed_at"),
                "retrieved_at_utc": payload.get("retrieved_at_utc"),
                "is_live": bool(payload.get("is_live", False)),
                "is_stale": bool(payload.get("is_stale", False)),
                "fallback_used": False,
                "alignment_method": aligned.get("alignment_method"),
                "soil_moisture_date": (soil_map.get(did) or {}).get("observed_date"),
                "soil_moisture_source": (soil_map.get(did) or {}).get("provider"),
            }

        if live_count > 0:
            data_source_label = f"Open-Meteo Live Weather Batch ({live_count}/33 districts) + Persistent Soil Moisture"

    return {
        "X_raw_33": X_raw,
        "obs_latest": obs_latest,
        "obs_timestamps": obs_timestamps,
        "soil_ages_days": soil_ages_days,
        "soil_map": soil_map,
        "district_ids": district_ids,
        "data_source": data_source_label,
        "hist_tail_date": max(hist_tail_dates) if hist_tail_dates else "2026-09-13",
        "live_count": live_count,
        "failed_count": failed_count,
        "district_freshness": district_freshness,
    }


def _last_assimilated_timestamps() -> dict[str, str]:
    """Read last assimilated `observed_at` per district from DB to block duplicate cycles."""
    with get_db() as db:
        latest_run = db.scalar(
            select(SyncRun)
            .where(SyncRun.status.in_(["success", "partial"]))
            .order_by(desc(SyncRun.id))
            .limit(1)
        )
        if latest_run is None:
            return {}
        snaps = db.scalars(
            select(DistrictTwinSnapshot).where(DistrictTwinSnapshot.sync_run_id == latest_run.id)
        ).all()
        return {s.district_id: s.observed_at for s in snaps if s.is_live}


def execute_sync_cycle(
    trigger: str = "manual",
    *,
    force_refresh: bool = False,
    refresh_soil: bool = True,
) -> dict[str, Any]:
    """
    Execute a full persistent Digital Twin synchronization cycle:
      1. Acquire multi-worker distributed DB lock
      2. Fetch 33-district batch live weather
      3. Refresh soil moisture (Open-Meteo NWP layer + periodic ERA5-Land)
      4. Validate & align 24h observations (`validate_and_mask_enkf_observations`)
      5. Run ST-GNN+LSTM background prior + Localized EnKF assimilation
      6. Persist SyncRun & 33 DistrictTwinSnapshots
      7. Persist 1/3/5/7d forecasts & run realized 24h forecast verification
    """
    init_db_schema()
    if not acquire_db_lock("sync_cycle_lock", HOLDER_ID, ttl_seconds=180):
        return {
            "status": "skipped_locked",
            "message": "Another worker or request is currently executing synchronization.",
        }

    t0 = time.perf_counter()
    started_utc = datetime.now(timezone.utc).isoformat()
    with get_db() as db:
        run_row = SyncRun(
            started_at_utc=started_utc,
            status="running",
            trigger=trigger,
            worker_pid=os.getpid(),
        )
        db.add(run_row)
        db.flush()
        sync_run_id = run_row.id

    try:
        batch = live_weather_all_33(
            past_days=14,
            forecast_days=8,
            include_hourly=True,
            force_refresh=force_refresh,
        )
        if refresh_soil:
            store_nwp_soil_analysis_from_batch(batch)
            refresh_era5_land_soil_moisture(lookback_days=12, force=False)

        win = build_aligned_33_window(use_live_overlay=True, batch_weather=batch)
        district_ids = win["district_ids"]
        X_raw_33 = win["X_raw_33"]
        obs_latest = win["obs_latest"]

        bundle = _load_stgnn_bundle()
        X_bg_win = X_raw_33.copy()
        X_bg_win[:, 1:, :] = X_raw_33[:, :-1, :]
        q_prior = run_stgnn_quantiles(bundle, X_bg_win)
        pred_state = q_prior[:, 0, :, 1]
        pred_spread = np.maximum(0.05, (q_prior[:, 0, :, 2] - q_prior[:, 0, :, 0]) / 2.563)

        validation = validate_and_mask_enkf_observations(
            obs_matrix=obs_latest,
            prior_mean=pred_state,
            prior_spread=pred_spread,
            obs_timestamps=win["obs_timestamps"],
            last_assimilated_timestamps=None if trigger == "manual" else _last_assimilated_timestamps(),
            soil_ages_days=win["soil_ages_days"],
            max_soil_age_days=12.0,
        )

        mgr = get_twin_manager()
        snapshot = mgr.step_assimilate(
            predicted_state=pred_state,
            predicted_spread=pred_spread,
            observed_state=validation["cleaned_obs"],
            obs_mask=validation["obs_mask"],
            timestamp_utc=started_utc,
        )
        snapshot["validation_summary"] = validation["summary"]
        snapshot["data_source"] = win["data_source"]

        # Persist 33 DistrictTwinSnapshots and compute revised assimilated multi-horizon forecasts
        X_revised = X_raw_33.copy()
        ana_state = snapshot["_raw_analysis"]
        target_to_feat = [DYN_FEATURES.index(t) for t in TARGETS]
        for j_t, f_idx in enumerate(target_to_feat):
            X_revised[:, -1, f_idx] = ana_state[:, j_t]
        q_revised = run_stgnn_quantiles(bundle, X_revised)

        sm_dates = [
            (win["soil_map"].get(did) or {}).get("observed_date")
            for did in district_ids
        ]
        latest_sm_date = max((d for d in sm_dates if d), default=None)

        today_ist = datetime.now(timezone(timedelta(hours=5, minutes=30))).date()
        idx_tmax = TARGETS.index("temperature_2m_max")
        idx_tmin = TARGETS.index("temperature_2m_min")
        idx_tmean = TARGETS.index("temperature_2m_mean")
        idx_rain = PRECIP_TARGET_IDX

        with get_db() as db:
            for i, d_item in enumerate(snapshot["districts"]):
                did = d_item["district_id"]
                dfresh = win["district_freshness"].get(did, {})
                db.add(
                    DistrictTwinSnapshot(
                        sync_run_id=sync_run_id,
                        district_id=did,
                        observed_at=str(dfresh.get("observed_at") or win["hist_tail_date"]),
                        sync_timestamp_utc=snapshot["sync_timestamp_utc"],
                        data_source=str(dfresh.get("source") or win["data_source"]),
                        data_type=str(dfresh.get("data_type") or "unavailable"),
                        is_live=bool(dfresh.get("is_live", False)),
                        is_stale=bool(dfresh.get("is_stale", True)),
                        fallback_used=bool(dfresh.get("fallback_used", True)),
                        soil_moisture_date=dfresh.get("soil_moisture_date"),
                        soil_moisture_source=dfresh.get("soil_moisture_source"),
                        predicted_state_json=json.dumps(d_item["predicted_state"]),
                        observed_state_json=json.dumps(d_item["observed_state"]),
                        updated_state_json=json.dumps(d_item["updated_state"]),
                        state_correction_json=json.dumps(d_item["state_correction"]),
                        posterior_std_json=json.dumps(d_item["posterior_std"]),
                        innovation_diagnostics_json=json.dumps(validation["summary"]),
                    )
                )

        # Save multi-horizon forecasts for realized verification loop
        for i, did in enumerate(district_ids):
            h_list = []
            for h_i, h_d in enumerate(HORIZONS):
                h_list.append({
                    "horizon_days": h_d,
                    "target_date": (today_ist + timedelta(days=h_d)).isoformat(),
                    "tmax_c": float(q_revised[i, h_i, idx_tmax, 1]),
                    "tmin_c": float(q_revised[i, h_i, idx_tmin, 1]),
                    "tmean_c": float(q_revised[i, h_i, idx_tmean, 1]),
                    "rainfall_mm": float(q_revised[i, h_i, idx_rain, 1]),
                    "uncertainty": {
                        "tmax": {
                            "p10": float(q_revised[i, h_i, idx_tmax, 0]),
                            "p50": float(q_revised[i, h_i, idx_tmax, 1]),
                            "p90": float(q_revised[i, h_i, idx_tmax, 2]),
                        },
                        "rainfall": {
                            "p10": float(q_revised[i, h_i, idx_rain, 0]),
                            "p50": float(q_revised[i, h_i, idx_rain, 1]),
                            "p90": float(q_revised[i, h_i, idx_rain, 2]),
                        },
                    },
                })
            save_forecasts_to_db(did, h_list, created_at_utc=started_utc)

        verif_res = verify_due_forecasts(batch_weather=batch)

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        run_status = "success" if win["failed_count"] == 0 else ("partial" if win["live_count"] > 0 else "failed")

        with get_db() as db:
            row = db.get(SyncRun, sync_run_id)
            if row is not None:
                row.finished_at_utc = datetime.now(timezone.utc).isoformat()
                row.status = run_status
                row.districts_updated = win["live_count"]
                row.districts_failed = win["failed_count"]
                row.variables_updated_json = json.dumps(STATE_VARS)
                row.provider_latency_ms = latency_ms
                row.background_temp_rmse_c = snapshot["diagnostics"]["background_temp_rmse_c"]
                row.analysis_temp_rmse_c = snapshot["diagnostics"]["analysis_temp_rmse_c"]
                row.background_rain_rmse_mm = snapshot["diagnostics"]["background_rain_rmse_mm"]
                row.analysis_rain_rmse_mm = snapshot["diagnostics"]["analysis_rain_rmse_mm"]
                row.soil_moisture_observed_date = latest_sm_date
                row.error_summary = None if win["failed_count"] == 0 else f"{win['failed_count']} districts returned fallback/unavailable."

        raipur_idx = district_ids.index("raipur")
        revised_raipur = [
            {
                "horizon_days": h_d,
                "tmax_p50_c": round(float(q_revised[raipur_idx, h_i, idx_tmax, 1]), 2),
                "rain_p50_mm": round(float(q_revised[raipur_idx, h_i, idx_rain, 1]), 2),
            }
            for h_i, h_d in enumerate(HORIZONS)
        ]

        out = {k: v for k, v in snapshot.items() if k != "_raw_analysis"}
        out["sync_run_id"] = sync_run_id
        out["sync_status"] = run_status
        out["trigger"] = trigger
        out["districts_updated"] = win["live_count"]
        out["districts_failed"] = win["failed_count"]
        out["soil_moisture_observed_date"] = latest_sm_date
        out["forecast_verification_cycle"] = verif_res
        out["sync_history"] = get_persistent_twin_history(limit=30)
        out["revised_forecast_sample_raipur"] = revised_raipur
        return out

    except Exception as exc:
        logger.exception("Digital Twin sync cycle failed: %s", exc)
        with get_db() as db:
            row = db.get(SyncRun, sync_run_id)
            if row is not None:
                row.finished_at_utc = datetime.now(timezone.utc).isoformat()
                row.status = "failed"
                row.error_summary = str(exc)
        raise
    finally:
        release_db_lock("sync_cycle_lock", HOLDER_ID)


def get_persistent_twin_history(limit: int = 30) -> list[dict[str, Any]]:
    init_db_schema()
    with get_db() as db:
        rows = db.scalars(
            select(SyncRun).order_by(desc(SyncRun.id)).limit(limit)
        ).all()
    history = []
    for r in reversed(rows):
        history.append({
            "sync_run_id": r.id,
            "sync_timestamp_utc": r.finished_at_utc or r.started_at_utc,
            "started_at_utc": r.started_at_utc,
            "status": r.status,
            "trigger": r.trigger,
            "districts_updated": r.districts_updated,
            "districts_failed": r.districts_failed,
            "provider_latency_ms": r.provider_latency_ms,
            "bg_temp_rmse_c": r.background_temp_rmse_c,
            "ana_temp_rmse_c": r.analysis_temp_rmse_c,
            "bg_rain_rmse_mm": r.background_rain_rmse_mm,
            "ana_rain_rmse_mm": r.analysis_rain_rmse_mm,
            "soil_moisture_observed_date": r.soil_moisture_observed_date,
            "error_summary": r.error_summary,
        })
    return history


def load_persisted_twin_state() -> dict[str, Any] | None:
    """Reconstruct latest persisted Digital Twin state across restarts from SQLite."""
    init_db_schema()
    with get_db() as db:
        latest_run = db.scalar(
            select(SyncRun)
            .where(SyncRun.status.in_(["success", "partial"]))
            .order_by(desc(SyncRun.id))
            .limit(1)
        )
        if latest_run is None:
            return None
        snaps = list(
            db.scalars(
                select(DistrictTwinSnapshot).where(DistrictTwinSnapshot.sync_run_id == latest_run.id)
            ).all()
        )
    if not snaps:
        return None

    districts_payload = []
    val_summary = None
    for s in snaps:
        meta = BY_ID.get(s.district_id, {})
        if val_summary is None and s.innovation_diagnostics_json:
            val_summary = json.loads(s.innovation_diagnostics_json)
        districts_payload.append({
            "district_id": s.district_id,
            "district_name": meta.get("name", s.district_id),
            "lat": meta.get("lat"),
            "lon": meta.get("lon"),
            "observed_at": s.observed_at,
            "data_source": s.data_source,
            "data_type": s.data_type,
            "is_live": s.is_live,
            "is_stale": s.is_stale,
            "soil_moisture_date": s.soil_moisture_date,
            "soil_moisture_source": s.soil_moisture_source,
            "predicted_state": json.loads(s.predicted_state_json),
            "observed_state": json.loads(s.observed_state_json),
            "updated_state": json.loads(s.updated_state_json),
            "state_correction": json.loads(s.state_correction_json),
            "posterior_std": json.loads(s.posterior_std_json),
        })

    return {
        "sync_run_id": latest_run.id,
        "sync_timestamp_utc": latest_run.finished_at_utc or latest_run.started_at_utc,
        "sync_status": latest_run.status,
        "trigger": latest_run.trigger,
        "districts_updated": latest_run.districts_updated,
        "districts_failed": latest_run.districts_failed,
        "soil_moisture_observed_date": latest_run.soil_moisture_observed_date,
        "assimilation_method": "Localized Stochastic EnKF (M=32, Gaspari-Cohn L=180 km, 24h-Aligned Validator)",
        "state_variables": STATE_VARS,
        "data_source": f"Persisted Sync Run #{latest_run.id} ({latest_run.districts_updated}/33 live)",
        "diagnostics": {
            "background_temp_rmse_c": latest_run.background_temp_rmse_c,
            "analysis_temp_rmse_c": latest_run.analysis_temp_rmse_c,
            "background_rain_rmse_mm": latest_run.background_rain_rmse_mm,
            "analysis_rain_rmse_mm": latest_run.analysis_rain_rmse_mm,
        },
        "validation_summary": val_summary,
        "districts": districts_payload,
        "sync_history": get_persistent_twin_history(limit=30),
    }


def get_sync_status() -> dict[str, Any]:
    init_db_schema()
    with get_db() as db:
        last_any = db.scalar(select(SyncRun).order_by(desc(SyncRun.id)).limit(1))
        last_ok = db.scalar(
            select(SyncRun).where(SyncRun.status.in_(["success", "partial"])).order_by(desc(SyncRun.id)).limit(1)
        )
        total_runs = len(db.scalars(select(SyncRun.id)).all())

    return {
        "scheduler_enabled": ENABLE_BACKGROUND_SYNC,
        "sync_interval_minutes": DEFAULT_SYNC_INTERVAL_MINUTES,
        "worker_pid": os.getpid(),
        "background_task_active": _BG_TASK is not None and not _BG_TASK.done(),
        "next_scheduled_sync_utc": _LAST_SCHEDULED_NEXT_UTC,
        "total_sync_runs": total_runs,
        "last_successful_sync": {
            "sync_run_id": last_ok.id,
            "timestamp_utc": last_ok.finished_at_utc or last_ok.started_at_utc,
            "status": last_ok.status,
            "trigger": last_ok.trigger,
            "districts_updated": last_ok.districts_updated,
            "districts_failed": last_ok.districts_failed,
            "latency_ms": last_ok.provider_latency_ms,
            "soil_moisture_observed_date": last_ok.soil_moisture_observed_date,
        } if last_ok else None,
        "last_run": {
            "sync_run_id": last_any.id,
            "timestamp_utc": last_any.finished_at_utc or last_any.started_at_utc,
            "status": last_any.status,
            "trigger": last_any.trigger,
            "error_summary": last_any.error_summary,
        } if last_any else None,
    }


def get_provider_health_summary(limit: int = 30) -> dict[str, Any]:
    init_db_schema()
    with get_db() as db:
        rows = list(db.scalars(select(ProviderHealthEvent).order_by(desc(ProviderHealthEvent.id)).limit(limit)).all())
    latest_by_provider: dict[str, dict[str, Any]] = {}
    recent = []
    for r in rows:
        item = {
            "provider_name": r.provider_name,
            "checked_at_utc": r.checked_at_utc,
            "status": r.status,
            "latency_ms": r.latency_ms,
            "http_status": r.http_status,
            "sample_observed_at": r.sample_observed_at,
            "error_message": r.error_message,
        }
        recent.append(item)
        if r.provider_name not in latest_by_provider:
            latest_by_provider[r.provider_name] = item
    return {
        "providers": latest_by_provider,
        "recent_events": recent,
    }


async def _scheduler_loop() -> None:
    global _LAST_SCHEDULED_NEXT_UTC
    interval_sec = DEFAULT_SYNC_INTERVAL_MINUTES * 60
    # Startup catch-up if no recent sync within interval
    try:
        st = await asyncio.to_thread(get_sync_status)
        need_startup = True
        last_ok = st.get("last_successful_sync")
        if last_ok and last_ok.get("timestamp_utc"):
            dt = datetime.fromisoformat(str(last_ok["timestamp_utc"]).replace("Z", "+00:00"))
            age_sec = (datetime.now(timezone.utc) - dt).total_seconds()
            if age_sec < interval_sec * 0.8:
                need_startup = False
        if need_startup:
            await asyncio.to_thread(execute_sync_cycle, trigger="startup", force_refresh=False, refresh_soil=True)
    except Exception as exc:
        logger.warning("Startup background sync skipped/failed: %s", exc)

    while True:
        next_dt = datetime.now(timezone.utc) + timedelta(seconds=interval_sec)
        _LAST_SCHEDULED_NEXT_UTC = next_dt.isoformat()
        await asyncio.sleep(interval_sec)
        try:
            # Periodic leader lock across multi-worker processes
            if await asyncio.to_thread(acquire_db_lock, "scheduler_leader_lock", HOLDER_ID, max(60, interval_sec - 30)):
                await asyncio.to_thread(execute_sync_cycle, trigger="scheduled", force_refresh=True, refresh_soil=True)
        except Exception as exc:
            logger.warning("Scheduled sync error: %s", exc)


async def start_background_scheduler() -> None:
    global _BG_TASK
    init_db_schema()
    if not ENABLE_BACKGROUND_SYNC:
        logger.info("Background Digital Twin scheduler disabled via ENABLE_BACKGROUND_SYNC.")
        return
    if _BG_TASK is None or _BG_TASK.done():
        _BG_TASK = asyncio.create_task(_scheduler_loop())
        logger.info("Started autonomous Digital Twin scheduler (interval=%dm).", DEFAULT_SYNC_INTERVAL_MINUTES)


async def stop_background_scheduler() -> None:
    global _BG_TASK
    if _BG_TASK is not None and not _BG_TASK.done():
        _BG_TASK.cancel()
        try:
            await _BG_TASK
        except asyncio.CancelledError:
            pass
    _BG_TASK = None
    release_db_lock("scheduler_leader_lock", HOLDER_ID)
    release_db_lock("sync_cycle_lock", HOLDER_ID)
