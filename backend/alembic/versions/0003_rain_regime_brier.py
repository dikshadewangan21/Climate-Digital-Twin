"""Add nullable rainfall regime and Brier score columns to forecast_verifications

Revision ID: 0003_rain_regime_brier
Revises: 0002_verification_baselines
Create Date: 2026-12-18
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0003_rain_regime_brier"
down_revision = "0002_verification_baselines"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("forecast_verifications", sa.Column("rain_regime", sa.String(length=24), nullable=True))
    op.add_column("forecast_verifications", sa.Column("rain_brier_15mm", sa.Float(), nullable=True))
    op.add_column("forecast_verifications", sa.Column("rain_brier_35mm", sa.Float(), nullable=True))
    op.add_column("forecast_verifications", sa.Column("rain_brier_64_5mm", sa.Float(), nullable=True))


def downgrade() -> None:
    op.drop_column("forecast_verifications", "rain_brier_64_5mm")
    op.drop_column("forecast_verifications", "rain_brier_35mm")
    op.drop_column("forecast_verifications", "rain_brier_15mm")
    op.drop_column("forecast_verifications", "rain_regime")
