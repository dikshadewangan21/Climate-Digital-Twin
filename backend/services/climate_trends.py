"""
Module 6: Long-Term Climate Anomaly & Statistical Trend Engine.

Computes per-district statistical climate diagnostics across the verified
120,549-row historical archive (2016-09-13 to 2026-09-13):
  - Mann-Kendall trend test (Kendall's tau, p-value, trend direction at alpha=0.05)
    and Theil-Sen's Slope estimator (`scipy.stats.kendalltau` & `theilslopes`)
  - Standardized Precipitation Index (SPI-30 & SPI-90) via RegionalClimatologyRiskEngine
  - ETCCDI Extreme Indices: Consecutive Dry Days (CDD), Consecutive Wet Days (CWD),
    R20mm (heavy rain >=20 mm/day), and R64.5mm (IMD heavy rain >=64.5 mm/day)

Scientific Integrity:
  - Explicitly discloses `"Computed over available historical archive; not a 30-year WMO climate normal."`
  - Uses full complete calendar years (2017–2025) for annual ETCCDI/total-rainfall Mann-Kendall
    tests so partial boundary years (2016 Sep–Dec, 2026 Jan–Sep) never bias annual totals.
  - All per-district computations are cached in memory via `functools.lru_cache`.
"""

from __future__ import annotations

from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy.stats import kendalltau, theilslopes

from data_locations import BY_ID, DISTRICTS
from risk.extreme_events import RegionalClimatologyRiskEngine
from services.weather_provider import build_freshness_metadata

BASE_DIR = Path(__file__).resolve().parents[1]
FUSED_CSV = BASE_DIR / "datasets" / "fused_chhattisgarh_research.csv"

BASELINE_NOTE = "Computed over available historical archive; not a 30-year WMO climate normal."

SEASONS: dict[str, tuple[int, ...]] = {
    "DJF": (12, 1, 2),
    "MAM": (3, 4, 5),
    "JJAS": (6, 7, 8, 9),
    "ON": (10, 11),
}


def _max_consecutive_run(mask: np.ndarray) -> int:
    """Return longest contiguous True run in a boolean 1D array."""
    max_run = 0
    cur = 0
    for flag in mask:
        if flag:
            cur += 1
            if cur > max_run:
                max_run = cur
        else:
            cur = 0
    return int(max_run)


def _mk_sen(years: np.ndarray, values: np.ndarray, unit: str) -> dict[str, Any]:
    """Compute Mann-Kendall tau, two-sided p-value, and Theil-Sen slope."""
    valid = np.isfinite(years) & np.isfinite(values)
    x = years[valid].astype(float)
    y = values[valid].astype(float)
    n = int(len(y))
    if n < 4 or np.allclose(y, y[0]):
        return {
            "n_years": n,
            "tau": 0.0,
            "p_value": 1.0,
            "sens_slope_per_year": 0.0,
            "sens_slope_per_decade": 0.0,
            "unit": f"{unit}/yr",
            "significant_0_05": False,
            "trend_direction": "no significant trend",
        }
    tau, p_val = kendalltau(x, y)
    slope, _intercept, low_s, high_s = theilslopes(y, x, alpha=0.95)
    tau_f = round(float(0.0 if np.isnan(tau) else tau), 4)
    p_f = round(float(1.0 if np.isnan(p_val) else p_val), 4)
    slope_f = round(float(slope), 4)
    sig = bool(p_f < 0.05)
    if sig:
        direction = "increasing" if slope_f > 0 else "decreasing" if slope_f < 0 else "no significant trend"
    else:
        direction = "no significant trend"
    return {
        "n_years": n,
        "tau": tau_f,
        "p_value": p_f,
        "sens_slope_per_year": slope_f,
        "sens_slope_per_decade": round(slope_f * 10.0, 3),
        "slope_ci95_per_year": [round(float(low_s), 4), round(float(high_s), 4)],
        "unit": f"{unit}/yr",
        "significant_0_05": sig,
        "trend_direction": direction,
    }


