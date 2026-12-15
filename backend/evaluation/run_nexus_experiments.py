"""
Phase 2 Multi-Sector Nexus Experimental Validation Pipeline (Experiments N1–N5).

Executes five quantitative experiments for the Chhattisgarh Climate–Industry–Agriculture Nexus:
  N1. Industrial Climate Exposure & H-E-S-AC Vulnerability Analysis (16 verified facilities across corridors)
  N2. Crop-Stage-Aware Agricultural Stress vs Uniform-Weight Baseline & MODIS MOD13Q1 Correlation
  N3. Shared Industrial–Agricultural Water Stress Across 6 Hydro-Climatic & Demand Regimes
  N4. Compound Heat–Drought Joint-Tail Dependence & Multi-Sector Noisy-OR vs Additive Ablation
  N5. Adaptation Sensitivity Scenarios & Sector Ablation

Exports CSVs and `nexus_experiments_results.json` to `research/results/`.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from nexus.adaptation_simulator import simulate_adaptation_scenario
from nexus.agricultural_stress import PADDY_CROP_CALENDAR, compute_agricultural_stress_assessment
from nexus.compound_nexus_risk import compute_compound_nexus_risk
from nexus.industrial_vulnerability import compute_industrial_vulnerability
from nexus.water_stress_nexus import compute_shared_water_stress

BASE_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BASE_DIR.parent
RESULTS_DIR = ROOT_DIR / "research" / "results"


def run_all_nexus_experiments() -> dict[str, Any]:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    # N1: Industrial Climate Vulnerability
    ind = compute_industrial_vulnerability()
    df_n1 = pd.DataFrame([
        {
            "facility_id": f["facility_id"],
            "name": f["name"],
            "district_id": f["district_id"],
            "category": f["category"],
            "capacity": f["installed_capacity"],
            "unit": f["capacity_unit"],
            "hazard": f["ipcc_components"]["hazard_score"],
            "exposure": f["ipcc_components"]["exposure_score"],
            "sensitivity": f["ipcc_components"]["sensitivity_score"],
            "adaptive_capacity": f["ipcc_components"]["adaptive_capacity_score"],
            "vulnerability_index": f["vulnerability_index"],
            "tier": f["vulnerability_tier"],
            "tmax_p95_c": f["climate_hazard"]["tmax_p95_c"],
            "hot_days_ge_40c_yr": f["climate_hazard"]["hot_days_ge_40c_per_yr"],
            "heavy_rain_days_yr": f["climate_hazard"]["heavy_rain_days_64_5mm_per_yr"],
        }
        for f in ind["facilities"]
    ])
    df_n1.to_csv(RESULTS_DIR / "nexus_exp1_industrial_vulnerability.csv", index=False)

    # Corridor comparison stats
    corridor_stats = (
        df_n1.groupby("district_id", as_index=False)
        .agg(
            facilities=("facility_id", "count"),
            mean_vulnerability=("vulnerability_index", "mean"),
            max_vulnerability=("vulnerability_index", "max"),
            mean_tmax_p95=("tmax_p95_c", "mean"),
            mean_hot_days_yr=("hot_days_ge_40c_yr", "mean"),
        )
        .round(2)
        .sort_values("mean_vulnerability", ascending=False)
        .to_dict(orient="records")
    )

    # N2: Agricultural Crop-Stage Stress vs Uniform-Weight Baseline & MODIS NDVI Verification
    ag = compute_agricultural_stress_assessment()
    df_n2 = pd.DataFrame([
        {
            "district_id": d["district_id"],
            "district_name": d["district_name"],
            "kharif_stress_index": d["kharif_stress_index"],
            "kharif_p90_stress": d["kharif_p90_stress_index"],
            "ag_drought_freq": d["annual_ag_drought_freq"],
            "nursery": d["stage_scores"]["nursery_transplanting"],
            "vegetative": d["stage_scores"]["vegetative"],
            "reproductive": d["stage_scores"]["reproductive"],
            "flowering": d["stage_scores"]["flowering"],
            "grain_filling": d["stage_scores"]["grain_filling"],
            "peak_stage": d["peak_vulnerable_stage"],
            "modis_ndvi_mean_2025": d["modis_2025"]["ndvi_mean_2025"] if d["modis_2025"] else None,
            "modis_vci_mean_pct": d["modis_2025"]["vci_mean_2025_pct"] if d["modis_2025"] else None,
            "stress_tier": d["stress_tier"],
        }
        for d in ag["districts"]
    ])
    # Equal-weight baseline across the 5 stages vs phenological weighted score variance capture
    stage_vals = df_n2[["nursery", "vegetative", "reproductive", "flowering", "grain_filling"]].values
    stage_max = stage_vals.max(axis=1)
    uniform_mean = stage_vals.mean(axis=1)
    ndvi_valid = df_n2.dropna(subset=["modis_vci_mean_pct"])
    corr_stress_vci = round(float(np.corrcoef(ndvi_valid["kharif_stress_index"], ndvi_valid["modis_vci_mean_pct"])[0, 1]), 4)
    df_n2.to_csv(RESULTS_DIR / "nexus_exp2_agricultural_stress.csv", index=False)

    # N3: Shared Water-Resource Stress (6 Regimes & Basin Summary)
    wat = compute_shared_water_stress()
    df_n3_dist = pd.DataFrame([
        {
            "district_id": d["district_id"],
            "district_name": d["district_name"],
            "basin": d["basin"],
            "sub_basin": d["sub_basin"],
            "thermal_mw": d["verified_thermal_mw"],
            "steel_coal_mtpa": d["verified_steel_coal_mtpa"],
            "normal_stress": d["regimes"]["normal_rainfall"]["water_stress_score"],
            "monsoon_deficit_stress": d["regimes"]["reduced_monsoon_20pct"]["water_stress_score"],
            "high_agri_stress": d["regimes"]["high_agri_demand"]["water_stress_score"],
            "high_ind_stress": d["regimes"]["high_ind_demand"]["water_stress_score"],
            "combined_stress": d["regimes"]["combined_pressure"]["water_stress_score"],
            "efficiency_stress": d["regimes"]["improved_water_efficiency"]["water_stress_score"],
            "efficiency_mitigation_delta": d["efficiency_mitigation_delta"],
            "nexus_hotspot_type": d["nexus_hotspot_type"],
        }
        for d in wat["districts"]
    ])
    df_n3_dist.to_csv(RESULTS_DIR / "nexus_exp3_water_stress_districts.csv", index=False)
    pd.DataFrame(wat["regime_comparison"]).to_csv(RESULTS_DIR / "nexus_exp3_water_regimes.csv", index=False)

    # N4: Probabilistic Compound Risk vs Independence Baseline + Sector Ablation
    cmp_risk = compute_compound_nexus_risk()
    df_n4 = pd.DataFrame(cmp_risk["districts"])
    df_n4.to_csv(RESULTS_DIR / "nexus_exp4_compound_risk.csv", index=False)

    # Compare Sector Ablations on Top-10 Hotspot Districts Mean Score
    top10_ids = set(df_n4.head(10)["district_id"])
    top10 = df_n4[df_n4["district_id"].isin(top10_ids)]
    sector_ablation = [
        {
            "configuration": "1. Climate Hazard Only (Baseline)",
            "state_mean_score": round(float(df_n4["climate_compound_mean"].mean()), 2),
            "corridor_mean_score": round(float(df_n4[df_n4["verified_facilities"] > 0]["climate_compound_mean"].mean()), 2),
            "note": "Ignores industrial water exposure and crop-stage agricultural vulnerability.",
        },
        {
            "configuration": "2. Climate + Agriculture Only",
            "state_mean_score": round(float(100.0 * df_n4["prob_coupled_ag"].mean()), 2),
            "corridor_mean_score": round(float(100.0 * df_n4[df_n4["verified_facilities"] > 0]["prob_coupled_ag"].mean()), 2),
            "note": "Captures Kharif paddy drought/heat vulnerability without industrial competition.",
        },
        {
            "configuration": "3. Climate + Shared Water Nexus Only",
            "state_mean_score": round(float(100.0 * df_n4["prob_coupled_water"].mean()), 2),
            "corridor_mean_score": round(float(100.0 * df_n4[df_n4["verified_facilities"] > 0]["prob_coupled_water"].mean()), 2),
            "note": "Captures basin Demand/Supply tension without direct industrial facility sensitivity.",
        },
        {
            "configuration": "4. Full Multi-Sector Noisy-OR Nexus (Climate + Ind + Ag + Water + Tail Dep.)",
            "state_mean_score": round(float(df_n4["compound_nexus_index"].mean()), 2),
            "corridor_mean_score": round(float(df_n4[df_n4["verified_facilities"] > 0]["compound_nexus_index"].mean()), 2),
            "note": "Joint probabilistic risk isolating dual hotspots (Korba, Raigarh, Durg, Raipur, Janjgir-Champa).",
        },
    ]
    pd.DataFrame(sector_ablation).to_csv(RESULTS_DIR / "nexus_exp4_sector_ablation.csv", index=False)

    # N5: Adaptation Scenarios Sensitivity Sweep
    scenario_configs = [
        ("S1_Moderate_Heat_Drought_No_Adapt", dict(temp_delta_c=1.0, rain_delta_pct=-10.0, soil_moisture_stress_pct=-8.0, irrigation_efficiency_gain_pct=0.0, industrial_recycling_gain_pct=0.0)),
        ("S2_Severe_Compound_No_Adapt", dict(temp_delta_c=2.0, rain_delta_pct=-20.0, soil_moisture_stress_pct=-15.0, irrigation_efficiency_gain_pct=0.0, industrial_recycling_gain_pct=0.0)),
        ("S3_Severe_With_Irrigation_Eff_Only", dict(temp_delta_c=2.0, rain_delta_pct=-20.0, soil_moisture_stress_pct=-15.0, irrigation_efficiency_gain_pct=25.0, industrial_recycling_gain_pct=0.0)),
        ("S4_Severe_With_Industrial_ZLD_Only", dict(temp_delta_c=2.0, rain_delta_pct=-20.0, soil_moisture_stress_pct=-15.0, irrigation_efficiency_gain_pct=0.0, industrial_recycling_gain_pct=30.0)),
        ("S5_Severe_Joint_Agri_Ind_Adaptation", dict(temp_delta_c=2.0, rain_delta_pct=-20.0, soil_moisture_stress_pct=-15.0, irrigation_efficiency_gain_pct=25.0, industrial_recycling_gain_pct=30.0, reservoir_storage_factor=1.05)),
    ]
    scen_rows = []
    for sname, kwargs in scenario_configs:
        sres = simulate_adaptation_scenario(**kwargs)
        ss = sres["statewide_summary"]
        corridor_cmp = round(float(np.mean([c["adapted_compound_risk"] for c in sres["priority_corridors_comparison"]])), 2)
        scen_rows.append({
            "scenario_id": sname,
            **kwargs,
            "state_water_stress": ss["adapted_water_stress"],
            "state_ag_stress": ss["adapted_ag_stress"],
            "state_compound_risk": ss["adapted_compound_risk"],
            "priority_corridor_compound_risk": corridor_cmp,
            "compound_mitigation_vs_unmitigated": ss["compound_risk_mitigation_pts"],
        })
    pd.DataFrame(scen_rows).to_csv(RESULTS_DIR / "nexus_exp5_adaptation_scenarios.csv", index=False)

    nexus_summary = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "exp_n1_industrial": {
            "total_facilities": ind["total_verified_facilities"],
            "mean_vulnerability": round(float(df_n1["vulnerability_index"].mean()), 2),
            "max_vulnerability": round(float(df_n1["vulnerability_index"].max()), 2),
            "corridor_comparison": corridor_stats,
        },
        "exp_n2_agricultural": {
            "state_stage_summary": ag["state_stage_summary"],
            "mean_kharif_stress": round(float(df_n2["kharif_stress_index"].mean()), 2),
            "mean_peak_stage_stress": round(float(stage_max.mean()), 2),
            "uniform_stage_mean": round(float(uniform_mean.mean()), 2),
            "stage_peak_amplification_vs_uniform": round(float(stage_max.mean() - uniform_mean.mean()), 2),
            "corr_kharif_stress_vs_modis_vci": corr_stress_vci,
        },
        "exp_n3_water_stress": {
            "regime_comparison": wat["regime_comparison"],
            "basin_summaries": wat["basin_summaries"],
        },
        "exp_n4_compound_risk": {
            "mean_tail_dependence_lm": round(float(df_n4["tail_dependence_lm"].mean()), 3),
            "max_tail_dependence_lm": round(float(df_n4["tail_dependence_lm"].max()), 3),
            "top5_hotspots": df_n4.head(5)[["district_id", "district_name", "compound_nexus_index", "tail_dependence_lm", "risk_tier"]].to_dict(orient="records"),
            "sector_ablation": sector_ablation,
        },
        "exp_n5_adaptation": scen_rows,
    }

    (RESULTS_DIR / "nexus_experiments_results.json").write_text(
        json.dumps(nexus_summary, indent=2),
        encoding="utf-8",
    )
    return nexus_summary


if __name__ == "__main__":
    res = run_all_nexus_experiments()
    print("Nexus Phase 2 Experiments completed!")
    print("N1 Corridor summary:", res["exp_n1_industrial"]["corridor_comparison"])
    print("N3 Regimes:", pd.DataFrame(res["exp_n3_water_stress"]["regime_comparison"]).to_string(index=False))
    print("N4 Top 5 hotspots:", res["exp_n4_compound_risk"]["top5_hotspots"])
    print("N5 Adaptation:", pd.DataFrame(res["exp_n5_adaptation"]).to_string(index=False))
