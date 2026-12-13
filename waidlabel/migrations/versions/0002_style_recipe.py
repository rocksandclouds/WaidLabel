"""Zubereitung: strukturiertes Rezept (Mengen je 1 kg) statt Zutatentext

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-13
"""
import json
import re

from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def _split(text: str) -> list[str]:
    """an Kommas trennen, nicht innerhalb von Klammern"""
    parts, depth, cur = [], 0, ""
    for ch in text:
        depth += (ch == "(") - (ch == ")")
        if ch == "," and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    parts.append(cur)
    return [p.strip() for p in parts if p.strip()]


def text_to_recipe(text: str | None) -> list[dict] | None:
    """"50% {sorte}, Speisesalz" → [{name: "{sorte}", grams: 500}, {name: "Speisesalz", grams: null}]"""
    if not text:
        return None
    rows = []
    for part in _split(text):
        m = re.match(r"^(\d+(?:[.,]\d+)?)\s*%\s*(.+)$", part)
        if m:
            rows.append({"name": m.group(2).strip(), "grams": round(float(m.group(1).replace(",", ".")) * 10, 1)})
        else:
            rows.append({"name": part, "grams": None})
    return rows


def upgrade() -> None:
    with op.batch_alter_table("master_items") as batch:
        batch.add_column(sa.Column("recipe", sa.JSON(), nullable=True))
    conn = op.get_bind()
    rows = conn.execute(sa.text("SELECT id, ingredients FROM master_items WHERE ingredients IS NOT NULL")).fetchall()
    for item_id, ingredients in rows:
        recipe = text_to_recipe(ingredients)
        conn.execute(
            sa.text("UPDATE master_items SET recipe = :r WHERE id = :i"),
            {"r": json.dumps(recipe, ensure_ascii=False) if recipe else None, "i": item_id},
        )
    with op.batch_alter_table("master_items") as batch:
        batch.drop_column("ingredients")


def downgrade() -> None:
    with op.batch_alter_table("master_items") as batch:
        batch.add_column(sa.Column("ingredients", sa.Text(), nullable=True))
    conn = op.get_bind()
    for item_id, recipe in conn.execute(sa.text("SELECT id, recipe FROM master_items WHERE recipe IS NOT NULL")).fetchall():
        rows = json.loads(recipe) if isinstance(recipe, str) else recipe
        text = ", ".join(f"{r['grams'] / 10:g}% {r['name']}" if r.get("grams") else r["name"] for r in rows)
        conn.execute(sa.text("UPDATE master_items SET ingredients = :t WHERE id = :i"), {"t": text, "i": item_id})
    with op.batch_alter_table("master_items") as batch:
        batch.drop_column("recipe")
