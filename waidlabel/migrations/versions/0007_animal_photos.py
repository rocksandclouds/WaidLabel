"""Strecke: Erlegerfotos

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-30
"""
from alembic import op
import sqlalchemy as sa

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "animal_photos",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("animal_id", sa.Integer(), sa.ForeignKey("animals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(32), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_animal_photos_animal_id", "animal_photos", ["animal_id"])


def downgrade() -> None:
    op.drop_table("animal_photos")