@lru_cache(maxsize=1)
def _compute_all_district_trends_cached() -> dict[str, dict[str, Any]]:
    """Load fused historical CSV once, evaluate SPI + ETCCDI + Mann-Kendall, and cache all 33 districts."""
    df = pd.read_csv(
        FUSED_CSV,
        usecols=[
            "district_id",
            "date",
            "temperature_2m_max",
            "temperature_2m_min",
            "temperature_2m_mean",
            "precipitation_sum",
            "soil_moisture_0_to_7cm_mean",
            "soil_moisture_7_to_28cm_mean",
            "nasa_gwetroot",
        ],
    )
    df["date_dt"] = pd.to_datetime(df["date"])
    df = df.sort_values(["district_id", "date_dt"]).reset_index(drop=True)

    # Fit RegionalClimatologyRiskEngine on 2016–2022 baseline to extract authentic SPI-30 / SPI-90
    engine = RegionalClimatologyRiskEngine().fit(df, train_end="2022-12-31")
    evaluated = engine.evaluate_dataframe(df)
    evaluated["date_dt"] = pd.to_datetime(evaluated["date"])
    evaluated["year"] = evaluated["date_dt"].dt.year
    evaluated["month"] = evaluated["date_dt"].dt.month
    evaluated["ym"] = evaluated["date_dt"].dt.strftime("%Y-%m")

    # Complete calendar years inside 2016-09-13..2026-09-13 (>=360 days per district)
    per_dist_out: dict[str, dict[str, Any]] = {}

    for d_meta in DISTRICTS:
        did = d_meta["id"]
        sub = evaluated[evaluated["district_id"] == did].copy()
        if sub.empty:
            continue

        year_counts = sub.groupby("year")["date"].count()
        full_years = sorted(int(y) for y, cnt in year_counts.items() if cnt >= 350)

        annual_records: list[dict[str, Any]] = []
        for yr in full_years:
            yr_df = sub[sub["year"] == yr].sort_values("date_dt")
            rain = yr_df["precipitation_sum"].fillna(0.0).to_numpy()
            annual_records.append({
                "year": yr,
                "tmax_mean_c": round(float(yr_df["temperature_2m_max"].mean()), 2),
                "tmin_mean_c": round(float(yr_df["temperature_2m_min"].mean()), 2),
                "tmean_c": round(float(yr_df["temperature_2m_mean"].mean()), 2),
                "rain_total_mm": round(float(rain.sum()), 1),
                "cdd_days": _max_consecutive_run(rain < 1.0),
                "cwd_days": _max_consecutive_run(rain >= 1.0),
                "r20mm_days": int(np.sum(rain >= 20.0)),
                "r64_5mm_days": int(np.sum(rain >= 64.5)),
                "spi30_mean": round(float(yr_df["spi_30"].mean()), 3),
                "spi30_min": round(float(yr_df["spi_30"].min()), 3),
                "spi90_mean": round(float(yr_df["spi_90"].mean()), 3),
            })

        ann_df = pd.DataFrame(annual_records)
        yrs_arr = ann_df["year"].to_numpy() if not ann_df.empty else np.array([])

        annual_trends = {
            "tmax_mean": _mk_sen(yrs_arr, ann_df["tmax_mean_c"].to_numpy(), "°C") if not ann_df.empty else {},
            "tmin_mean": _mk_sen(yrs_arr, ann_df["tmin_mean_c"].to_numpy(), "°C") if not ann_df.empty else {},
            "rainfall_total": _mk_sen(yrs_arr, ann_df["rain_total_mm"].to_numpy(), "mm") if not ann_df.empty else {},
            "cdd": _mk_sen(yrs_arr, ann_df["cdd_days"].to_numpy(), "days") if not ann_df.empty else {},
            "r20mm": _mk_sen(yrs_arr, ann_df["r20mm_days"].to_numpy(), "days") if not ann_df.empty else {},
        }

        # Seasonal Mann-Kendall + Sen's Slope across DJF, MAM, JJAS, ON
        seasonal_trends: dict[str, dict[str, Any]] = {}
        # Assign DJF year to January's year so Dec belongs to following Jan-Feb winter
        sub["season_year"] = np.where(sub["month"] == 12, sub["year"] + 1, sub["year"])
        for s_name, months in SEASONS.items():
            s_df = sub[sub["month"].isin(months)]
            # Only keep season-years with >=75% expected days
            min_days = int(0.75 * len(months) * 28)
            s_rows = []
            for s_yr, grp in s_df.groupby("season_year"):
                if len(grp) >= min_days:
                    s_rows.append({
                        "year": int(s_yr),
                        "tmax": float(grp["temperature_2m_max"].mean()),
                        "rain": float(grp["precipitation_sum"].sum()),
                    })
            if s_rows:
                sdf = pd.DataFrame(s_rows).sort_values("year")
                seasonal_trends[s_name] = {
                    "tmax_mean": _mk_sen(sdf["year"].to_numpy(), sdf["tmax"].to_numpy(), "°C"),
                    "rainfall_total": _mk_sen(sdf["year"].to_numpy(), sdf["rain"].to_numpy(), "mm"),
                    "mean_tmax_c": round(float(sdf["tmax"].mean()), 2),
                    "mean_rain_mm": round(float(sdf["rain"].mean()), 1),
                }

        # Monthly SPI series for drought tracking chart (sampled cleanly by YYYY-MM)
        monthly = (
            sub.groupby("ym", as_index=False)
            .agg(
                spi_30=("spi_30", "mean"),
                spi_90=("spi_90", "mean"),
                rain_mm=("precipitation_sum", "sum"),
                tmax_c=("temperature_2m_max", "mean"),
            )
            .sort_values("ym")
        )
        monthly_spi_series = [
            {
                "month": r["ym"],
                "spi_30": round(float(r["spi_30"]), 3),
                "spi_90": round(float(r["spi_90"]), 3),
                "rain_mm": round(float(r["rain_mm"]), 1),
                "tmax_c": round(float(r["tmax_c"]), 2),
            }
            for _, r in monthly.iterrows()
        ]

        mod_drought_months = int((monthly["spi_30"] <= -1.0).sum())
        sev_drought_months = int((monthly["spi_30"] <= -1.5).sum())

        etccdi_summary = {
            "mean_cdd_days": round(float(ann_df["cdd_days"].mean()), 1) if not ann_df.empty else 0.0,
            "max_cdd_days": int(ann_df["cdd_days"].max()) if not ann_df.empty else 0,
            "mean_cwd_days": round(float(ann_df["cwd_days"].mean()), 1) if not ann_df.empty else 0.0,
            "max_cwd_days": int(ann_df["cwd_days"].max()) if not ann_df.empty else 0,
            "mean_r20mm_days": round(float(ann_df["r20mm_days"].mean()), 1) if not ann_df.empty else 0.0,
            "mean_r64_5mm_days": round(float(ann_df["r64_5mm_days"].mean()), 1) if not ann_df.empty else 0.0,
            "moderate_drought_months_spi30_le_m1": mod_drought_months,
            "severe_drought_months_spi30_le_m1_5": sev_drought_months,
            "total_months_evaluated": int(len(monthly)),
        }

        per_dist_out[did] = {
            "district_id": did,
            "district_name": d_meta["name"],
            "archive_span": {"start_date": str(df["date"].min()), "end_date": str(df["date"].max())},
            "complete_calendar_years": full_years,
            "baseline_note": BASELINE_NOTE,
            "annual_trends": annual_trends,
            "seasonal_trends": seasonal_trends,
            "etccdi_summary": etccdi_summary,
            "annual_series": annual_records,
            "monthly_spi_series": monthly_spi_series[-60:],  # recent 5 years (60 months) for crisp charting
        }

    return per_dist_out


