"""
Advanced Physically Constrained What-If Sensitivity Simulation Engine.

Supports:
  - Heat Scenarios: +1°C, +2°C (and continuous ΔT)
  - Drought Scenarios: -10%, -20% rainfall + soil-moisture stress (ΔSM%)
  - Compound Scenarios: simultaneous warming + rainfall deficit + soil-moisture stress
  - Physical Plausibility Validation (Clausius-Clapeyron RH response, thermal consistency,
    soil-water balance bounds)
  - Statewide 33-district affected impact calculation

IMPORTANT SCIENTIFIC LABEL:
  All outputs are explicitly labeled as statistical-ML counterfactual sensitivity
  projections (not causal Earth-system or coupled dynamical climate simulations).
"""

from __future__ import annotations

from typing import Any

import numpy as np


SCENARIO_PRESETS: dict[str, dict[str, Any]] = {
    "heat_1c": {
        "id": "heat_1c",
        "label": "Heat Scenario (+1.0°C)",
        "temp_delta_c": 1.0,
        "rain_delta_pct": 0.0,
        "soil_moisture_delta_pct": -5.0,
        "category": "heat",
    },
    "heat_2c": {
        "id": "heat_2c",
        "label": "Heat Scenario (+2.0°C)",
        "temp_delta_c": 2.0,
        "rain_delta_pct": 0.0,
        "soil_moisture_delta_pct": -10.0,
        "category": "heat",
    },
    "drought_10": {
        "id": "drought_10",
        "label": "Drought Scenario (-10% Rain)",
        "temp_delta_c": 0.5,
        "rain_delta_pct": -10.0,
        "soil_moisture_delta_pct": -12.0,
        "category": "drought",
    },
    "drought_20": {
        "id": "drought_20",
        "label": "Drought Scenario (-20% Rain + Soil Stress)",
        "temp_delta_c": 0.8,
        "rain_delta_pct": -20.0,
        "soil_moisture_delta_pct": -22.0,
        "category": "drought",
    },
    "compound_severe": {
        "id": "compound_severe",
        "label": "Compound Heat-Drought (+2.0°C, -20% Rain, -25% Soil Moisture)",
        "temp_delta_c": 2.0,
        "rain_delta_pct": -20.0,
        "soil_moisture_delta_pct": -25.0,
        "category": "compound",
    },
}


def validate_physical_plausibility(
    temp_delta_c: float,
    rain_delta_pct: float,
    soil_moisture_delta_pct: float,
    humidity_delta_pct: float | None = None,
) -> dict[str, Any]:
    """
    Validate physical plausibility of scenario perturbation combinations.
    Checks thermodynamic bounds and flags conflicting moisture-temperature regimes.
    """
    warnings: list[str] = []
    if temp_delta_c < -10.0 or temp_delta_c > 10.0:
        raise ValueError("temp_delta_c must lie within [-10.0, +10.0] °C")
    if rain_delta_pct < -100.0 or rain_delta_pct > 200.0:
        raise ValueError("rain_delta_pct must lie within [-100, +200] %")
    if soil_moisture_delta_pct < -80.0 or soil_moisture_delta_pct > 80.0:
        raise ValueError("soil_moisture_delta_pct must lie within [-80, +80] %")

    if temp_delta_c >= 2.0 and soil_moisture_delta_pct > 15.0 and rain_delta_pct < -10.0:
        warnings.append(
            "Inconsistent hydrological forcing: strong warming with rainfall deficit typically reduces soil moisture."
        )
    if rain_delta_pct <= -25.0 and soil_moisture_delta_pct > 0.0:
        warnings.append(
            "Positive soil-moisture perturbation paired with severe rainfall deficit is physically unlikely without irrigation."
        )
    if humidity_delta_pct is not None and temp_delta_c >= 2.0 and humidity_delta_pct > 10.0:
        warnings.append(
            "Large positive RH shift under >=2°C warming violates constant specific-humidity Clausius-Clapeyron tendency."
        )

    return {
        "is_plausible": len(warnings) == 0,
        "warnings": warnings,
        "assumptions": [
            "Relative humidity responds to temperature perturbation at ~ -2.5 percentage points per +1°C (Clausius-Clapeyron approximation under quasi-constant specific humidity).",
            "Evapotranspiration (ET0) scales by ~ +4% per +1°C warming.",
            "Outputs represent counterfactual ML sensitivity responses, not causal coupled GCM simulations.",
        ],
    }


def apply_physical_perturbation_to_window(
    seq_raw: np.ndarray,
    feature_names: list[str],
    temp_delta_c: float,
    rain_delta_pct: float,
    soil_moisture_delta_pct: float = 0.0,
) -> np.ndarray:
    """
    Perturb a (..., T, F) raw climate window consistently across coupled variables.
    """
    out = seq_raw.copy()
    idx = {name: i for i, name in enumerate(feature_names)}

    for tcol in ("temperature_2m_mean", "temperature_2m_max", "temperature_2m_min"):
        if tcol in idx:
            out[..., idx[tcol]] += temp_delta_c
    if "soil_temperature_0_to_7cm_mean" in idx:
        out[..., idx["soil_temperature_0_to_7cm_mean"]] += 0.75 * temp_delta_c

    if "precipitation_sum" in idx:
        out[..., idx["precipitation_sum"]] = np.maximum(
            0.0, out[..., idx["precipitation_sum"]] * (1.0 + rain_delta_pct / 100.0)
        )

    if "relative_humidity_2m_mean" in idx:
        # Coupled Clausius-Clapeyron drying + rainfall feedback
        rh_shift = -2.5 * temp_delta_c + 0.08 * rain_delta_pct
        out[..., idx["relative_humidity_2m_mean"]] = np.clip(
            out[..., idx["relative_humidity_2m_mean"]] + rh_shift, 8.0, 98.0
        )

    if "et0_fao_evapotranspiration" in idx:
        out[..., idx["et0_fao_evapotranspiration"]] = np.maximum(
            0.1, out[..., idx["et0_fao_evapotranspiration"]] * (1.0 + 0.04 * temp_delta_c)
        )

    for smcol in ("soil_moisture_0_to_7cm_mean", "soil_moisture_7_to_28cm_mean", "nasa_gwetroot"):
        if smcol in idx:
            coupled_sm_pct = soil_moisture_delta_pct + 0.15 * rain_delta_pct - 1.5 * max(0.0, temp_delta_c)
            out[..., idx[smcol]] = np.clip(
                out[..., idx[smcol]] * (1.0 + coupled_sm_pct / 100.0), 0.03, 0.70
            )
    return out
