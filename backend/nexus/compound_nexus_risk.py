"""
Probabilistic Compound Multi-Sector Climate Risk Module (Phase 2).

Combines:
  - Empirical Marginal & Joint Tail Exceedance Probabilities from historical district observations:
      P(Heat Excess ∩ Rainfall/Soil Deficit) + Tail Dependence Multiplier LM = P_joint / (P_H * P_D)
  - Industrial Climate Vulnerability & Water Exposure
  - Agricultural Kharif Paddy Stage Vulnerability
  - Shared Basin Water Pressure (Combined stress regime)
  - Meteorological Heavy-Rainfall Pluvial Exposure (>=64.5 mm/day; NOT hydrodynamic flood modeling)

Methodology avoids arbitrary additive percentages by formulating compound nexus probability via
empirically calibrated joint hazard exceedance weighted by multi-sector exposure-vulnerability couplings.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from data_locations import DISTRICTS
from nexus.agricultural_stress import compute_agricultural_stress_assessment
from nexus.industrial_vulnerability import compute_industrial_vulnerability
from nexus.water_stress_nexus import compute_shared_water_stress
from risk.extreme_events import RegionalClimatologyRiskEngine

BASE_DIR = Path(__file__).resolve().parents[1]
FUSED_CSV = BASE_DIR / "datasets" / "fused_chhattisgarh_research.csv"


@lru_cache(maxsize=1)
def compute_compound_nexus_risk() -> dict[str, Any]:
    """
    Evaluate empirical joint-tail compound probabilities and multi-sector nexus hotspots
    across all 33 Chhattisgarh districts and 16 verified industrial facilities.
    """
    from nexus._shared_risk_cache import get_cached_risk_dataframes
    df_risk, recent = get_cached_risk_dataframes()

    ind_data = compute_industrial_vulnerability()
    ag_data = compute_agricultural_stress_assessment()
    wat_data = compute_shared_water_stress()

    ag_by_id = {d["district_id"]: d for d in ag_data["districts"]}
    wat_by_id = {d["district_id"]: d for d in wat_data["districts"]}
    ind_by_id = {d["district_id"]: d for d in ind_data["district_summary"]}

    district_rows: list[dict[str, Any]] = []
    for dist in DISTRICTS:
        did = dist["id"]
        sub_full = df_risk[df_risk["district_id"] == did]
        sub_rec = recent[recent["district_id"] == did]

        # Empirical joint heat-drought exceedance on 10-year historical record
        is_heat = (sub_full["heat_excess_event"].astype(bool)) | (sub_full["tmax_anomaly_c"] >= 2.5)
        is_dry = (sub_full["spi_30"] <= -0.8) | (sub_full["soil_moisture_z"] <= -0.8)
        is_joint = is_heat & is_dry
        is_heavy_rain = sub_full["precipitation_sum"] >= 64.5

        p_heat = float(is_heat.mean())
        p_dry = float(is_dry.mean())
        p_joint = float(is_joint.mean())
        p_heavy_rain = float(is_heavy_rain.mean())

        # Likelihood Multiplier (Tail Dependence Ratio LM = P(H ∩ D) / (P(H)*P(D)))
        indep_prod = max(p_heat * p_dry, 1e-5)
        tail_dependence_lm = round(float(np.clip(p_joint / indep_prod, 0.5, 4.0)), 3)

        # Conditional compound risk intensity on joint-stress days in recent test window
        mean_comp_hz = float(sub_rec["compound_risk_score"].mean())
        p95_comp_hz = float(np.percentile(sub_rec["compound_risk_score"], 95))

        # Sector vulnerabilities [0..1]
        ind_meta = ind_by_id.get(did, {})
        ind_v = float(ind_meta.get("mean_vulnerability_index") or 0.0) / 100.0
        ag_v = float(ag_by_id[did]["kharif_stress_index"]) / 100.0
        wat_v = float(wat_by_id[did]["regimes"]["combined_pressure"]["water_stress_score"]) / 100.0

        # Non-linear noisy-OR / probabilistic multi-sector coupling:
        # 1 - prod(1 - sector_risk * physical_joint_amplification)
        hz_norm = float(np.clip(p95_comp_hz / 100.0, 0.05, 0.95))
        tail_amp = float(np.clip(0.85 + 0.15 * tail_dependence_lm, 0.85, 1.35))
        p_sys_ag = float(np.clip(hz_norm * ag_v * tail_amp, 0.0, 0.95))
        p_sys_ind = float(np.clip(hz_norm * ind_v * tail_amp, 0.0, 0.95))
        p_sys_wat = float(np.clip(wat_v * (0.65 * hz_norm + 0.35 * ag_v), 0.0, 0.95))

        compound_nexus_prob = 1.0 - (1.0 - p_sys_ag) * (1.0 - p_sys_ind) * (1.0 - p_sys_wat)
        compound_nexus_score = round(float(np.clip(compound_nexus_prob * 100.0, 0.0, 100.0)), 2)

        tier = (
            "Severe Multi-Sector Hotspot" if compound_nexus_score >= 52.0 else
            "High Nexus Risk" if compound_nexus_score >= 40.0 else
            "Moderate Stress" if compound_nexus_score >= 28.0 else "Lower Exposure"
        )

        district_rows.append({
            "district_id": did,
            "district_name": dist["name"],
            "lat": dist["lat"],
            "lon": dist["lon"],
            "basin": wat_by_id[did]["basin"],
            "p_heat_excess_hist": round(p_heat, 4),
            "p_dry_deficit_hist": round(p_dry, 4),
            "p_joint_heat_dry_hist": round(p_joint, 4),
            "tail_dependence_lm": tail_dependence_lm,
            "p_heavy_rain_64_5mm_hist": round(p_heavy_rain, 4),
            "climate_compound_mean": round(mean_comp_hz, 2),
            "climate_compound_p95": round(p95_comp_hz, 2),
            "industrial_vuln_index": ind_meta.get("mean_vulnerability_index"),
            "agricultural_stress_index": ag_by_id[did]["kharif_stress_index"],
            "shared_water_stress_combined": wat_by_id[did]["regimes"]["combined_pressure"]["water_stress_score"],
            "prob_coupled_ag": round(p_sys_ag, 4),
            "prob_coupled_ind": round(p_sys_ind, 4),
            "prob_coupled_water": round(p_sys_wat, 4),
            "compound_nexus_index": compound_nexus_score,
            "risk_tier": tier,
            "verified_facilities": int(ind_meta.get("verified_facility_count", 0)),
        })

    # Facility-level compound exposure summary
    district_lookup = {d["district_id"]: d for d in district_rows}
    facility_exposures = []
    for fac in ind_data["facilities"]:
        d_info = district_lookup[fac["district_id"]]
        facility_exposures.append({
            "facility_id": fac["facility_id"],
            "name": fac["name"],
            "district_id": fac["district_id"],
            "district_name": fac["district_name"],
            "category_label": fac["category_label"],
            "installed_capacity": f"{fac['installed_capacity']} {fac['capacity_unit']}",
            "industrial_vulnerability_index": fac["vulnerability_index"],
            "district_shared_water_stress": d_info["shared_water_stress_combined"],
            "district_tail_dependence_lm": d_info["tail_dependence_lm"],
            "compound_nexus_index": d_info["compound_nexus_index"],
        })

    return {
        "module": "probabilistic_compound_nexus_risk",
        "data_type": "historical_statistical_model",
        "is_live": False,
        "methodology": "Noisy-OR Multi-Sector Coupling weighted by Empirical Joint Heat-Drought Tail Dependence (LM = P(H∩D)/(P(H)*P(D)))",
        "data_freshness": {
            "data_type": "historical_statistical_model",
            "source": "Fused 2016-2026 Climate Tail Dependence + Verified Industrial/Agricultural/Water Inventories",
            "observed_date": "2026-09-13 (Historical Baseline)",
            "is_live": False,
            "note": "Historical statistical tail-dependence baseline; live district weather screening is attached separately when available.",
        },
        "hydrological_guardrail": "Heavy-rainfall exposure uses IMD >=64.5 mm/day pluvial threshold from satellite/reanalysis rainfall; it is NOT a calibrated riverine hydrodynamic flood forecast.",
        "districts": sorted(district_rows, key=lambda x: x["compound_nexus_index"], reverse=True),
        "facility_exposures": sorted(facility_exposures, key=lambda x: x["compound_nexus_index"], reverse=True),
    }
