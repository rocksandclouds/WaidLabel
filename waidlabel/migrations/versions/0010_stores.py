"""Lager je Benutzer mit Freigaben, Besitz und Privates in der Strecke

Vorhandenes kommt in ein Lager ohne Besitzer, das der erste Administrator übernimmt (access.main_store).

Revision ID: 0010
Revises: 0009
Create Date: 2027-01-01
"""
from alembic import op
import sqlalchemy as sa

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None

# nachträgliche Spalten ohne Fremdschlüssel: SQLite kann sie sonst nicht wieder entfernen
INDEXES = [("print_jobs", "user_id"), ("locations", "store_id"), ("stock_moves", "from_store"), ("stock_moves", "to_store")]


def _added() -> dict[str, list[sa.Column]]:
    return {
        "print_jobs": [sa.Column("user_id", sa.String(32), nullable=True)],
        "animals": [
            sa.Column("created_by", sa.String(32), nullable=True),
            sa.Column("private", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("place_private", sa.Boolean(), nullable=False, server_default=sa.false()),
        ],
        "animal_photos": [sa.Column("private", sa.Boolean(), nullable=False, server_default=sa.false())],
        "batches": [sa.Column("created_by", sa.String(32), nullable=True)],
        "stock_items": [sa.Column("created_by", sa.String(32), nullable=True)],
        "locations": [sa.Column("store_id", sa.Integer(), nullable=False, server_default="1")],
        "stock_moves": [
            sa.Column("from_store", sa.Integer(), nullable=True),
            sa.Column("to_store", sa.Integer(), nullable=True),
            sa.Column("by_id", sa.String(32), nullable=True),
            sa.Column("by_name", sa.String(100), nullable=False, server_default=""),
        ],
    }


def _placements(name: str, with_store: bool) -> None:
    store = [sa.Column("store_id", sa.Integer(), sa.ForeignKey("stores.id"), nullable=False)] if with_store else []
    op.create_table(
        name,
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("item_id", sa.Integer(), sa.ForeignKey("stock_items.id", ondelete="CASCADE"), nullable=False),
        *store,
        sa.Column("location_id", sa.Integer(), sa.ForeignKey("locations.id"), nullable=True),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("since", sa.String(10), nullable=False),
        *([sa.Column("version", sa.Integer(), nullable=False, server_default="1")] if with_store else []),
        sa.UniqueConstraint("item_id", *(["store_id"] if with_store else []), "location_id"),
    )


def upgrade() -> None:
    op.create_table(
        "stores",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("owner_id", sa.String(32), nullable=True, index=True),
        sa.Column("main", sa.Boolean(), nullable=False),
        sa.Column("share_all", sa.String(8), nullable=True),
    )
    op.create_table(
        "store_shares",
        sa.Column("store_id", sa.Integer(), sa.ForeignKey("stores.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("user_id", sa.String(32), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("level", sa.String(8), nullable=False),
    )
    op.create_table(
        "user_settings",
        sa.Column("user_id", sa.String(32), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("value", sa.JSON(), nullable=True),
    )
    con = op.get_bind()
    used = con.execute(sa.text("SELECT EXISTS (SELECT 1 FROM locations) OR EXISTS (SELECT 1 FROM stock_items)")).scalar()
    if used:
        con.execute(sa.text("INSERT INTO stores (id, name, owner_id, main) VALUES (1, 'Lager', NULL, 1)"))

    for table, columns in _added().items():
        for column in columns:
            op.add_column(table, column)
    for table, column in INDEXES:
        op.create_index(f"ix_{table}_{column}", table, [column])
    con.execute(sa.text("UPDATE stock_moves SET from_store = 1 WHERE action IN ('take', 'move')"))
    con.execute(sa.text("UPDATE stock_moves SET to_store = 1 WHERE action IN ('add', 'move')"))

    # neue Eindeutigkeit samt Lager: Tabelle neu aufbauen
    _placements("stock_placements_new", with_store=True)
    con.execute(sa.text(
        "INSERT INTO stock_placements_new (id, item_id, store_id, location_id, quantity, since)"
        " SELECT id, item_id, 1, location_id, quantity, since FROM stock_placements"
    ))
    op.drop_table("stock_placements")
    op.rename_table("stock_placements_new", "stock_placements")
    op.create_index("ix_stock_placements_item_id", "stock_placements", ["item_id"])
    op.create_index("ix_stock_placements_store_id", "stock_placements", ["store_id"])


def downgrade() -> None:
    con = op.get_bind()
    _placements("stock_placements_old", with_store=False)
    con.execute(sa.text(
        "INSERT INTO stock_placements_old (item_id, location_id, quantity, since)"
        " SELECT item_id, location_id, SUM(quantity), MIN(since) FROM stock_placements GROUP BY item_id, location_id"
    ))
    op.drop_table("stock_placements")
    op.rename_table("stock_placements_old", "stock_placements")
    op.create_index("ix_stock_placements_item_id", "stock_placements", ["item_id"])
    for table, column in INDEXES:
        op.drop_index(f"ix_{table}_{column}", table)
    for table, columns in _added().items():
        with op.batch_alter_table(table) as batch:
            for column in columns:
                batch.drop_column(column.name)
    for table in ("user_settings", "store_shares", "stores"):
        op.drop_table(table)
