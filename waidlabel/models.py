from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Stammdaten-Arten (master_items.kind)
MASTER_KINDS = ("species", "cut", "sausage_type", "sausage_style")
# Einsatzzweck eines Templates / Art eines Druckauftrags
LABEL_KINDS = ("meat", "sausage")
TEMPLATE_KINDS = (*LABEL_KINDS, "any")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class MasterItem(Base):
    """Stammdaten: Tierarten, Zuschnitte, Wurstsorten, Zubereitungen."""

    __tablename__ = "master_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(32), index=True)
    name: Mapped[str] = mapped_column(String(200))
    sort: Mapped[int] = mapped_column(Integer, default=0)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    # Kategorie für Zuschnitte (z. B. "Keule", "Rücken") zur Gruppierung der Schnellauswahl
    group: Mapped[str | None] = mapped_column(String(100), nullable=True)


class Recipe(Base):
    """Zutaten-Vorlage für Bratwurst (Sorte + Zubereitung → Zutatenliste)."""

    __tablename__ = "recipes"

    id: Mapped[int] = mapped_column(primary_key=True)
    sausage_type: Mapped[str] = mapped_column(String(200), default="")
    sausage_style: Mapped[str] = mapped_column(String(200), default="")
    ingredients: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class Template(Base):
    """Label-Template im niimblue-Format (`ExportedLabelTemplate`: canvas + label)."""

    __tablename__ = "templates"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(16), default="any")
    width_mm: Mapped[float | None] = mapped_column(nullable=True)
    height_mm: Mapped[float | None] = mapped_column(nullable=True)
    label: Mapped[dict] = mapped_column(JSON)
    thumbnail: Mapped[str | None] = mapped_column(Text, nullable=True)

    @property
    def dpi(self) -> int:
        """Auflösung, für die das Template gestaltet ist (aus label.label.dpmm, Standard 203)."""
        dpmm = (self.label or {}).get("label", {}).get("dpmm") or 8
        return round(dpmm * 25.4)

    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class PrintJob(Base):
    """Historie: ein Druckauftrag (Wizard-Eingaben), zum erneuten Drucken."""

    __tablename__ = "print_jobs"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(16), index=True)
    title: Mapped[str] = mapped_column(String(300), default="")
    template_id: Mapped[int | None] = mapped_column(
        ForeignKey("templates.id", ondelete="SET NULL"), nullable=True
    )
    template_name: Mapped[str] = mapped_column(String(200), default="")
    production_date: Mapped[str | None] = mapped_column(String(10), nullable=True)
    # Wizard-Daten, Aufbau siehe CLAUDE.md
    data: Mapped[dict] = mapped_column(JSON)
    label_count: Mapped[int] = mapped_column(Integer, default=0)
    reprint_of: Mapped[int | None] = mapped_column(
        ForeignKey("print_jobs.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class Setting(Base):
    """Einstellungen als Schlüssel/JSON-Wert (z. B. `business_fields`, `print_defaults`)."""

    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[dict | list | str | int | None] = mapped_column(JSON, nullable=True)
