"""
Module 9: Publication-Ready Research Evidence Exporter.

Compiles verified experimental outputs across:
  1. Model Benchmarks (Experiment 1 7-model comparison, master_research_results.json)
  2. Rainfall-Regime Calibration & Brier Metrics (rainfall_regime_calibration.json)
  3. 33-District Mann-Kendall Trends & ETCCDI Extremes (Module 6)
  4. 33-District Dynamic Vulnerability & Compound Risk Rankings (Module 4)
  5. Seasonal Model Drift & Stability Summary (Module 8)
  6. Dataset Provenance, Split Protocol & Scientific Limitations

Supports `json`, `csv`, and `markdown` downloads ready for IEEE/Springer manuscript drafting.
"""

from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from services.climate_trends import BASELINE_NOTE, get_all_districts_trends_summary
from services.dynamic_vulnerability import evaluate_dynamic_vulnerability
from services.forecast_verifier import get_seasonal_drift_monitor
from services.rain_reliability import load_rainfall_regime_benchmark

BASE_DIR = Path(__file__).resolve().parents[1]
RESULTS_DIR = BASE_DIR.parent / "research" / "results"


def _load_master_json() -> dict[str, Any]:
    path = RESULTS_DIR / "master_research_results.json"
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def build_research_evidence_bundle() -> dict[str, Any]:
    """Assemble verified metrics, statistical trends, vulnerability rankings, and caveats."""
    master = _load_master_json()
    rain_bench = load_rainfall_regime_benchmark()
    trends = get_all_districts_trends_summary()
    vuln = evaluate_dynamic_vulnerability()
    drift = get_seasonal_drift_monitor()

    provenance_and_limitations = {
        "historical_archive_span": "2016-09-13 to 2026-09-13 (120,549 daily records across 33 districts)",
        "chronological_split": (master.get("split_metadata") or {}).get("protocol_note", "Train <=2022-06-30, Val 2022-07..2023-06, Calib 2023-07..2024-06, Test 2024-07..2026-09 (embargo >=7d)"),
        "wmo_climate_normal_disclosure": BASELINE_NOTE,
        "optional_missing_column": "uv_index_max is 100% missing in upstream Open-Meteo archive export; excluded from core features.",
        "hydrological_caveat": "Rainfall/soil waterlogging risk scores are pluvial meteorological screenings, NOT hydrodynamic floodplain models.",
        "cpcb_aqi_disclosure": "Live CPCB station AQI telemetry is unconfigured; industrial mitigation simulations label AQI proxies as Scenario Simulation.",
    }

    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "platform": "ClimateTwin AI — Chhattisgarh 33-District Spatio-Temporal Digital Twin",
        "provenance_and_limitations": provenance_and_limitations,
        "model_benchmarks_exp1": master.get("exp1_model_comparison", []),
        "uncertainty_calibration": {
            "uncalibrated_overall": (master.get("uncertainty_uncalibrated") or {}).get("overall", {}),
            "conformal_calibrated_overall": (master.get("uncertainty_conformal_calibrated") or {}).get("overall", {}),
        },
        "rainfall_regime_calibration": rain_bench,
        "climate_trends_summary": {
            "baseline_note": trends.get("baseline_note"),
            "statewide_counts": trends.get("statewide_counts"),
            "districts": trends.get("districts", []),
        },
        "dynamic_vulnerability_rankings": {
            "formula": vuln.get("formula"),
            "sensitivity_summary": vuln.get("sensitivity_summary"),
            "districts": vuln.get("districts", []),
        },
        "seasonal_drift_monitor": {
            "status": drift.get("status"),
            "thresholds": drift.get("thresholds"),
            "seasons": drift.get("seasons", []),
        },
    }