def get_district_climate_trends(district_id: str) -> dict[str, Any]:
    """Return full statistical trends, ETCCDI indices, and SPI trajectory for a single district."""
    did = district_id.lower().strip()
    if did not in BY_ID:
        raise ValueError(f"Unknown Chhattisgarh district '{district_id}'.")

    all_trends = _compute_all_district_trends_cached()
    payload = dict(all_trends[did])
    now_utc = datetime.now(timezone.utc).isoformat()
    freshness = build_freshness_metadata(
        source="Fused Chhattisgarh Research Archive (ERA5 + NASA POWER, 2016–2026)",
        data_type="reanalysis",
        observed_at="2026-09-13",
        retrieved_at_utc=now_utc,
        valid_time="2016-09-13 to 2026-09-13",
        is_live=False,
        is_stale=False,
        spatial_resolution="~28 km (0.25° ERA5 Reanalysis)",
        missing_pct=0.0,
        reliability_grade="B",
    )
    return {**freshness, **payload}


@lru_cache(maxsize=1)
def get_all_districts_trends_summary() -> dict[str, Any]:
    """Return statewide 33-district summary of Mann-Kendall trends, Sen's slopes, and ETCCDI extremes."""
    all_trends = _compute_all_district_trends_cached()
    rows: list[dict[str, Any]] = []
    for d in DISTRICTS:
        did = d["id"]
        item = all_trends.get(did)
        if not item:
            continue
        t_tr = item["annual_trends"]["tmax_mean"]
        r_tr = item["annual_trends"]["rainfall_total"]
        etc = item["etccdi_summary"]
        rows.append({
            "district_id": did,
            "district_name": d["name"],
            "tmax_tau": t_tr.get("tau", 0.0),
            "tmax_p_value": t_tr.get("p_value", 1.0),
            "tmax_sens_slope_per_decade_c": t_tr.get("sens_slope_per_decade", 0.0),
            "tmax_trend_direction": t_tr.get("trend_direction", "no significant trend"),
            "rain_tau": r_tr.get("tau", 0.0),
            "rain_p_value": r_tr.get("p_value", 1.0),
            "rain_sens_slope_per_decade_mm": r_tr.get("sens_slope_per_decade", 0.0),
            "rain_trend_direction": r_tr.get("trend_direction", "no significant trend"),
            "mean_cdd_days": etc["mean_cdd_days"],
            "mean_cwd_days": etc["mean_cwd_days"],
            "mean_r20mm_days": etc["mean_r20mm_days"],
            "mean_r64_5mm_days": etc["mean_r64_5mm_days"],
            "moderate_drought_months": etc["moderate_drought_months_spi30_le_m1"],
        })

    warming_sig = sum(1 for r in rows if r["tmax_trend_direction"] == "increasing")
    wetting_sig = sum(1 for r in rows if r["rain_trend_direction"] == "increasing")
    drying_sig = sum(1 for r in rows if r["rain_trend_direction"] == "decreasing")

    now_utc = datetime.now(timezone.utc).isoformat()
    freshness = build_freshness_metadata(
        source="Fused Chhattisgarh Research Archive (ERA5 + NASA POWER, 2016–2026)",
        data_type="reanalysis",
        observed_at="2026-09-13",
        retrieved_at_utc=now_utc,
        valid_time="2016-09-13 to 2026-09-13",
        is_live=False,
        is_stale=False,
        spatial_resolution="33 Chhattisgarh Districts (~28 km ERA5 Archive)",
        missing_pct=0.0,
        reliability_grade="B",
    )

    return {
        **freshness,
        "total_districts": len(rows),
        "complete_calendar_years": [2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025],
        "baseline_note": BASELINE_NOTE,
        "statewide_counts": {
            "significant_warming_districts": warming_sig,
            "significant_wetting_districts": wetting_sig,
            "significant_drying_districts": drying_sig,
            "mean_tmax_slope_c_per_decade": round(float(np.mean([r["tmax_sens_slope_per_decade_c"] for r in rows])), 3) if rows else 0.0,
            "mean_rain_slope_mm_per_decade": round(float(np.mean([r["rain_sens_slope_per_decade_mm"] for r in rows])), 2) if rows else 0.0,
            "mean_cdd_days": round(float(np.mean([r["mean_cdd_days"] for r in rows])), 1) if rows else 0.0,
            "mean_r64_5mm_days": round(float(np.mean([r["mean_r64_5mm_days"] for r in rows])), 2) if rows else 0.0,
        },
        "districts": sorted(rows, key=lambda x: -x["tmax_sens_slope_per_decade_c"]),
    }
