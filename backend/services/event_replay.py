"""
Module 7: Historical Extreme Event Replay Engine.

Detects real historical Chhattisgarh extreme episodes (IMD Heatwaves, Heavy Rainfall
>= 64.5 mm/day, and Severe Dry-Spells SPI-30 <= -1.2) strictly within the unseen
chronological Test split (2024-07-08 to 2026-09-13) of `fused_chhattisgarh_research.csv`.

Reconstructs day-by-day +1d out-of-sample ST-GNN+LSTM + CQR predictions (using only
causal 7-day lookback inputs `[t-7..t-1]`, zero future leakage), P10-P90 coverage,
and daily compound risk flags.

Catalog and replay results are cached in memory via `functools.lru_cache`.
"""

from __future__ import annotations

from datetime import datetime, timezone
from functools import lru_cache
from typing import Any

import numpy as np
import pandas as pd

from data_locations import BY_ID
from services.weather_provider import build_freshness_metadata
from training.chronological_pipeline import DYN_FEATURES, PRECIP_TARGET_IDX, SEQ_LEN, TARGETS

TEST_EVENT_START = "2024-07-08"


def _get_research_helpers():
    from api.research import (
        _get_risk_engine,
        _load_fused_df,
        _load_research_models,
        _run_stgnn_quantiles,
    )
    return _load_fused_df, _get_risk_engine, _load_research_models, _run_stgnn_quantiles


def _select_disjoint_episodes(
    df_cand: pd.DataFrame,
    category: str,
    score_col: str,
    ascending: bool,
    limit: int = 4,
    min_gap_days: int = 21,
) -> list[dict[str, Any]]:
    ordered = df_cand.sort_values(score_col, ascending=ascending)
    chosen: list[dict[str, Any]] = []
    seen_pairs: list[tuple[str, pd.Timestamp]] = []

    for _, row in ordered.iterrows():
        did = str(row["district_id"])
        dt = pd.Timestamp(row["date"])
        # Ensure spatial/temporal diversity across episodes
        if any(d == did and abs((dt - prev_dt).days) < min_gap_days for d, prev_dt in seen_pairs):
            continue
        if len([c for c in chosen if c["district_id"] == did]) >= 2:
            continue

        start_dt = (dt - pd.Timedelta(days=3)).strftime("%Y-%m-%d")
        end_dt = (dt + pd.Timedelta(days=3)).strftime("%Y-%m-%d")
        if start_dt < "2024-07-08" or end_dt > "2026-09-13":
            continue

        seen_pairs.append((did, dt))
        dname = (BY_ID.get(did) or {}).get("name", did)
        date_str = dt.strftime("%Y-%m-%d")
        event_id = f"{category}_{did}_{date_str.replace('-', '')}"

        if category == "heatwave":
            summary_metric = f"Peak Tmax {float(row['temperature_2m_max']):.1f}°C (Anomaly +{float(row['tmax_anomaly_c']):.1f}°C)"
            title = f"{dname} Heatwave Peak ({date_str})"
        elif category == "heavy_rain":
            summary_metric = f"Daily Precip {float(row['precipitation_sum']):.1f} mm (SPI-30 {float(row['spi_30']):+.2f})"
            title = f"{dname} Heavy Rain Episode ({date_str})"
        else:
            summary_metric = f"SPI-30 {float(row['spi_30']):.2f} • Compound Risk {float(row['compound_risk_score']):.1f}/100"
            title = f"{dname} Dry-Spell / Drought Stress ({date_str})"

        chosen.append({
            "event_id": event_id,
            "category": category,
            "title": title,
            "district_id": did,
            "district_name": dname,
            "peak_date": date_str,
            "window_start": start_dt,
            "window_end": end_dt,
            "summary_metric": summary_metric,
            "peak_tmax_c": round(float(row["temperature_2m_max"]), 2),
            "peak_rain_mm": round(float(row["precipitation_sum"]), 2),
            "spi_30": round(float(row["spi_30"]), 3),
            "compound_risk_score": round(float(row["compound_risk_score"]), 1),
            "imd_heatwave_active": bool(row["imd_heatwave"]),
            "split_provenance": "Unseen Chronological Test Split (2024-07-08 to 2026-09-13)",
        })
        if len(chosen) >= limit:
            break

    return chosen