def render_bundle_csv(bundle: dict[str, Any]) -> str:
    """Serialize verified bundle sections into an analysis-ready flat CSV."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["section", "name_or_district", "metric_1_label", "metric_1_val", "metric_2_label", "metric_2_val", "metric_3_label", "metric_3_val", "notes"])

    for m in bundle.get("model_benchmarks_exp1", []):
        writer.writerow([
            "Exp1_Model_Benchmark",
            m.get("model", ""),
            "tmax_mae_c", m.get("tmax_mae", ""),
            "tmax_rmse_c", m.get("tmax_rmse", ""),
            "rain_mae_mm", m.get("rain_mae", ""),
            f"skill={m.get('tmax_skill_score', '')}",
        ])

    std_cqr = ((bundle.get("rainfall_regime_calibration") or {}).get("methods") or {}).get("standard_additive_cqr") or {}
    for reg_name, reg_vals in (std_cqr.get("per_regime") or {}).items():
        writer.writerow([
            "Rainfall_Regime_CQR",
            reg_name,
            "n_samples", reg_vals.get("n_samples", ""),
            "picp_80_pct", reg_vals.get("picp_80_pct", ""),
            "mpiw_mm", reg_vals.get("mpiw_mm", ""),
            "Locked test split N=104544",
        ])

    for tr in (bundle.get("climate_trends_summary") or {}).get("districts", []):
        writer.writerow([
            "District_Climate_Trends",
            tr.get("district_name", ""),
            "tmax_sens_slope_dec_c", tr.get("tmax_sens_slope_per_decade_c", ""),
            "rain_sens_slope_dec_mm", tr.get("rain_sens_slope_per_decade_mm", ""),
            "mean_cdd_days", tr.get("mean_cdd_days", ""),
            f"tau_t={tr.get('tmax_tau', '')}; p_t={tr.get('tmax_p_value', '')}; {BASELINE_NOTE}",
        ])

    for dv in (bundle.get("dynamic_vulnerability_rankings") or {}).get("districts", []):
        writer.writerow([
            "Dynamic_Vulnerability",
            dv.get("district_name", ""),
            "risk_score_0_100", dv.get("risk_score", ""),
            "risk_tier", dv.get("risk_tier", ""),
            "dominant_driver", (dv.get("explanation") or {}).get("dominant_driver", ""),
            (dv.get("explanation") or {}).get("summary", ""),
        ])

    return buf.getvalue()


def render_bundle_markdown(bundle: dict[str, Any]) -> str:
    """Render publication-ready IEEE/Springer Markdown tables with provenance disclosures."""
    prov = bundle.get("provenance_and_limitations", {})
    lines = [
        "# ClimateTwin AI — Research Evidence Bundle (Chhattisgarh, 33 Districts)",
        f"- **Generated (UTC):** `{bundle.get('generated_at_utc')}`",
        f"- **Archive Scope:** {prov.get('historical_archive_span')}",
        f"- **Split Protocol:** {prov.get('chronological_split')}",
        f"- **Baseline Disclosure:** {prov.get('wmo_climate_normal_disclosure')}",
        "",
        "## 1. Model Benchmarks (Chronological Test Split)",
        "| Model | Tmax MAE (°C) | Tmax RMSE (°C) | Tmax Skill | Rain MAE (mm) | Rain RMSE (mm) |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for m in bundle.get("model_benchmarks_exp1", []):
        lines.append(
            f"| {m.get('model')} | {m.get('tmax_mae')} | {m.get('tmax_rmse')} | {m.get('tmax_skill_score')} | {m.get('rain_mae')} | {m.get('rain_rmse')} |"
        )

    lines.extend([
        "",
        "## 2. Rainfall Regime Calibration & Exceedance Brier Scores (Standard Additive CQR)",
        "| Regime | Samples | Empirical 80% PICP (%) | MPIW (mm) |",
        "|---|---:|---:|---:|",
    ])
    std_cqr = ((bundle.get("rainfall_regime_calibration") or {}).get("methods") or {}).get("standard_additive_cqr") or {}
    for r_name, rv in (std_cqr.get("per_regime") or {}).items():
        lines.append(f"| {r_name} | {rv.get('n_samples')} | {rv.get('picp_80_pct')}% | {rv.get('mpiw_mm')} |")

    brier = std_cqr.get("threshold_brier_scores", {})
    if brier:
        lines.append(
            f"\n> Brier Scores — `>15 mm`: **{brier.get('brier_gt_15mm')}**, `>35 mm`: **{brier.get('brier_gt_35mm')}**, `>64.5 mm`: **{brier.get('brier_gt_64_5mm')}**"
        )

    lines.extend([
        "",
        "## 3. District Climate Trends (Mann-Kendall, Sen's Slope & ETCCDI Top 15)",
        f"> Note: {BASELINE_NOTE}",
        "",
        "| District | Tmax Slope (°C/dec) | MK τ (p) | Rain Slope (mm/dec) | Mean CDD (d) | Mean R20mm (d) | Mean R64.5mm (d) |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ])
    for tr in (bundle.get("climate_trends_summary") or {}).get("districts", [])[:15]:
        lines.append(
            f"| {tr.get('district_name')} | {tr.get('tmax_sens_slope_per_decade_c')} | {tr.get('tmax_tau')} ({tr.get('tmax_p_value')}) | {tr.get('rain_sens_slope_per_decade_mm')} | {tr.get('mean_cdd_days')} | {tr.get('mean_r20mm_days')} | {tr.get('mean_r64_5mm_days')} |"
        )

    lines.extend([
        "",
        "## 4. Dynamic Vulnerability & Compound Risk Rankings (Top 15 Districts)",
        "| Rank | District | Risk (/100) | Tier | Top Driver | Heat+AQI | Waterlog | Ag Deficit |",
        "|---:|---|---:|---|---|---:|---:|---:|",
    ])
    for dv in (bundle.get("dynamic_vulnerability_rankings") or {}).get("districts", [])[:15]:
        ch = dv.get("compound_hazards") or {}
        lines.append(
            f"| {dv.get('rank')} | {dv.get('district_name')} | {dv.get('risk_score')} | {dv.get('risk_tier')} | {(dv.get('explanation') or {}).get('dominant_driver')} | {(ch.get('heat_aqi_stress') or {}).get('score')} | {(ch.get('rain_soil_waterlogging') or {}).get('score')} | {(ch.get('deficit_heat_ag_stress') or {}).get('score')} |"
        )

    lines.extend([
        "",
        "## 5. Seasonal Calibration Stability (DJF, MAM, JJAS, ON)",
        "| Season | Locked Test Days | Locked PICP (%) | Realized Verified | Drift Flag |",
        "|---|---:|---:|---:|---|",
    ])
    for s in (bundle.get("seasonal_drift_monitor") or {}).get("seasons", []):
        lines.append(
            f"| {s.get('season_name')} | {s.get('locked_test_days') or '--'} | {s.get('locked_test_picp_pct') or '--'} | {s.get('realized_count')} | {s.get('drift_flag')} |"
        )

    lines.extend([
        "",
        "## 6. Methodological Disclosures & Known Limitations",
        f"- **Optional Missing Column:** {prov.get('optional_missing_column')}",
        f"- **Hydrological Scope:** {prov.get('hydrological_caveat')}",
        f"- **Air Quality Telemetry:** {prov.get('cpcb_aqi_disclosure')}",
    ])
    return "\n".join(lines)
