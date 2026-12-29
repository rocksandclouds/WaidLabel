"""Lagerverwaltung: Bestand mit Codes, Mengen je Ort, Buchungen

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-30
"""
from alembic import op
import sqlalchemy as sa

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "stock_items",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(12), nullable=False, unique=True),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("data", sa.JSON(), nullable=False),
        sa.Column("produced_on", sa.String(10), nullable=False),
        sa.Column("animal_id", sa.Integer(), sa.ForeignKey("animals.id"), nullable=True),
        sa.Column("batch_id", sa.Integer(), sa.ForeignKey("batches.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    for col in ("kind", "animal_id", "batch_id"):
        op.create_index(f"ix_stock_items_{col}", "stock_items", [col])
    op.create_table(
        "stock_placements",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("item_id", sa.Integer(), sa.ForeignKey("stock_items.id", ondelete="CASCADE"), nullable=False),
        sa.Column("location_id", sa.Integer(), sa.ForeignKey("locations.id"), nullable=True),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("since", sa.String(10), nullable=False),
        sa.UniqueConstraint("item_id", "location_id"),
    )
    op.create_index("ix_stock_placements_item_id", "stock_placements", ["item_id"])
    op.create_table(
        "stock_moves",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("item_id", sa.Integer(), sa.ForeignKey("stock_items.id", ondelete="CASCADE"), nullable=False),
        sa.Column("action", sa.String(8), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("from_id", sa.Integer(), nullable=True),
        sa.Column("to_id", sa.Integer(), nullable=True),
        sa.Column("from_name", sa.String(100), nullable=False),
        sa.Column("to_name", sa.String(100), nullable=False),
        sa.Column("since", sa.String(10), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_stock_moves_item_id", "stock_moves", ["item_id"])


def downgrade() -> None:
    op.drop_table("stock_moves")
    op.drop_table("stock_placements")
    op.drop_table("stock_items")
