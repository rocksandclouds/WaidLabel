"""Strecke: Position des Erlegeorts (Karte)

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-30
"""
from alembic import op
import sqlalchemy as sa

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("animals", sa.Column("lat", sa.Float(), nullable=True))
    op.add_column("animals", sa.Column("lon", sa.Float(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("animals") as batch:
        batch.drop_column("lon")
        batch.drop_column("lat")