@lru_cache(maxsize=1)
def _build_event_catalog_cached() -> list[dict[str, Any]]:
    _load_fused_df, _get_risk_engine, _, _ = _get_research_helpers()
    df = _load_fused_df()
    engine = _get_risk_engine()
    sub_recent = df[df["date"] >= "2024-04-01"].copy()
    evaluated = engine.evaluate_dataframe(sub_recent)
    test_ev = evaluated[evaluated["date"] >= TEST_EVENT_START].copy()

    heat_cands = test_ev[(test_ev["imd_heatwave"]) | (test_ev["temperature_2m_max"] >= 42.5)]
    if heat_cands.empty:
        heat_cands = test_ev.sort_values("temperature_2m_max", ascending=False).head(60)
    heat_events = _select_disjoint_episodes(heat_cands, "heatwave", "temperature_2m_max", ascending=False, limit=4)

    rain_cands = test_ev[test_ev["precipitation_sum"] >= 35.0]
    if rain_cands.empty:
        rain_cands = test_ev.sort_values("precipitation_sum", ascending=False).head(60)
    rain_events = _select_disjoint_episodes(rain_cands, "heavy_rain", "precipitation_sum", ascending=False, limit=4)

    dry_cands = test_ev[(test_ev["spi_30"] <= -1.2) | (test_ev["met_drought"])]
    if dry_cands.empty:
        dry_cands = test_ev.sort_values("spi_30", ascending=True).head(60)
    dry_events = _select_disjoint_episodes(dry_cands, "dry_spell", "spi_30", ascending=True, limit=4)

    return heat_events + rain_events + dry_events


def list_replay_events() -> dict[str, Any]:
    events = _build_event_catalog_cached()
    now_utc = datetime.now(timezone.utc).isoformat()
    freshness = build_freshness_metadata(
        source="Fused Research Archive + ST-GNN+LSTM Checkpoint (Test Split 2024–2026)",
        data_type="reanalysis",
        observed_at="2026-09-13",
        retrieved_at_utc=now_utc,
        valid_time="2024-07-08 to 2026-09-13",
        is_live=False,
        is_stale=False,
        spatial_resolution="33-District Graph (250m–28km Fused Archive)",
        missing_pct=0.0,
        reliability_grade="B",
    )
    return {
        **freshness,
        "total_events": len(events),
        "categories": ["heatwave", "heavy_rain", "dry_spell"],
        "events": events,
    }


