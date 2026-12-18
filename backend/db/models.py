"""
SQLAlchemy 2.0 ORM Models for Persistent Climate Digital Twin State, Synchronization History,
Provider Health, Soil Moisture Observations, Forecast Archive, and Realized Verification.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow_dt() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class ProviderHealthEvent(Base):
    __tablename__ = "provider_health_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    provider_name: Mapped[str] = mapped_column(String(80), index=True)
    checked_at_utc: Mapped[str] = mapped_column(String(40), index=True)
    status: Mapped[str] = mapped_column(String(24), index=True)  # healthy | degraded | unavailable
    latency_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sample_observed_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)


class SchedulerLock(Base):
    __tablename__ = "scheduler_locks"

    lock_name: Mapped[str] = mapped_column(String(64), primary_key=True)
    holder_id: Mapped[str] = mapped_column(String(120))
    acquired_at_utc: Mapped[str] = mapped_column(String(40))
    expires_at_utc: Mapped[str] = mapped_column(String(40), index=True)


class SyncRun(Base):
    __tablename__ = "sync_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    started_at_utc: Mapped[str] = mapped_column(String(40), index=True)
    finished_at_utc: Mapped[str | None] = mapped_column(String(40), nullable=True)
    status: Mapped[str] = mapped_column(String(24), index=True)  # running | success | partial | failed
    trigger: Mapped[str] = mapped_column(String(24), index=True)  # startup | scheduled | manual
    districts_updated: Mapped[int] = mapped_column(Integer, default=0)
    districts_failed: Mapped[int] = mapped_column(Integer, default=0)
    variables_updated_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    provider_latency_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    background_temp_rmse_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    analysis_temp_rmse_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    background_rain_rmse_mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    analysis_rain_rmse_mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    soil_moisture_observed_date: Mapped[str | None] = mapped_column(String(32), nullable=True)
    worker_pid: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error_summary: Mapped[str | None] = mapped_column(Text, nullable=True)


class DistrictTwinSnapshot(Base):
    __tablename__ = "district_twin_snapshots"
    __table_args__ = (
        Index("ix_twin_dist_sync", "district_id", "sync_timestamp_utc"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sync_run_id: Mapped[int] = mapped_column(ForeignKey("sync_runs.id", ondelete="CASCADE"), index=True)
    district_id: Mapped[str] = mapped_column(String(64), index=True)
    observed_at: Mapped[str] = mapped_column(String(40), index=True)
    sync_timestamp_utc: Mapped[str] = mapped_column(String(40), index=True)
    data_source: Mapped[str] = mapped_column(String(160))
    data_type: Mapped[str] = mapped_column(String(32))
    is_live: Mapped[bool] = mapped_column(Boolean, default=False)
    is_stale: Mapped[bool] = mapped_column(Boolean, default=True)
    fallback_used: Mapped[bool] = mapped_column(Boolean, default=False)
    soil_moisture_date: Mapped[str | None] = mapped_column(String(32), nullable=True)
    soil_moisture_source: Mapped[str | None] = mapped_column(String(160), nullable=True)
    predicted_state_json: Mapped[str] = mapped_column(Text)
    observed_state_json: Mapped[str] = mapped_column(Text)
    updated_state_json: Mapped[str] = mapped_column(Text)
    state_correction_json: Mapped[str] = mapped_column(Text)
    posterior_std_json: Mapped[str] = mapped_column(Text)
    innovation_diagnostics_json: Mapped[str | None] = mapped_column(Text, nullable=True)


class SoilMoistureObservation(Base):
    __tablename__ = "soil_moisture_observations"
    __table_args__ = (
        UniqueConstraint("district_id", "observed_date", "provider", name="uq_sm_dist_date_prov"),
        Index("ix_sm_dist_date", "district_id", "observed_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    district_id: Mapped[str] = mapped_column(String(64), index=True)
    observed_date: Mapped[str] = mapped_column(String(32), index=True)
    soil_moisture_0_to_7cm: Mapped[float] = mapped_column(Float)
    soil_moisture_7_to_28cm: Mapped[float | None] = mapped_column(Float, nullable=True)
    soil_temp_0_to_7cm: Mapped[float | None] = mapped_column(Float, nullable=True)
    depth_label: Mapped[str] = mapped_column(String(48), default="0-7 cm")
    unit: Mapped[str] = mapped_column(String(24), default="m3/m3")
    provider: Mapped[str] = mapped_column(String(120))
    data_type: Mapped[str] = mapped_column(String(48))  # reanalysis | model_forecast_analysis
    spatial_method: Mapped[str] = mapped_column(String(120))
    retrieved_at_utc: Mapped[str] = mapped_column(String(40))


class ForecastRecord(Base):
    __tablename__ = "forecast_records"
    __table_args__ = (
        UniqueConstraint("district_id", "created_date", "target_date", "model_name", name="uq_fc_dist_cdate_tdate_mod"),
        Index("ix_fc_target_date", "target_date", "district_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    district_id: Mapped[str] = mapped_column(String(64), index=True)
    created_at_utc: Mapped[str] = mapped_column(String(40), index=True)
    created_date: Mapped[str] = mapped_column(String(16), index=True)
    target_date: Mapped[str] = mapped_column(String(16), index=True)
    horizon_days: Mapped[int] = mapped_column(Integer, index=True)
    model_name: Mapped[str] = mapped_column(String(64), index=True)
    model_version: Mapped[str] = mapped_column(String(32), default="stgnn_lstm_cqr_v2")
    predicted_json: Mapped[str] = mapped_column(Text)
    intervals_json: Mapped[str] = mapped_column(Text)


class ForecastVerification(Base):
    __tablename__ = "forecast_verifications"
    __table_args__ = (
        UniqueConstraint("forecast_id", name="uq_verif_forecast_id"),
        Index("ix_verif_dist_target", "district_id", "target_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    forecast_id: Mapped[int] = mapped_column(ForeignKey("forecast_records.id", ondelete="CASCADE"), index=True)
    district_id: Mapped[str] = mapped_column(String(64), index=True)
    target_date: Mapped[str] = mapped_column(String(16), index=True)
    horizon_days: Mapped[int] = mapped_column(Integer, index=True)
    season: Mapped[str] = mapped_column(String(24), index=True)
    model_name: Mapped[str] = mapped_column(String(64), index=True)
    observed_json: Mapped[str] = mapped_column(Text)
    obs_source: Mapped[str] = mapped_column(String(160))
    verified_at_utc: Mapped[str] = mapped_column(String(40))
    tmax_abs_err: Mapped[float] = mapped_column(Float)
    tmax_sq_err: Mapped[float] = mapped_column(Float)
    tmax_bias: Mapped[float] = mapped_column(Float)
    rain_abs_err: Mapped[float] = mapped_column(Float)
    rain_sq_err: Mapped[float] = mapped_column(Float)
    tmax_in_p10_p90: Mapped[bool] = mapped_column(Boolean)
    tmax_interval_width: Mapped[float] = mapped_column(Float)
    rain_in_p10_p90: Mapped[bool] = mapped_column(Boolean)
    is_extreme_heat: Mapped[bool] = mapped_column(Boolean, default=False)
    is_heavy_rain: Mapped[bool] = mapped_column(Boolean, default=False)
    persistence_tmax_abs_err: Mapped[float | None] = mapped_column(Float, nullable=True)
    persistence_rain_abs_err: Mapped[float | None] = mapped_column(Float, nullable=True)
    climatology_tmax_abs_err: Mapped[float | None] = mapped_column(Float, nullable=True)
    climatology_rain_abs_err: Mapped[float | None] = mapped_column(Float, nullable=True)
    tmax_pinball_mean: Mapped[float | None] = mapped_column(Float, nullable=True)
    rain_regime: Mapped[str | None] = mapped_column(String(24), nullable=True)
    rain_brier_15mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    rain_brier_35mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    rain_brier_64_5mm: Mapped[float | None] = mapped_column(Float, nullable=True)
