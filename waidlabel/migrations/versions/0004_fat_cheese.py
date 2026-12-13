"""Rückenfett/-speck mit 100 % Fett statt 85 %, Käse in den Hausrezepten ohne „(Milch)“

Ändert nur Werte, die noch dem bisherigen Standard entsprechen.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-13
"""
import json

from alembic import op
import sqlalchemy as sa

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

FAT_NAMES = {"Schweinerückenfett", "Schweinerückenspeck"}
HOUSE = {"Merguez", "Nürnberger", "Gyros", "Feuerwurst"}
CHEESE = {"Cheddar (Milch)": "Cheddar", "Käse (Milch)": "Käse"}


def upgrade() -> None:
    conn = op.get_bind()
    rows = conn.execute(sa.text(
        "SELECT id, name, recipe FROM master_items WHERE kind = 'sausage_style' AND recipe IS NOT NULL")).fetchall()
    for item_id, name, raw in rows:
        recipe = json.loads(raw) if isinstance(raw, str) else raw
        changed = False
        for r in recipe:
            if r.get("name") in FAT_NAMES and r.get("fat_percent") == 85:
                r["fat_percent"] = 100
                changed = True
            if name in HOUSE and r.get("name") in CHEESE:
                r["name"] = CHEESE[r["name"]]
                changed = True
        if changed:
            conn.execute(sa.text("UPDATE master_items SET recipe = :r WHERE id = :i"),
                         {"r": json.dumps(recipe, ensure_ascii=False), "i": item_id})


def downgrade() -> None:
    pass