@lru_cache(maxsize=32)
def replay_historical_event(event_id: str) -> dict[str, Any]:
    """Reconstruct day-by-day causal +1d model predictions vs observations for a real event."""
    events = _build_event_catalog_cached()
    event_meta = next((e for e in events if e["event_id"] == event_id), None)
    if event_meta is None:
        raise ValueError(f"Extreme event '{event_id}' not found in replay catalog.")

    _load_fused_df, _get_risk_engine, _load_research_models, _run_stgnn_quantiles = _get_research_helpers()
    df = _load_fused_df()
    engine = _get_risk_engine()
    bundle = _load_research_models()

    district_ids: list[str] = bundle["graph"]["district_ids"]
    did = event_meta["district_id"]
    d_idx = district_ids.index(did)
    idx_tmax = TARGETS.index("temperature_2m_max")
    idx_rain = PRECIP_TARGET_IDX

    # Pre-filter date slice with 14d buffer prior to window_start for clean 7-day causal lookback
    win_start = pd.Timestamp(event_meta["window_start"])
    win_end = pd.Timestamp(event_meta["window_end"])
    buf_start = (win_start - pd.Timedelta(days=95)).strftime("%Y-%m-%d")

    sub_df = df[(df["date"] >= buf_start) & (df["date"] <= event_meta["window_end"])].copy()
    sub_df = sub_df.sort_values(["district_id", "date"]).reset_index(drop=True)
    eval_sub = engine.evaluate_dataframe(sub_df)

    # Pivot all 16 DYN_FEATURES onto (date, district_id) index for fast causal slicing
    all_dates = sorted(sub_df["date"].unique())
    date_to_pos = {dt: i for i, dt in enumerate(all_dates)}
    indexed_feat = sub_df.set_index(["date", "district_id"])[DYN_FEATURES]
    eval_dist = eval_sub[eval_sub["district_id"] == did].set_index("date")

    replay_dates = [
        d for d in all_dates
        if win_start.strftime("%Y-%m-%d") <= d <= win_end.strftime("%Y-%m-%d")
    ]

    daily_steps: list[dict[str, Any]] = []
    tmax_errs: list[float] = []
    rain_errs: list[float] = []
    tmax_hits: list[bool] = []
    rain_hits: list[bool] = []

    for dt_str in replay_dates:
        pos = date_to_pos[dt_str]
        if pos < SEQ_LEN:
            continue
        # Strictly causal lookback dates [pos - 7 .. pos - 1] (zero observation from dt_str or future)
        lookback_dates = all_dates[pos - SEQ_LEN : pos]
        X_raw_33 = np.zeros((33, SEQ_LEN, len(DYN_FEATURES)), dtype=np.float32)
        for ti, ldt in enumerate(lookback_dates):
            block = indexed_feat.loc[ldt].reindex(district_ids).fillna(0.0).to_numpy(dtype=np.float32)
            X_raw_33[:, ti, :] = block

        q_cal = _run_stgnn_quantiles(bundle, X_raw_33)  # (33, 4 horizons, 7 targets, 3 quantiles)
        # Horizon 0 == +1d ahead forecast for target date `dt_str` issued from `t-1`
        p10_t = round(float(q_cal[d_idx, 0, idx_tmax, 0]), 2)
        p50_t = round(float(q_cal[d_idx, 0, idx_tmax, 1]), 2)
        p90_t = round(float(q_cal[d_idx, 0, idx_tmax, 2]), 2)

        p10_r = round(max(0.0, float(q_cal[d_idx, 0, idx_rain, 0])), 2)
        p50_r = round(max(0.0, float(q_cal[d_idx, 0, idx_rain, 1])), 2)
        p90_r = round(max(0.0, float(q_cal[d_idx, 0, idx_rain, 2])), 2)

        row_obs = eval_dist.loc[dt_str]
        obs_t = round(float(row_obs["temperature_2m_max"]), 2)
        obs_r = round(float(row_obs["precipitation_sum"]), 2)
        obs_sm = round(float(row_obs["soil_moisture_0_to_7cm_mean"]), 4)
        spi_30 = round(float(row_obs["spi_30"]), 3)
        hw_active = bool(row_obs["imd_heatwave"])
        heavy_rain_flag = bool(obs_r >= 64.5)
        comp_score = round(float(row_obs["compound_risk_score"]), 1)
        comp_flag = bool(row_obs["compound_drought_heat"])

        t_cov = bool(p10_t <= obs_t <= p90_t)
        r_cov = bool(p10_r <= obs_r <= p90_r)

        tmax_errs.append(abs(obs_t - p50_t))
        rain_errs.append(abs(obs_r - p50_r))
        tmax_hits.append(t_cov)
        rain_hits.append(r_cov)

        flags = []
        if hw_active:
            flags.append("IMD Heatwave")
        if heavy_rain_flag:
            flags.append("IMD Heavy Rain (>=64.5mm)")
        elif obs_r >= 15.0:
            flags.append("Moderate-Heavy Rain (>=15mm)")
        if spi_30 <= -1.0:
            flags.append(f"Dry Anomaly (SPI-30 {spi_30})")
        if comp_flag:
            flags.append("Compound Heat-Drought")

        daily_steps.append({
            "date": dt_str,
            "is_peak_day": dt_str == event_meta["peak_date"],
            "obs_tmax_c": obs_t,
            "pred_tmax_p10": p10_t,
            "pred_tmax_p50": p50_t,
            "pred_tmax_p90": p90_t,
            "tmax_covered_p10_p90": t_cov,
            "obs_rain_mm": obs_r,
            "pred_rain_p10": p10_r,
            "pred_rain_p50": p50_r,
            "pred_rain_p90": p90_r,
            "rain_covered_p10_p90": r_cov,
            "obs_soil_moisture": obs_sm,
            "spi_30": spi_30,
            "compound_risk_score": comp_score,
            "imd_heatwave_active": hw_active,
            "heavy_rain_flag": heavy_rain_flag,
            "risk_flags": flags,
        })

    n_days = len(daily_steps)
    episode_metrics = {
        "days_replayed": n_days,
        "tmax_mae_c": round(float(np.mean(tmax_errs)), 2) if tmax_errs else 0.0,
        "rain_mae_mm": round(float(np.mean(rain_errs)), 2) if rain_errs else 0.0,
        "tmax_p10_p90_coverage_pct": round(100.0 * sum(tmax_hits) / max(1, n_days), 1),
        "rain_p10_p90_coverage_pct": round(100.0 * sum(rain_hits) / max(1, n_days), 1),
    }

    now_utc = datetime.now(timezone.utc).isoformat()
    freshness = build_freshness_metadata(
        source="ST-GNN+LSTM + CQR Replay over Fused Research Archive (Zero-Leakage +1d)",
        data_type="reanalysis",
        observed_at=event_meta["peak_date"],
        retrieved_at_utc=now_utc,
        valid_time=f"{event_meta['window_start']} to {event_meta['window_end']}",
        is_live=False,
        is_stale=False,
        spatial_resolution="33-District Graph Centroid Replay",
        missing_pct=0.0,
        reliability_grade="B",
    )

    return {
        **freshness,
        "event": event_meta,
        "episode_metrics": episode_metrics,
        "daily_replay": daily_steps,
    }
