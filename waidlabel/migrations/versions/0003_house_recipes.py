"""Hausrezepte Merguez, Nürnberger, Gyros, Feuerwurst in bestehende Installationen übernehmen

Neue Datenbanken bekommen sie über den Seed. Bestehende nur, wenn es den Namen noch nicht gibt.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-13
"""
import json

from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

# Stand 2026-12-13 (waidlabel.seed.HOUSE_STYLES), hier fest, damit spätere Seed-Änderungen die Migration nicht ändern
STYLES = [('Merguez',
  [{'name': '{sorte}', 'grams': 695.8, 'show_percent': True, 'label_group': None, 'fat_percent': None},
   {'name': 'Schweinerückenfett', 'grams': 167, 'show_percent': True, 'label_group': None, 'fat_percent': 85},
   {'name': 'Speisesalz', 'grams': 13.9, 'show_percent': False, 'label_group': None, 'fat_percent': None},
   {'name': 'Merguez-Gewürzmischung',
    'grams': 16.7,
    'show_percent': False,
    'label_group': 'Gewürze',
    'fat_percent': None},
   {'name': 'Chili', 'grams': 1.9, 'show_percent': False, 'label_group': 'Gewürze', 'fat_percent': None},
   {'name': 'Brauner Zucker', 'grams': 2.8, 'show_percent': False, 'label_group': None, 'fat_percent': None},
   {'name': 'Kutterhilfsmittel', 'grams': 4.5, 'show_percent': False, 'label_group': None, 'fat_percent': None},
   {'name': 'Trinkwasser (Eis)', 'grams': 27.8, 'show_percent': False, 'label_group': None, 'fat_percent': None},
   {'name': 'Milch', 'grams': 69.6, 'show_percent': True, 'label_group': None, 'fat_percent': None}]),
 ('Nürnberger',
  [{'name': '{sorte}', 'grams': 726.5, 'show_percent': True, 'label_group': None, 'fat_percent': None},
   {'name': 'Schweinerückenfett', 'grams': 174.4, 'show_percent': True, 'label_group': None, 'fat_percent': 85},
   {'name': 'Speisesalz', 'grams': 15.3, 'show_percent': False, 'label_group': None, 'fat_percent': None},
   {'name': 'Nürnberger Gewürzmischung',
    'grams': 6.5,
    'show_percent': False,
    'label_group': 'Gewürze',
    'fat_percent': None},
   {'name': 'Kutterhilfsmittel', 'grams': 4.6, 'show_percent': False, 'label_group': None, 'fat_percent': None},
   {'name': 'Milch', 'grams': 72.7, 'show_percent': True, 'label_group': None, 'fat_percent': None}]),
 ('Gyros',
  [{'name': '{sorte}', 'grams': 563.4, 'show_percent': True, 'label_group': None, 'fat_percent': None},
   {'name': 'Schweinerückenfett', 'grams': 185.9, 'show_percent': True, 'label_group': None, 'fat_percent': 85},
   {'name': 'Gyros-Gewürzmischung',
    'grams': 11.3,
    'show_percent': False,
    'label_group': 'Gewürze',
    'fat_percent': None},
   {'name': 'Speisesalz', 'grams': 4.2, 'show_percent': False, 'label_group': None, 'fat_percent': None},
   {'name': 'Kutterhilfsmittel', 'grams': 4.2, 'show_percent': False, 'label_group': None, 'fat_percent': None},
   {'name': 'Milch', 'grams': 90.1, 'show_percent': True, 'label_group': None, 'fat_percent': None},
   {'name': 'Cheddar (Milch)', 'grams': 140.8, 'show_percent': True, 'label_group': None, 'fat_percent': None}]),
 ('Feuerwurst',
  [{'name': '{sorte}', 'grams': 527, 'show_percent': True, 'label_group': None, 'fat_percent': None},
   {'name': 'Schweinerückenfett', 'grams': 218.7, 'show_percent': True, 'label_group': None, 'fat_percent': 85},
   {'name': 'Speisesalz', 'grams': 10.5, 'show_percent': False, 'label_group': None, 'fat_percent': None},
   {'name': 'Merguez-Gewürzmischung',
    'grams': 9.2,
    'show_percent': False,
    'label_group': 'Gewürze',
    'fat_percent': None},
   {'name': 'Chili', 'grams': 6.6, 'show_percent': False, 'label_group': 'Gewürze', 'fat_percent': None},
   {'name': 'Paprika Extra Rot', 'grams': 4, 'show_percent': False, 'label_group': 'Gewürze', 'fat_percent': None},
   {'name': 'Kutterhilfsmittel', 'grams': 4, 'show_percent': False, 'label_group': None, 'fat_percent': None},
   {'name': 'Brauner Zucker', 'grams': 4, 'show_percent': False, 'label_group': None, 'fat_percent': None},
   {'name': 'Milch', 'grams': 84.3, 'show_percent': True, 'label_group': None, 'fat_percent': None},
   {'name': 'Käse (Milch)', 'grams': 131.8, 'show_percent': True, 'label_group': None, 'fat_percent': None}])]


def upgrade() -> None:
    conn = op.get_bind()
    rows = conn.execute(sa.text("SELECT name, sort FROM master_items WHERE kind = 'sausage_style'")).fetchall()
    if not rows:
        return  # leere Datenbank: der Seed legt alle Zubereitungen an
    names = {r[0] for r in rows}
    first = min(r[1] for r in rows)
    new = [(n, r) for n, r in STYLES if n not in names]
    for i, (name, recipe) in enumerate(new):
        conn.execute(
            sa.text("INSERT INTO master_items (kind, name, sort, active, recipe) "
                    "VALUES ('sausage_style', :n, :s, 1, :r)"),
            {"n": name, "s": first - (len(new) - i) * 10, "r": json.dumps(recipe, ensure_ascii=False)},
        )


def downgrade() -> None:
    pass  # angelegte Rezepte bleiben (könnten inzwischen bearbeitet sein)
