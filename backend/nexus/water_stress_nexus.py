"""
Industrial–Agricultural Shared Water-Resource Stress Framework (Phase 2 Core Contribution).

Integrates official basin, reservoir, and groundwater provenance:
  - CGWRD 5 River Basins draining Chhattisgarh (135,097.55 sq km):
      Mahanadi (56.15%, 75,858.45 sq km), Godavari (28.64%, 38,694.02 sq km),
      Ganga/Son-Rihand (13.62%, 18,406.65 sq km), Brahmani (1.03%, 1,394.55 sq km),
      Narmada (0.55%, 743.88 sq km)
  - CWC Reservoir Live Storage Benchmarks:
      Minimata Hasdeo Bango (3.046 BCM live / 3.42 BCM gross),
      Ravishankar Sagar / Gangrel (0.767 BCM live), Tandula (0.312 BCM live)
  - CGWB Dynamic Ground Water Resources (March 2024):
      Recharge 14.18 BCM | Extractable 12.92 BCM | Extraction 6.12 BCM | Stage 47.32%
      (146 blocks: 120 Safe, 21 Semi-Critical, 5 Critical, 0 Over-Exploited)
  - Published CGWRD Mahanadi Basin Benchmarks:
      Average Runoff 66.80 BCM | Utilizable Surface Water 50.00 BCM |
      Large Industrial Surface Allocation 1.13 BCM | Targeted Irrigation Command ~1.7+ M ha

Scientific Guardrail:
  - Clearly distinguishes Official Verified Basin/Reservoir/CGWB Quantities from
    Modelled District-Level Demand-to-Supply Pressure Proxies (D/S Index).
  - Never treats proxy water-stress scores as metered canal-head allocation records.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from data_locations import DISTRICTS
from nexus.agricultural_stress import compute_agricultural_stress_assessment
from nexus.industrial_vulnerability import VERIFIED_FACILITIES
from risk.extreme_events import RegionalClimatologyRiskEngine

BASE_DIR = Path(__file__).resolve().parents[1]
FUSED_CSV = BASE_DIR / "datasets" / "fused_chhattisgarh_research.csv"

CGWB_2024_STATE_GROUNDWATER = {
    "assessment_year": "March 2024",
    "source": "Central Ground Water Board (CGWB) / cgwrd.in",
    "total_annual_recharge_bcm": 14.18,
    "annual_extractable_bcm": 12.92,
    "total_extraction_bcm": 6.12,
    "stage_of_extraction_pct": 47.32,
    "blocks_total": 146,
    "blocks_safe": 120,
    "blocks_semi_critical": 21,
    "blocks_critical": 5,
    "blocks_over_exploited": 0,
}

CWC_CGWRD_RESERVOIRS: list[dict[str, Any]] = [
    {
        "reservoir_id": "res_hasdeo_bango",
        "name": "Minimata (Hasdeo Bango) Reservoir",
        "district_id": "korba",
        "basin": "Mahanadi (Hasdeo Sub-basin)",
        "live_storage_frl_bcm": 3.046,
        "gross_storage_bcm": 3.42,
        "served_sectors": "Kharif Irrigation (Hasdeo Bango Command — Janjgir, Korba, Sakti, Raigarh) + NTPC Korba / BALCO / CSPGCL / NTPC Sipat",
        "source": "Central Water Commission (CWC) / CGWRD",
    },
    {
        "reservoir_id": "res_ravishankar_sagar",
        "name": "Ravishankar Sagar (Gangrel) Dam",
        "district_id": "dhamtari",
        "basin": "Mahanadi (Upper Mahanadi Sub-basin)",
        "live_storage_frl_bcm": 0.767,
        "gross_storage_bcm": 0.909,
        "served_sectors": "Mahanadi Main Canal Irrigation (Dhamtari, Raipur, Baloda Bazar) + Municipal Raipur + Bhilai/Siltara Feeder",
        "source": "Central Water Commission (CWC) / CGWRD",
    },
    {
        "reservoir_id": "res_tandula",
        "name": "Tandula Reservoir",
        "district_id": "balod",
        "basin": "Mahanadi (Sheonath–Tandula Sub-basin)",
        "live_storage_frl_bcm": 0.312,
        "gross_storage_bcm": 0.312,
        "served_sectors": "SAIL Bhilai Steel Plant Industrial Feeder + Balod/Durg Canal Irrigation",
        "source": "Central Water Commission (CWC) / CGWRD",
    },
]

RIVER_BASIN_METADATA: dict[str, dict[str, Any]] = {
    "Mahanadi": {
        "drainage_area_sq_km": 75858.45,
        "state_share_pct": 56.15,
        "avg_annual_runoff_bcm": 66.80,
        "utilizable_surface_bcm": 50.00,
        "documented_industrial_allocation_bcm": 1.13,
        "source": "CGWRD / Mahanadi Basin Compendium",
    },
    "Godavari": {
        "drainage_area_sq_km": 38694.02,
        "state_share_pct": 28.64,
        "avg_annual_runoff_bcm": None,
        "utilizable_surface_bcm": None,
        "documented_industrial_allocation_bcm": None,
        "source": "CGWRD Basin Inventory",
    },
    "Ganga": {
        "drainage_area_sq_km": 18406.65,
        "state_share_pct": 13.62,
        "avg_annual_runoff_bcm": None,
        "utilizable_surface_bcm": None,
        "documented_industrial_allocation_bcm": None,
        "source": "CGWRD Basin Inventory (Son-Rihand-Kanhar)",
    },
    "Brahmani": {
        "drainage_area_sq_km": 1394.55,
        "state_share_pct": 1.03,
        "avg_annual_runoff_bcm": None,
        "utilizable_surface_bcm": None,
        "documented_industrial_allocation_bcm": None,
        "source": "CGWRD Basin Inventory",
    },
    "Narmada": {
        "drainage_area_sq_km": 743.88,
        "state_share_pct": 0.55,
        "avg_annual_runoff_bcm": None,
        "utilizable_surface_bcm": None,
        "documented_industrial_allocation_bcm": None,
        "source": "CGWRD Basin Inventory",
    },
}

# Primary river basin + sub-basin mapping for all 33 Chhattisgarh districts
DISTRICT_BASIN_MAP: dict[str, tuple[str, str]] = {
    "balod": ("Mahanadi", "Sheonath–Tandula"),
    "baloda-bazar": ("Mahanadi", "Central Mahanadi–Jonk"),
    "balrampur": ("Ganga", "Kanhar–Rihand"),
    "bastar": ("Godavari", "Indravati"),
    "bemetara": ("Mahanadi", "Sheonath"),
    "bijapur": ("Godavari", "Indravati"),
    "bilaspur": ("Mahanadi", "Arpa–Lilagar (Hasdeo RBC)"),
    "dantewada": ("Godavari", "Indravati–Sabari"),
    "dhamtari": ("Mahanadi", "Upper Mahanadi (Gangrel)"),
    "durg": ("Mahanadi", "Sheonath–Tandula"),
    "gariaband": ("Mahanadi", "Pairi–Sondhur"),
    "gaurela-pendra-marwahi": ("Mahanadi", "Arpa–Hasdeo Headwater (Narmada fringe)"),
    "janjgir-champa": ("Mahanadi", "Hasdeo–Central Mahanadi"),
    "jashpur": ("Mahanadi", "Ib / Sankh (Brahmani fringe)"),
    "kanker": ("Mahanadi", "Upper Mahanadi–Dudhwa"),
    "khairagarh-chhuikhadan-gandai": ("Mahanadi", "Upper Sheonath"),
    "kondagaon": ("Godavari", "Indravati–Upper"),
    "korba": ("Mahanadi", "Hasdeo (Minimata Bango)"),
    "korea": ("Ganga", "Son–Hasdeo Headwater"),
    "kabirdham": ("Mahanadi", "Upper Sheonath–Half (Narmada fringe)"),
    "mahasamund": ("Mahanadi", "Jonk–Kodar"),
    "manendragarh-chirmiri-bharatpur": ("Ganga", "Hasdeo–Son Headwater"),
    "mohla-manpur-ambagarh-chowki": ("Mahanadi", "Upper Sheonath"),
    "mungeli": ("Mahanadi", "Maniyari–Arpa"),
    "narayanpur": ("Godavari", "Indravati"),
    "raigarh": ("Mahanadi", "Mand–Kelo"),
    "raipur": ("Mahanadi", "Kharun–Upper Mahanadi"),
    "rajnandgaon": ("Mahanadi", "Sheonath"),
    "sakti": ("Mahanadi", "Hasdeo–Mahanadi (Basantpur Reach)"),
    "sarangarh-bilaigarh": ("Mahanadi", "Central Mahanadi"),
    "sukma": ("Godavari", "Sabari"),
    "surajpur": ("Ganga", "Rihand"),
    "surguja": ("Ganga", "Rihand–Mand Fringe"),
}

WATER_STRESS_REGIMES: list[dict[str, Any]] = [
    {
        "regime_id": "normal_rainfall",
        "label": "1. Normal Rainfall Baseline",
        "supply_factor": 1.00,
        "agri_demand_factor": 1.00,
        "ind_demand_factor": 1.00,
        "description": "Climatological seasonal rainfall & baseline irrigation/industrial withdrawals.",
    },
    {
        "regime_id": "reduced_monsoon_20pct",
        "label": "2. Reduced Monsoon Rainfall (-20%)",
        "supply_factor": 0.80,
        "agri_demand_factor": 1.06,
        "ind_demand_factor": 1.00,
        "description": "20% monsoon deficit lowering surface runoff and increasing supplemental irrigation draft.",
    },
    {
        "regime_id": "high_agri_demand",
        "label": "3. High Agricultural Irrigation Demand (+20%)",
        "supply_factor": 1.00,
        "agri_demand_factor": 1.20,
        "ind_demand_factor": 1.00,
        "description": "Expanded summer paddy / delayed monsoon irrigation requirement (+20% agricultural draft).",
    },
    {
        "regime_id": "high_ind_demand",
        "label": "4. High Industrial Water Demand (+25%)",
        "supply_factor": 1.00,
        "agri_demand_factor": 1.00,
        "ind_demand_factor": 1.25,
        "description": "Thermal capacity expansion and peak cooling evaporative losses (+25% industrial demand).",
    },
    {
        "regime_id": "combined_pressure",
        "label": "5. Combined Industry–Agriculture Pressure",
        "supply_factor": 0.80,
        "agri_demand_factor": 1.20,
        "ind_demand_factor": 1.25,
        "description": "Simultaneous -20% monsoon supply with +20% agricultural and +25% industrial demand.",
    },
    {
        "regime_id": "improved_water_efficiency",
        "label": "6. Improved Water Efficiency (Under Stress)",
        "supply_factor": 0.80,
        "agri_demand_factor": 0.90,   # +25% irrigation efficiency vs baseline 1.20 stress
        "ind_demand_factor": 0.875,  # 30% closed-loop ZLD / dry-hybrid cooling savings vs 1.25
        "description": "Combined physical stress mitigated by 25% irrigation efficiency (SRI/AWD) + 30% industrial water recycling.",
    },
]


@lru_cache(maxsize=1)
def compute_shared_water_stress() -> dict[str, Any]:
    """
    Assess shared agricultural–industrial water stress across all 33 districts & 5 basins
    across the 6 comparison regimes.
    """
    from nexus._shared_risk_cache import get_cached_risk_dataframes
    _, recent = get_cached_risk_dataframes()

    ag_report = compute_agricultural_stress_assessment()
    ag_by_id = {d["district_id"]: d for d in ag_report["districts"]}

    # Aggregate verified MW / MTPA industrial footprint per district cleanly
    import re
    ind_load_by_dist: dict[str, dict[str, float]] = {}
    for fac in VERIFIED_FACILITIES:
        did = fac["district_id"]
        rec = ind_load_by_dist.setdefault(did, {"thermal_mw": 0.0, "steel_coal_mtpa": 0.0, "facility_count": 0})
        rec["facility_count"] += 1
        unit_str = str(fac["capacity_unit"])
        cap_val = float(fac["installed_capacity"])
        if unit_str.startswith("MW"):
            rec["thermal_mw"] += cap_val
        elif "MTPA" in unit_str:
            rec["steel_coal_mtpa"] += cap_val
            m_mw = re.search(r"(\d+(?:\.\d+)?)\s*\+?\s*MW", unit_str)
            if m_mw:
                rec["thermal_mw"] += float(m_mw.group(1))
        else:
            rec["steel_coal_mtpa"] += cap_val

    district_rows: list[dict[str, Any]] = []
    for dist in DISTRICTS:
        did = dist["id"]
        grp = recent[recent["district_id"] == did]
        basin, sub_basin = DISTRICT_BASIN_MAP.get(did, ("Mahanadi", "Main"))
        ag_info = ag_by_id.get(did, {})
        ind_info = ind_load_by_dist.get(did, {"thermal_mw": 0.0, "steel_coal_mtpa": 0.0, "facility_count": 0})

        mean_annual_rain_mm = float(grp["precipitation_sum"].mean() * 365.25)
        mean_tmax = float(grp["temperature_2m_max"].mean())
        mean_sm = float(grp["soil_moisture_0_to_7cm_mean"].mean())
        lean_season = grp[grp["date_dt"].dt.month.isin([3, 4, 5])]
        lean_sm = float(lean_season["soil_moisture_0_to_7cm_mean"].mean()) if not lean_season.empty else mean_sm * 0.7
        lean_rain_mm = float(lean_season["precipitation_sum"].sum()) / max(1.0, len(lean_season) / 92.0) if not lean_season.empty else 25.0

        # Normalized hydro-supply proxy [0.35 .. 1.0] (Rainfall + Lean Soil Water + CGWB/Reservoir Storage Support)
        has_major_reservoir = 0.12 if did in ("korba", "janjgir-champa", "dhamtari", "raipur", "durg", "balod", "bilaspur", "sakti") else 0.0
        base_supply_index = float(np.clip(0.55 * (mean_annual_rain_mm / 1500.0) + 0.33 * (mean_sm / 0.28) + has_major_reservoir, 0.35, 1.15))

        # Normalized Agricultural Irrigation Pressure Proxy [0.20 .. 0.90]
        kharif_stress_frac = float(ag_info.get("kharif_stress_index", 28.0)) / 100.0
        pet_proxy = float(np.clip((mean_tmax - 28.0) / 8.0, 0.2, 1.0))
        # Plains paddy bowl districts carry higher canal/groundwater irrigation density
        is_plains = 0.20 if basin == "Mahanadi" else 0.08
        base_agri_pressure = float(np.clip(0.32 + is_plains + 0.25 * kharif_stress_frac + 0.15 * pet_proxy, 0.20, 0.95))

        # Normalized Industrial Demand Proxy [0.02 .. 0.92] strictly anchored to verified MW & MTPA capacities
        mw_norm = min(1.0, ind_info["thermal_mw"] / 7000.0)
        mtpa_norm = min(1.0, ind_info["steel_coal_mtpa"] / 150.0)
        base_ind_pressure = float(np.clip(0.03 + 0.65 * mw_norm + 0.25 * mtpa_norm, 0.03, 0.92))

        # Evaluate 6 Regimes: Demand-to-Supply Ratio Proxy = (Agri + Ind) / Supply_Adjusted
        regime_metrics: dict[str, dict[str, float]] = {}
        for reg in WATER_STRESS_REGIMES:
            eff_supply = max(0.20, base_supply_index * reg["supply_factor"])
            eff_agri = base_agri_pressure * reg["agri_demand_factor"]
            eff_ind = base_ind_pressure * reg["ind_demand_factor"]
            ds_ratio = float((eff_agri + 0.65 * eff_ind) / eff_supply)
            # Bounded Shared Water Stress Score [0..100]
            stress_score = round(float(np.clip(ds_ratio * 42.0, 0.0, 100.0)), 2)
            regime_metrics[reg["regime_id"]] = {
                "demand_supply_pressure_ratio": round(ds_ratio, 3),
                "water_stress_score": stress_score,
                "agri_share_of_pressure_pct": round(100.0 * eff_agri / max(eff_agri + 0.65 * eff_ind, 1e-6), 1),
                "ind_share_of_pressure_pct": round(100.0 * (0.65 * eff_ind) / max(eff_agri + 0.65 * eff_ind, 1e-6), 1),
            }

        combined_score = regime_metrics["combined_pressure"]["water_stress_score"]
        eff_score = regime_metrics["improved_water_efficiency"]["water_stress_score"]

        district_rows.append({
            "district_id": did,
            "district_name": dist["name"],
            "lat": dist["lat"],
            "lon": dist["lon"],
            "basin": basin,
            "sub_basin": sub_basin,
            "mean_annual_rain_mm": round(mean_annual_rain_mm, 1),
            "lean_season_rain_mm": round(lean_rain_mm, 1),
            "lean_season_sm_m3_m3": round(lean_sm, 4),
            "verified_thermal_mw": ind_info["thermal_mw"],
            "verified_steel_coal_mtpa": ind_info["steel_coal_mtpa"],
            "baseline_supply_index": round(base_supply_index, 3),
            "baseline_agri_pressure": round(base_agri_pressure, 3),
            "baseline_ind_pressure": round(base_ind_pressure, 3),
            "regimes": regime_metrics,
            "efficiency_mitigation_delta": round(combined_score - eff_score, 2),
            "nexus_hotspot_type": (
                "Dual Industry–Agriculture Hotspot" if (base_ind_pressure >= 0.12 and base_agri_pressure >= 0.45) else
                "Intensive Industrial Corridor" if base_ind_pressure >= 0.12 else
                "Agrarian Seasonal Stress" if combined_score >= 42.0 else "Moderate / Safe"
            ),
        })

    # Basin summary across the 6 regimes
    basin_summaries: list[dict[str, Any]] = []
    for bname, bmeta in RIVER_BASIN_METADATA.items():
        bdists = [r for r in district_rows if r["basin"] == bname]
        reg_avgs = {}
        for reg in WATER_STRESS_REGIMES:
            rid = reg["regime_id"]
            reg_avgs[rid] = round(float(np.mean([d["regimes"][rid]["water_stress_score"] for d in bdists])), 2) if bdists else None
        basin_summaries.append({
            "basin": bname,
            "district_count": len(bdists),
            **bmeta,
            "mean_regime_stress_scores": reg_avgs,
        })

    # State-level regime curve
    state_regime_curve = []
    for reg in WATER_STRESS_REGIMES:
        rid = reg["regime_id"]
        vals = [d["regimes"][rid]["water_stress_score"] for d in district_rows]
        corridor_vals = [d["regimes"][rid]["water_stress_score"] for d in district_rows if d["verified_thermal_mw"] > 0 or d["verified_steel_coal_mtpa"] > 0]
        state_regime_curve.append({
            "regime_id": rid,
            "label": reg["label"],
            "description": reg["description"],
            "state_mean_stress": round(float(np.mean(vals)), 2),
            "industrial_corridor_mean_stress": round(float(np.mean(corridor_vals)), 2),
            "districts_high_stress_ge60": int(sum(1 for v in vals if v >= 60.0)),
        })

    return {
        "module": "industrial_agricultural_shared_water_stress",
        "data_type": "periodic_reference_and_model_proxy",
        "is_live": False,
        "data_freshness": {
            "data_type": "periodic_reference_and_model_proxy",
            "source": "CGWRD 5 Basins + CWC Reservoir FRL Reference + CGWB (March 2024) + Regime Demand-to-Supply Model",
            "publication_date": "2024-03 (CGWB Dynamic Groundwater Resources)",
            "observed_date": "2024-03 (CGWB) / 2026-09-13 (Climate Archive)",
            "is_live": False,
            "telemetry_limitation": "Represents documented 2024 official hydrologic benchmarks and modeled scenario stress ratios — NOT live 2026 reservoir/piezometer telemetry.",
        },
        "methodological_distinction": {
            "verified_official_quantities": "CGWRD 5 river basins, CWC reservoir FRL live storage (Hasdeo Bango, Gangrel, Tandula), CGWB March 2024 groundwater extraction (47.32%), and CGWRD Mahanadi industrial allocation (1.13 BCM).",
            "estimated_pressure_proxies": "District Demand-to-Supply (D/S) Pressure Ratios across the 6 regimes are normalized composite stress indicators combining verified MW/MTPA capacity weights, crop-calendar PET/soil stress, and climate rainfall/soil water availability; they do not represent metered plant water bills or statutory canal rosters.",
        },
        "cgwb_2024_groundwater": CGWB_2024_STATE_GROUNDWATER,
        "cwc_cgwrd_reservoirs": CWC_CGWRD_RESERVOIRS,
        "basin_summaries": basin_summaries,
        "regime_comparison": state_regime_curve,
        "districts": sorted(district_rows, key=lambda x: x["regimes"]["combined_pressure"]["water_stress_score"], reverse=True),
    }
