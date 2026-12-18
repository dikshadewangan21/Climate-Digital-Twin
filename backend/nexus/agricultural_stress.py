"""
Crop-Stage-Aware Agricultural Climate Stress Module for Chhattisgarh (Phase 2).

Focuses on Kharif paddy (rice) cultivation across all 33 Chhattisgarh districts.

Integrates:
  - Official Kharif Paddy Crop Calendar & 5 Phenological Growth Stages
  - District-level Rainfall Anomalies (SPI-30), Temperature Heat Stress (Tmax >= 35°C / 40°C),
    and Blended Soil-Moisture Anomalies (ERA5-Land 0-28cm) from fused_chhattisgarh_research.csv
  - Genuine MODIS MOD13Q1 2025 NDVI / VCI indicators from modis_ndvi_chhattisgarh.csv
  - Published Reference Agricultural Benchmarks + Explicit Incomplete-Data Registry

Strict Scientific Guardrail:
  - Does NOT invent synthetic district crop yields for unretrieved districts.
  - Does NOT claim crop-yield forecasting without independent observed yield labels.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from data_locations import DISTRICTS
from risk.extreme_events import RegionalClimatologyRiskEngine

BASE_DIR = Path(__file__).resolve().parents[1]
FUSED_CSV = BASE_DIR / "datasets" / "fused_chhattisgarh_research.csv"
MODIS_CSV = BASE_DIR / "datasets" / "modis_ndvi_chhattisgarh.csv"

# Kharif Paddy Crop Calendar for Chhattisgarh with phenological stress weights
# Weights sum to 1.00 across (rain_deficit, soil_moisture_deficit, heat_stress, veg_stress)
PADDY_CROP_CALENDAR: dict[str, dict[str, Any]] = {
    "nursery_transplanting": {
        "label": "Nursery & Transplanting",
        "window": "Jun 15 – Jul 31",
        "doy_start": 166,
        "doy_end": 212,
        "heat_threshold_c": 38.0,
        "weights": {"rain": 0.40, "soil": 0.35, "heat": 0.15, "veg": 0.10},
        "agronomic_rationale": "Monsoon onset delay & topsoil moisture deficit prevent puddling/transplanting.",
    },
    "vegetative": {
        "label": "Vegetative & Tillering",
        "window": "Aug 01 – Sep 15",
        "doy_start": 213,
        "doy_end": 258,
        "heat_threshold_c": 36.0,
        "weights": {"rain": 0.25, "soil": 0.30, "heat": 0.15, "veg": 0.30},
        "agronomic_rationale": "Canopy green-up (MODIS NDVI) & root-zone moisture drive tiller count.",
    },
    "reproductive": {
        "label": "Reproductive (Panicle Initiation)",
        "window": "Sep 16 – Oct 10",
        "doy_start": 259,
        "doy_end": 283,
        "heat_threshold_c": 35.0,
        "weights": {"rain": 0.25, "soil": 0.35, "heat": 0.20, "veg": 0.20},
        "agronomic_rationale": "Booting and panicle initiation are highly vulnerable to mid-season dry spells.",
    },
    "flowering": {
        "label": "Flowering & Anthesis",
        "window": "Oct 11 – Nov 05",
        "doy_start": 284,
        "doy_end": 309,
        "heat_threshold_c": 35.0,
        "weights": {"rain": 0.15, "soil": 0.30, "heat": 0.35, "veg": 0.20},
        "agronomic_rationale": "High daytime temperatures (>=35°C) + soil drying cause spikelet sterility.",
    },
    "grain_filling": {
        "label": "Grain Filling & Maturity",
        "window": "Nov 06 – Dec 15",
        "doy_start": 310,
        "doy_end": 349,
        "heat_threshold_c": 35.0,
        "weights": {"rain": 0.10, "soil": 0.35, "heat": 0.25, "veg": 0.30},
        "agronomic_rationale": "Residual soil moisture & late-season NDVI senescence govern grain weight.",
    },
    "rabi_summer_fallow": {
        "label": "Off-Season / Rabi-Summer Desiccation",
        "window": "Dec 16 – Jun 14",
        "doy_start": 350,
        "doy_end": 165,
        "heat_threshold_c": 40.0,
        "weights": {"rain": 0.20, "soil": 0.40, "heat": 0.25, "veg": 0.15},
        "agronomic_rationale": "Non-Kharif baseline monitoring soil water carryover and summer heat load.",
    },
}

# Verified Published District Benchmarks (Dept. of Agriculture CG / DES Historical Series / Agro-climatic Zone Refs)
# Districts without retrieved DES APY annual portal files are explicitly flagged as Incomplete (Not Invented).
PUBLISHED_PADDY_BENCHMARKS: dict[str, dict[str, Any]] = {
    "janjgir-champa": {
        "reference_area_lakh_ha": 2.45,
        "historical_avg_yield_kg_ha": 1815,
        "zone": "Chhattisgarh Plains",
        "source": "Dept. of Agriculture CG / Regional Agronomic Compendium",
        "status": "published_reference_benchmark",
    },
    "mahasamund": {
        "reference_area_lakh_ha": 2.70,
        "historical_avg_yield_kg_ha": None,
        "zone": "Chhattisgarh Plains",
        "source": "Kharif Administrative Monitoring Report (2.7 lakh ha)",
        "status": "published_reference_benchmark",
    },
    "dhamtari": {
        "reference_area_lakh_ha": 1.90,
        "historical_avg_yield_kg_ha": 1769,
        "zone": "Chhattisgarh Plains (Gangrel Command)",
        "source": "Dept. of Agriculture CG / Mahanadi Command Studies",
        "status": "published_reference_benchmark",
    },
    "durg": {
        "reference_area_lakh_ha": 1.80,
        "historical_avg_yield_kg_ha": None,
        "zone": "Chhattisgarh Plains (Tandula/Pairi Command)",
        "source": "District Kharif Paddy Reporting Statistics",
        "status": "published_reference_benchmark",
    },
    "raigarh": {
        "reference_area_lakh_ha": 2.05,
        "historical_avg_yield_kg_ha": None,
        "zone": "Eastern Plains / Mand-Kelo Valley",
        "source": "District Kharif Paddy Reporting Statistics",
        "status": "published_reference_benchmark",
    },
    "raipur": {
        "reference_area_lakh_ha": 2.15,
        "historical_avg_yield_kg_ha": None,
        "zone": "Chhattisgarh Plains (Mahanadi Canal Command)",
        "source": "Dept. of Agriculture CG (Post-bifurcation estimate note; undivided historical >5.0 lakh ha)",
        "status": "published_partial_reference",
    },
}


def map_doy_to_paddy_stage(doy: int) -> str:
    if 166 <= doy <= 212:
        return "nursery_transplanting"
    if 213 <= doy <= 258:
        return "vegetative"
    if 259 <= doy <= 283:
        return "reproductive"
    if 284 <= doy <= 309:
        return "flowering"
    if 310 <= doy <= 349:
        return "grain_filling"
    return "rabi_summer_fallow"


def _compute_stage_stress_score(
    stage_key: str,
    spi30: float,
    sm_z: float,
    tmax: float,
    tmax_anom: float,
    veg_z: float,
) -> float:
    spec = PADDY_CROP_CALENDAR[stage_key]
    w = spec["weights"]
    thresh = float(spec["heat_threshold_c"])

    s_rain = float(np.clip(-spi30 / 2.0, 0.0, 1.0))
    s_soil = float(np.clip(-sm_z / 2.0, 0.0, 1.0))
    excess_heat = max(0.0, tmax - thresh) / 5.0
    anom_heat = max(0.0, tmax_anom) / 5.0
    s_heat = float(np.clip(0.6 * excess_heat + 0.4 * anom_heat, 0.0, 1.0))
    s_veg = float(np.clip(-veg_z / 2.0, 0.0, 1.0))

    raw = w["rain"] * s_rain + w["soil"] * s_soil + w["heat"] * s_heat + w["veg"] * s_veg
    return round(float(np.clip(raw * 100.0, 0.0, 100.0)), 2)


@lru_cache(maxsize=1)
def compute_agricultural_stress_assessment() -> dict[str, Any]:
    """
    Evaluate crop-stage-aware Kharif paddy climate stress across all 33 Chhattisgarh districts
    using historical multi-source data, 2025 MODIS MOD13Q1 NDVI anomalies, and transparent equations.
    """
    from nexus._shared_risk_cache import get_cached_risk_dataframes
    df_risk, recent = get_cached_risk_dataframes()
    df_risk["doy"] = df_risk["date_dt"].dt.dayofyear
    df_risk["crop_stage"] = df_risk["doy"].map(map_doy_to_paddy_stage)

    # Load verified 2025 MODIS MOD13Q1 NDVI composites per district + statewide 16-day seasonal curve
    modis_by_dist: dict[str, dict[str, Any]] = {}
    modis_seasonal_curve: list[dict[str, Any]] = []
    if MODIS_CSV.exists():
        mdf = pd.read_csv(MODIS_CSV)
        for did, grp in mdf.groupby("district_id"):
            grp_sorted = grp.sort_values("date")
            ndvi_vals = grp_sorted["modis_ndvi"].dropna().values.astype(float)
            if len(ndvi_vals) == 0:
                continue
            nd_min = float(np.min(ndvi_vals))
            nd_max = float(np.max(ndvi_vals))
            nd_mean = float(np.mean(ndvi_vals))
            vci_vals = 100.0 * (ndvi_vals - nd_min) / max(nd_max - nd_min, 1e-4)
            modis_by_dist[str(did)] = {
                "ndvi_mean_2025": round(nd_mean, 4),
                "ndvi_min_2025": round(nd_min, 4),
                "ndvi_max_2025": round(nd_max, 4),
                "vci_mean_2025_pct": round(float(np.mean(vci_vals)), 1),
                "ndvi_anomaly_min": round(float(nd_min - nd_mean), 4),
                "composites_count": int(len(ndvi_vals)),
                "composite_dates": [str(x)[:10] for x in grp_sorted["date"].tolist()],
                "composite_ndvi": [round(float(x), 4) for x in grp_sorted["modis_ndvi"].fillna(nd_mean).tolist()],
            }
        state_curve = mdf.groupby("date")["modis_ndvi"].agg(["mean", "min", "max"]).sort_index()
        for dt_str, r in state_curve.iterrows():
            modis_seasonal_curve.append({
                "date": str(dt_str)[:10],
                "mean_ndvi": round(float(r["mean"]), 4),
                "min_ndvi": round(float(r["min"]), 4),
                "max_ndvi": round(float(r["max"]), 4),
            })

    # Annual full-year district climate trend (2017-2025 complete years)
    df_risk["year"] = df_risk["date_dt"].dt.year
    full_yrs = df_risk[(df_risk["year"] >= 2017) & (df_risk["year"] <= 2025)]
    trends_by_dist: dict[str, dict[str, Any]] = {}
    for did, dgrp in full_yrs.groupby("district_id"):
        ann = dgrp.groupby("year").agg(
            tmax_mean=("temperature_2m_max", "mean"),
            rain_total=("precipitation_sum", "sum"),
            drought_days=("met_drought", "sum"),
        ).sort_index()
        if len(ann) >= 3:
            yrs = ann.index.values.astype(float)
            tmax_slope = float(np.polyfit(yrs, ann["tmax_mean"].values, 1)[0])
            rain_slope = float(np.polyfit(yrs, ann["rain_total"].values, 1)[0])
            trends_by_dist[str(did)] = {
                "years_span": f"{int(yrs.min())}-{int(yrs.max())}",
                "tmax_trend_c_per_decade": round(tmax_slope * 10.0, 2),
                "annual_rain_trend_mm_per_yr": round(rain_slope, 1),
                "mean_annual_drought_days": round(float(ann["drought_days"].mean()), 1),
            }

    # Evaluate on locked 2024-2026 period
    recent = df_risk[df_risk["date_dt"] >= pd.Timestamp("2024-07-08")].copy()
    recent["stage_stress_score"] = [
        _compute_stage_stress_score(st, sp, sm, tm, tma, vz)
        for st, sp, sm, tm, tma, vz in zip(
            recent["crop_stage"],
            recent["spi_30"],
            recent["soil_moisture_z"],
            recent["temperature_2m_max"],
            recent["tmax_anomaly_c"],
            recent["vegetation_z"],
        )
    ]

    # Kharif peak window focus (June 15 - Dec 15) per district + stage-by-stage breakdown
    kharif = recent[recent["crop_stage"] != "rabi_summer_fallow"].copy()

    district_rows: list[dict[str, Any]] = []
    stage_summary_matrix: list[dict[str, Any]] = []

    for dist in DISTRICTS:
        did = dist["id"]
        dk = kharif[kharif["district_id"] == did]
        dr = recent[recent["district_id"] == did]

        stage_scores: dict[str, float] = {}
        for skey in ("nursery_transplanting", "vegetative", "reproductive", "flowering", "grain_filling"):
            sub = dk[dk["crop_stage"] == skey]
            sc = round(float(sub["stage_stress_score"].mean()), 2) if not sub.empty else 0.0
            stage_scores[skey] = sc
            stage_summary_matrix.append({
                "district_id": did,
                "district_name": dist["name"],
                "stage": skey,
                "stage_label": PADDY_CROP_CALENDAR[skey]["label"],
                "mean_stress_score": sc,
                "p90_stress_score": round(float(np.percentile(sub["stage_stress_score"], 90)), 2) if not sub.empty else 0.0,
            })

        kharif_mean_stress = round(float(dk["stage_stress_score"].mean()), 2)
        kharif_p90_stress = round(float(np.percentile(dk["stage_stress_score"], 90)), 2)
        peak_stage = max(stage_scores.items(), key=lambda kv: kv[1])[0]
        benchmark = PUBLISHED_PADDY_BENCHMARKS.get(did)

        district_rows.append({
            "district_id": did,
            "district_name": dist["name"],
            "lat": dist["lat"],
            "lon": dist["lon"],
            "kharif_stress_index": kharif_mean_stress,
            "kharif_p90_stress_index": kharif_p90_stress,
            "annual_ag_drought_freq": round(float(dr["ag_drought"].mean()), 4),
            "kharif_mean_spi30": round(float(dk["spi_30"].mean()), 3),
            "kharif_mean_soil_moisture_z": round(float(dk["soil_moisture_z"].mean()), 3),
            "kharif_mean_tmax_anom_c": round(float(dk["tmax_anomaly_c"].mean()), 2),
            "peak_vulnerable_stage": peak_stage,
            "peak_vulnerable_stage_label": PADDY_CROP_CALENDAR[peak_stage]["label"],
            "stage_scores": stage_scores,
            "modis_2025": modis_by_dist.get(did),
            "climate_trend": trends_by_dist.get(did),
            "published_paddy_reference": benchmark if benchmark else {
                "status": "incomplete_desagri_portal_required",
                "reference_area_lakh_ha": None,
                "historical_avg_yield_kg_ha": None,
            },
            "stress_tier": (
                "Severe" if kharif_mean_stress >= 42.0 else
                "High" if kharif_mean_stress >= 32.0 else
                "Moderate" if kharif_mean_stress >= 22.0 else "Low"
            ),
        })

    # Statewide stage summary
    state_stage_summary = []
    for skey in ("nursery_transplanting", "vegetative", "reproductive", "flowering", "grain_filling"):
        vals = [r["stage_scores"][skey] for r in district_rows]
        state_stage_summary.append({
            "stage": skey,
            "label": PADDY_CROP_CALENDAR[skey]["label"],
            "window": PADDY_CROP_CALENDAR[skey]["window"],
            "state_mean_stress": round(float(np.mean(vals)), 2),
            "state_max_stress": round(float(np.max(vals)), 2),
            "weights": PADDY_CROP_CALENDAR[skey]["weights"],
        })

    return {
        "module": "agricultural_climate_stress",
        "data_type": "periodic_satellite_and_historical",
        "is_live": False,
        "crop_focus": "Kharif Paddy (Rice) — Chhattisgarh State Total ~3.7–3.8 Million Hectares",
        "yield_forecasting_enabled": False,
        "data_freshness": {
            "data_type": "periodic_satellite_and_historical",
            "source": "NASA MODIS MOD13Q1 (2025) + ERA5-Land Soil Moisture / SPI + DES CG Reference Benchmarks",
            "publication_date": "2025 (MODIS 16-day composite archive)",
            "observed_date": "2026-09-13 (climate window)",
            "is_live": False,
            "missing_data_flag": "Yield forecasting disabled: uniform 33-district post-2022 DES APY ground-truth yield labels unavailable.",
        },
        "incomplete_data_disclosure": {
            "des_apy_status": "Published state totals (3.7-3.8 M ha) and reference benchmarks for 6 core districts integrated; complete uniform 33-district post-2022 bifurcation annual DES APY series requires interactive portal authentication/query at data.desagri.gov.in.",
            "synthetic_yield_guardrail": "Zero synthetic crop-yield records generated; crop-yield forecasting is intentionally disabled without ground-truth annual district yield labels.",
        },
        "crop_calendar": PADDY_CROP_CALENDAR,
        "state_stage_summary": state_stage_summary,
        "modis_seasonal_curve": modis_seasonal_curve,
        "districts": sorted(district_rows, key=lambda x: x["kharif_stress_index"], reverse=True),
        "stage_matrix": stage_summary_matrix,
    }
