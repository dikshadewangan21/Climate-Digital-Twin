# Climate Adaptation & Counterfactual Sensitivity Scenarios (`N5`)

## 1. Counterfactual Sensitivity Framework & Guardrails
To support basin-scale adaptation planning in Chhattisgarh without overclaiming causal predictions, `backend/nexus/adaptation_simulator.py` evaluates coupled climate shocks ($+\Delta T$, $-\Delta \text{Rain}$, soil deficit, reservoir carryover) against two cross-sectoral mitigation levers:
1. **Agricultural Irrigation Efficiency (`+0%` to `+45%`):** System of Rice Intensification (SRI), Alternate Wetting and Drying (AWD), and lined/piped canal delivery reducing net irrigation draft.
2. **Industrial Closed-Loop Water Recycling (`+0%` to `+50%`):** Zero Liquid Discharge (ZLD) recovery, ash-water recirculation, and dry/hybrid cooling condenser upgrades at thermal power and steel complexes.

All results below are explicitly classified as **hypothetical counterfactual sensitivity scenarios**, not guaranteed real-world yield or flow outcomes.

## 2. Measured Multi-Scenario Adaptation Matrix (`nexus_exp5_adaptation_scenarios.csv`)
Baseline pre-shock statewide compound risk averages **`26.73`**, rising to **`33.45`** under moderate warming (`S1: +1°C, -10% rain`) and **`45.19`** state-wide (**`75.52`** across priority industrial corridors Korba, Durg, Raigarh, Raipur) under severe compound stress (`S2: +2°C, -20% rain, -15% SM`).

| Scenario ID | Perturbation ($\Delta T$, $\Delta R$, $\Delta SM$) | Adaptation Levers (Irr Eff., Ind ZLD, Reservoir) | State Water Stress | State Ag Stress | State Compound Risk | Priority Corridor Compound | Mitigation vs Unmitigated (`S2`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`S1_Moderate_Heat_Drought_No_Adapt`** | `+1.0°C, -10%, -8%` | `0%, 0%, 1.0x` | 30.28 | 20.53 | 33.45 | 61.88 | — |
| **`S2_Severe_Compound_No_Adapt`** | `+2.0°C, -20%, -15%` | `0%, 0%, 1.0x` | 35.64 | 29.91 | **45.19** | **75.52** | `0.00` (Reference Shock) |
| **`S3_Severe_With_Irrigation_Eff_Only`** | `+2.0°C, -20%, -15%` | `+25% Irr, 0% ZLD` | **28.64** | **28.13** | 41.56 | 73.94 | **`-3.63` pts** |
| **`S4_Severe_With_Industrial_ZLD_Only`** | `+2.0°C, -20%, -15%` | `0% Irr, +30% ZLD` | 34.92 | 29.91 | 44.49 | **72.63** | `-0.70` state / **`-2.89` corridor** |
| **`S5_Severe_Joint_Agri_Ind_Adaptation`** | `+2.0°C, -20%, -15%` | `+25% Irr, +30% ZLD, 1.05x` | **26.59** | **28.13** | **40.33** | **70.48** | **`-4.24` state / `-5.04` corridor** |

## 3. Policy Insight
- **Agriculture governs statewide water volume:** `+25%` irrigation efficiency (`S3`) cuts 33-district mean shared water stress from `35.64` to `28.64` (`-7.00` pts), whereas industrial ZLD alone (`S4`) shifts the state mean slightly (`35.64 -> 34.92`) because heavy industry is spatially concentrated in 7 districts.
- **Industrial recycling governs corridor bottlenecks:** In Korba, Durg, Raigarh, and Raipur, industrial ZLD (`S4`) cuts priority-corridor compound risk more strongly (`75.52 -> 72.63`, `-2.89` pts), while **joint adaptation (`S5`) achieves the strongest synergy across both basin water (`26.59`) and corridor compound risk (`70.48`)**.
