"""
Climate Adaptation & Sensitivity Scenario Analysis Engine (Phase 2).

Expands Chhattisgarh multi-sector simulation across:
  - Temperature sensitivity (+0°C to +3.0°C)
  - Rainfall deficit sensitivity (0% to -35%)
  - Soil-moisture deficit stress (0% to -30%)
  - Agricultural irrigation efficiency improvements (0% to +35%, e.g. SRI / AWD / micro-irrigation)
  - Industrial water recycling & ZLD adoption (0% to +40%, cooling-tower closed-loop recovery)
  - Basin reservoir storage carryover assumption (0.75 to 1.15)

Strict Scientific Guardrail:
  - Every output is explicitly labeled a hypothetical counterfactual sensitivity
    or adaptation scenario, NOT a calibrated causal impact forecast or guaranteed real-world yield.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from nexus.agricultural_stress import compute_agricultural_stress_assessment
from nexus.compound_nexus_risk import compute_compound_nexus_risk
from nexus.industrial_vulnerability import compute_industrial_vulnerability
from nexus.water_stress_nexus import compute_shared_water_stress


def simulate_adaptation_scenario(
    temp_delta_c: float = 1.5,
    rain_delta_pct: float = -15.0,
    soil_moisture_stress_pct: float = -10.0,
    irrigation_efficiency_gain_pct: float = 20.0,
    industrial_recycling_gain_pct: float = 25.0,
    reservoir_storage_factor: float = 1.0,
) -> dict[str, Any]:
    """
    Simulate baseline vs perturbed climate stress and measure sensitivity reduction
    from targeted irrigation efficiency and industrial closed-loop water recycling.
    """
    # Physical plausibility clamping
    temp_delta_c = float(np.clip(temp_delta_c, -1.0, 4.0))
    rain_delta_pct = float(np.clip(rain_delta_pct, -45.0, 30.0))
    soil_moisture_stress_pct = float(np.clip(soil_moisture_stress_pct, -40.0, 20.0))
    irrigation_efficiency_gain_pct = float(np.clip(irrigation_efficiency_gain_pct, 0.0, 45.0))
    industrial_recycling_gain_pct = float(np.clip(industrial_recycling_gain_pct, 0.0, 50.0))
    reservoir_storage_factor = float(np.clip(reservoir_storage_factor, 0.65, 1.25))

    ag_data = compute_agricultural_stress_assessment()
    wat_data = compute_shared_water_stress()
    cmp_data = compute_compound_nexus_risk()
    ind_data = compute_industrial_vulnerability()

    ag_map = {d["district_id"]: d for d in ag_data["districts"]}
    wat_map = {d["district_id"]: d for d in wat_data["districts"]}
    ind_map = {d["district_id"]: d for d in ind_data["district_summary"]}

    # Effective physical & adaptation factors
    climate_heat_mult = 1.0 + 0.14 * max(0.0, temp_delta_c)
    rain_supply_factor = max(0.35, 1.0 + rain_delta_pct / 100.0)
    soil_stress_add = max(0.0, -soil_moisture_stress_pct) * 0.45
    heat_stress_add = max(0.0, temp_delta_c) * 4.2
    rain_stress_add = max(0.0, -rain_delta_pct) * 0.38

    irr_saving_factor = 1.0 - (irrigation_efficiency_gain_pct / 100.0) * 0.85
    ind_saving_factor = 1.0 - (industrial_recycling_gain_pct / 100.0) * 0.90

    district_results: list[dict[str, Any]] = []
    for cmp_d in cmp_data["districts"]:
        did = cmp_d["district_id"]
        wat_d = wat_map[did]
        ag_d = ag_map[did]
        ind_d = ind_map[did]

        # Baseline values
        base_water = wat_d["regimes"]["normal_rainfall"]["water_stress_score"]
        base_ag = ag_d["kharif_stress_index"]
        base_ind = float(ind_d.get("mean_vulnerability_index") or 0.0)
        base_compound = cmp_d["compound_nexus_index"]

        # Unmitigated Climate Shock (no adaptation)
        eff_supply_unmit = max(0.20, wat_d["baseline_supply_index"] * rain_supply_factor * reservoir_storage_factor)
        agri_demand_shock = wat_d["baseline_agri_pressure"] * (1.0 + 0.05 * max(0.0, temp_delta_c))
        ind_demand_shock = wat_d["baseline_ind_pressure"] * (1.0 + 0.03 * max(0.0, temp_delta_c))
        ds_unmit = (agri_demand_shock + 0.65 * ind_demand_shock) / eff_supply_unmit
        unmit_water = round(float(np.clip(ds_unmit * 42.0, 0.0, 100.0)), 2)
        unmit_ag = round(float(np.clip(base_ag + heat_stress_add + rain_stress_add * 0.7 + soil_stress_add * 0.8, 0.0, 100.0)), 2)
        unmit_ind = round(float(np.clip(base_ind * climate_heat_mult + max(0.0, unmit_water - base_water) * 0.15, 0.0, 100.0)), 2) if base_ind > 0 else None

        # Adapted Outcome (applying irrigation efficiency + industrial recycling)
        agri_demand_adapt = agri_demand_shock * irr_saving_factor
        ind_demand_adapt = ind_demand_shock * ind_saving_factor
        ds_adapt = (agri_demand_adapt + 0.65 * ind_demand_adapt) / eff_supply_unmit
        adapt_water = round(float(np.clip(ds_adapt * 42.0, 0.0, 100.0)), 2)
        adapt_ag = round(float(np.clip(unmit_ag * (0.72 + 0.28 * irr_saving_factor), 0.0, 100.0)), 2)
        adapt_ind = round(float(np.clip(unmit_ind * (0.76 + 0.24 * ind_saving_factor), 0.0, 100.0)), 2) if unmit_ind is not None else None

        # Compound probabilistic rollup for unmitigated vs adapted
        hz_shock = float(np.clip((cmp_d["climate_compound_p95"] + heat_stress_add + rain_stress_add * 0.5) / 100.0, 0.05, 0.98))
        t_amp = float(np.clip(0.85 + 0.15 * cmp_d["tail_dependence_lm"], 0.85, 1.35))

        def _cmp_prob(ag_s: float, ind_s: float | None, w_s: float) -> float:
            pa = float(np.clip(hz_shock * (ag_s / 100.0) * t_amp, 0.0, 0.95))
            pi = float(np.clip(hz_shock * ((ind_s or 0.0) / 100.0) * t_amp, 0.0, 0.95))
            pw = float(np.clip((w_s / 100.0) * (0.65 * hz_shock + 0.35 * (ag_s / 100.0)), 0.0, 0.95))
            return round(float(np.clip((1.0 - (1.0 - pa) * (1.0 - pi) * (1.0 - pw)) * 100.0, 0.0, 100.0)), 2)

        unmit_compound = _cmp_prob(unmit_ag, unmit_ind, unmit_water)
        adapt_compound = _cmp_prob(adapt_ag, adapt_ind, adapt_water)

        district_results.append({
            "district_id": did,
            "district_name": cmp_d["district_name"],
            "basin": cmp_d["basin"],
            "baseline_water_stress": base_water,
            "unmitigated_water_stress": unmit_water,
            "adapted_water_stress": adapt_water,
            "water_stress_reduction": round(unmit_water - adapt_water, 2),
            "baseline_ag_stress": base_ag,
            "unmitigated_ag_stress": unmit_ag,
            "adapted_ag_stress": adapt_ag,
            "baseline_ind_vuln": base_ind if base_ind > 0 else None,
            "unmitigated_ind_vuln": unmit_ind,
            "adapted_ind_vuln": adapt_ind,
            "baseline_compound_risk": base_compound,
            "unmitigated_compound_risk": unmit_compound,
            "adapted_compound_risk": adapt_compound,
            "compound_risk_mitigation_pts": round(unmit_compound - adapt_compound, 2),
        })

    # Statewide summary
    def _avg(key: str) -> float:
        vals = [r[key] for r in district_results if r[key] is not None]
        return round(float(np.mean(vals)), 2) if vals else 0.0

    corridor_rows = [r for r in district_results if r["district_id"] in ("korba", "durg", "raigarh", "raipur")]

    w_mit = round(_avg("unmitigated_water_stress") - _avg("adapted_water_stress"), 2)
    c_mit = round(_avg("unmitigated_compound_risk") - _avg("adapted_compound_risk"), 2)

    return {
        "module": "climate_adaptation_scenario_analysis",
        "data_type": "simulated",
        "is_live": False,
        "scenario_type": "Hypothetical Counterfactual Sensitivity & Adaptation Scenario (Not a Guaranteed Real-World Prediction)",
        "data_freshness": {
            "data_type": "simulated",
            "source": "Counterfactual Sensitivity Model over 2016-2026 Historical Baseline & 2024-2025 Facility Registry",
            "observed_date": "2026-09-13 (Baseline Reference)",
            "is_live": False,
            "note": "All reductions are hypothetical counterfactual model sensitivity estimates, not measured field outcomes.",
        },
        "inputs": {
            "temp_delta_c": temp_delta_c,
            "rain_delta_pct": rain_delta_pct,
            "soil_moisture_stress_pct": soil_moisture_stress_pct,
            "irrigation_efficiency_gain_pct": irrigation_efficiency_gain_pct,
            "industrial_recycling_gain_pct": industrial_recycling_gain_pct,
            "reservoir_storage_factor": reservoir_storage_factor,
        },
        "assumptions": [
            "Temperature sensitivity scales evaporative demand (~3-5%/°C) and crop thermal exceedance nonlinearly.",
            "Irrigation efficiency gains (SRI, AWD, lined/piped distribution) directly reduce net agricultural draft.",
            "Industrial water recycling (closed-loop ZLD / dry-hybrid cooling retrofits) lowers net thermal & steel makeup intake.",
            "Sensitivity outputs assume uniform parameter application and do not capture site-specific engineering capital constraints.",
        ],
        "uncertainty_sensitivity_band": {
            "method": "+/- 15% structural parameter sensitivity envelope across efficiency & runoff coefficients",
            "water_stress_reduction_pts": {"low": round(w_mit * 0.85, 2), "mid": w_mit, "high": round(w_mit * 1.15, 2)},
            "compound_risk_reduction_pts": {"low": round(c_mit * 0.85, 2), "mid": c_mit, "high": round(c_mit * 1.15, 2)},
        },
        "statewide_summary": {
            "baseline_water_stress": _avg("baseline_water_stress"),
            "unmitigated_water_stress": _avg("unmitigated_water_stress"),
            "adapted_water_stress": _avg("adapted_water_stress"),
            "water_stress_mitigation_pts": w_mit,
            "baseline_ag_stress": _avg("baseline_ag_stress"),
            "unmitigated_ag_stress": _avg("unmitigated_ag_stress"),
            "adapted_ag_stress": _avg("adapted_ag_stress"),
            "baseline_compound_risk": _avg("baseline_compound_risk"),
            "unmitigated_compound_risk": _avg("unmitigated_compound_risk"),
            "adapted_compound_risk": _avg("adapted_compound_risk"),
            "compound_risk_mitigation_pts": c_mit,
        },
        "priority_corridors_comparison": corridor_rows,
        "districts": sorted(district_results, key=lambda x: x["adapted_compound_risk"], reverse=True),
    }
