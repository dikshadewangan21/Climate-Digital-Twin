"""Initial Digital Twin persistence, EnKF sync, soil moisture, and forecast verification tables

Revision ID: 0001_digital_twin_tables
Revises:
Create Date: 2026-12-17
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0001_digital_twin_tables"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "provider_health_events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("provider_name", sa.String(length=80), nullable=False),
        sa.Column("checked_at_utc", sa.String(length=40), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("latency_ms", sa.Float(), nullable=True),
        sa.Column("http_status", sa.Integer(), nullable=True),
        sa.Column("sample_observed_at", sa.String(length=40), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
    )
    op.create_index("ix_provider_health_events_provider_name", "provider_health_events", ["provider_name"])
    op.create_index("ix_provider_health_events_checked_at_utc", "provider_health_events", ["checked_at_utc"])
    op.create_index("ix_provider_health_events_status", "provider_health_events", ["status"])

    op.create_table(
        "scheduler_locks",
        sa.Column("lock_name", sa.String(length=64), primary_key=True),
        sa.Column("holder_id", sa.String(length=120), nullable=False),
        sa.Column("acquired_at_utc", sa.String(length=40), nullable=False),
        sa.Column("expires_at_utc", sa.String(length=40), nullable=False),
    )
    op.create_index("ix_scheduler_locks_expires_at_utc", "scheduler_locks", ["expires_at_utc"])

    op.create_table(
        "sync_runs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("started_at_utc", sa.String(length=40), nullable=False),
        sa.Column("finished_at_utc", sa.String(length=40), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("trigger", sa.String(length=24), nullable=False),
        sa.Column("districts_updated", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("districts_failed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("variables_updated_json", sa.Text(), nullable=True),
        sa.Column("provider_latency_ms", sa.Float(), nullable=True),
        sa.Column("background_temp_rmse_c", sa.Float(), nullable=True),
        sa.Column("analysis_temp_rmse_c", sa.Float(), nullable=True),
        sa.Column("background_rain_rmse_mm", sa.Float(), nullable=True),
        sa.Column("analysis_rain_rmse_mm", sa.Float(), nullable=True),
        sa.Column("soil_moisture_observed_date", sa.String(length=32), nullable=True),
        sa.Column("worker_pid", sa.Integer(), nullable=True),
        sa.Column("error_summary", sa.Text(), nullable=True),
    )
    op.create_index("ix_sync_runs_started_at_utc", "sync_runs", ["started_at_utc"])
    op.create_index("ix_sync_runs_status", "sync_runs", ["status"])
    op.create_index("ix_sync_runs_trigger", "sync_runs", ["trigger"])

    op.create_table(
        "district_twin_snapshots",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("sync_run_id", sa.Integer(), sa.ForeignKey("sync_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("district_id", sa.String(length=64), nullable=False),
        sa.Column("observed_at", sa.String(length=40), nullable=False),
        sa.Column("sync_timestamp_utc", sa.String(length=40), nullable=False),
        sa.Column("data_source", sa.String(length=160), nullable=False),
        sa.Column("data_type", sa.String(length=32), nullable=False),
        sa.Column("is_live", sa.Boolean(), nullable=False),
        sa.Column("is_stale", sa.Boolean(), nullable=False),
        sa.Column("fallback_used", sa.Boolean(), nullable=False),
        sa.Column("soil_moisture_date", sa.String(length=32), nullable=True),
        sa.Column("soil_moisture_source", sa.String(length=160), nullable=True),
        sa.Column("predicted_state_json", sa.Text(), nullable=False),
        sa.Column("observed_state_json", sa.Text(), nullable=False),
        sa.Column("updated_state_json", sa.Text(), nullable=False),
        sa.Column("state_correction_json", sa.Text(), nullable=False),
        sa.Column("posterior_std_json", sa.Text(), nullable=False),
        sa.Column("innovation_diagnostics_json", sa.Text(), nullable=True),
    )
    op.create_index("ix_twin_dist_sync", "district_twin_snapshots", ["district_id", "sync_timestamp_utc"])

    op.create_table(
        "soil_moisture_observations",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("district_id", sa.String(length=64), nullable=False),
        sa.Column("observed_date", sa.String(length=32), nullable=False),
        sa.Column("soil_moisture_0_to_7cm", sa.Float(), nullable=False),
        sa.Column("soil_moisture_7_to_28cm", sa.Float(), nullable=True),
        sa.Column("soil_temp_0_to_7cm", sa.Float(), nullable=True),
        sa.Column("depth_label", sa.String(length=48), nullable=False),
        sa.Column("unit", sa.String(length=24), nullable=False),
        sa.Column("provider", sa.String(length=120), nullable=False),
        sa.Column("data_type", sa.String(length=48), nullable=False),
        sa.Column("spatial_method", sa.String(length=120), nullable=False),
        sa.Column("retrieved_at_utc", sa.String(length=40), nullable=False),
        sa.UniqueConstraint("district_id", "observed_date", "provider", name="uq_sm_dist_date_prov"),
    )
    op.create_index("ix_sm_dist_date", "soil_moisture_observations", ["district_id", "observed_date"])

    op.create_table(
        "forecast_records",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("district_id", sa.String(length=64), nullable=False),
        sa.Column("created_at_utc", sa.String(length=40), nullable=False),
        sa.Column("created_date", sa.String(length=16), nullable=False),
        sa.Column("target_date", sa.String(length=16), nullable=False),
        sa.Column("horizon_days", sa.Integer(), nullable=False),
        sa.Column("model_name", sa.String(length=64), nullable=False),
        sa.Column("model_version", sa.String(length=32), nullable=False),
        sa.Column("predicted_json", sa.Text(), nullable=False),
        sa.Column("intervals_json", sa.Text(), nullable=False),
        sa.UniqueConstraint("district_id", "created_date", "target_date", "model_name", name="uq_fc_dist_cdate_tdate_mod"),
    )
    op.create_index("ix_fc_target_date", "forecast_records", ["target_date", "district_id"])

    op.create_table(
        "forecast_verifications",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("forecast_id", sa.Integer(), sa.ForeignKey("forecast_records.id", ondelete="CASCADE"), nullable=False),
        sa.Column("district_id", sa.String(length=64), nullable=False),
        sa.Column("target_date", sa.String(length=16), nullable=False),
        sa.Column("horizon_days", sa.Integer(), nullable=False),
        sa.Column("season", sa.String(length=24), nullable=False),
        sa.Column("model_name", sa.String(length=64), nullable=False),
        sa.Column("observed_json", sa.Text(), nullable=False),
        sa.Column("obs_source", sa.String(length=160), nullable=False),
        sa.Column("verified_at_utc", sa.String(length=40), nullable=False),
        sa.Column("tmax_abs_err", sa.Float(), nullable=False),
        sa.Column("tmax_sq_err", sa.Float(), nullable=False),
        sa.Column("tmax_bias", sa.Float(), nullable=False),
        sa.Column("rain_abs_err", sa.Float(), nullable=False),
        sa.Column("rain_sq_err", sa.Float(), nullable=False),
        sa.Column("tmax_in_p10_p90", sa.Boolean(), nullable=False),
        sa.Column("tmax_interval_width", sa.Float(), nullable=False),
        sa.Column("rain_in_p10_p90", sa.Boolean(), nullable=False),
        sa.Column("is_extreme_heat", sa.Boolean(), nullable=False),
        sa.Column("is_heavy_rain", sa.Boolean(), nullable=False),
        sa.UniqueConstraint("forecast_id", name="uq_verif_forecast_id"),
    )
    op.create_index("ix_verif_dist_target", "forecast_verifications", ["district_id", "target_date"])


def downgrade() -> None:
    op.drop_table("forecast_verifications")
    op.drop_table("forecast_records")
    op.drop_table("soil_moisture_observations")
    op.drop_table("district_twin_snapshots")
    op.drop_table("sync_runs")
    op.drop_table("scheduler_locks")
    op.drop_table("provider_health_events")
