"""
Shared LRU-cached risk evaluation dataframe for Phase 2 Nexus modules.
Reads `fused_chhattisgarh_research.csv` and runs `RegionalClimatologyRiskEngine` once per process.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import pandas as pd

from risk.extreme_events import RegionalClimatologyRiskEngine

BASE_DIR = Path(__file__).resolve().parents[1]
FUSED_CSV = BASE_DIR / "datasets" / "fused_chhattisgarh_research.csv"


@lru_cache(maxsize=1)
def get_cached_risk_dataframes() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return `(df_risk_full, df_risk_recent_2024_2026)` cached once per Python process."""
    df = pd.read_csv(FUSED_CSV)
    engine = RegionalClimatologyRiskEngine().fit(df, train_end="2022-06-30")
    df_risk = engine.evaluate_dataframe(df)
    df_risk["date_dt"] = pd.to_datetime(df_risk["date"])
    recent = df_risk[df_risk["date_dt"] >= pd.Timestamp("2024-07-08")].copy()
    return df_risk, recent
