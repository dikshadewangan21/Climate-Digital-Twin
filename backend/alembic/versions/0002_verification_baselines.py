"""Add baseline error comparison columns (persistence, seasonal climatology) and pinball loss to forecast_verifications

Revision ID: 0002_verification_baselines
Revises: 0001_digital_twin_tables
Create Date: 2026-12-18
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0002_verification_baselines"
down_revision = "0001_digital_twin_tables"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("forecast_verifications", sa.Column("persistence_tmax_abs_err", sa.Float(), nullable=True))
    op.add_column("forecast_verifications", sa.Column("persistence_rain_abs_err", sa.Float(), nullable=True))
    op.add_column("forecast_verifications", sa.Column("climatology_tmax_abs_err", sa.Float(), nullable=True))
    op.add_column("forecast_verifications", sa.Column("climatology_rain_abs_err", sa.Float(), nullable=True))
    op.add_column("forecast_verifications", sa.Column("tmax_pinball_mean", sa.Float(), nullable=True))


def downgrade() -> None:
    op.drop_column("forecast_verifications", "tmax_pinball_mean")
    op.drop_column("forecast_verifications", "climatology_rain_abs_err")
    op.drop_column("forecast_verifications", "climatology_tmax_abs_err")
    op.drop_column("forecast_verifications", "persistence_rain_abs_err")
    op.drop_column("forecast_verifications", "persistence_tmax_abs_err")
