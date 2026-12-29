from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Stammdaten-Arten (master_items.kind)
MASTER_KINDS = ("species", "cut", "sausage_type", "sausage_style", "household_item", "animal_type")
# Einsatzzweck eines Templates / Art eines Druckauftrags
LABEL_KINDS = ("meat", "sausage", "household")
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
    # Rezept je Zubereitung: [{name, grams}] bezogen auf 1 kg Wurstmasse; grams=None → ohne Menge (Gewürze);
    # {sorte} im Namen wird im Wizard durch die Wurstsorte ersetzt
    recipe: Mapped[list | None] = mapped_column(JSON, nullable=True)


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


class Animal(Base):
    """Erlegtes Stück (Strecke): Herkunft der Wildfleisch-Packungen."""

    __tablename__ = "animals"

    id: Mapped[int] = mapped_column(primary_key=True)
    species: Mapped[str] = mapped_column(String(200))
    # Geschlecht: "m", "w" oder unbekannt (NULL)
    sex: Mapped[str | None] = mapped_column(String(1), nullable=True)
    # Altersklasse/Typ (z. B. Kitz, Schmalreh, Jährlingsbock), Vorschläge aus Stammdaten `animal_type`
    animal_type: Mapped[str] = mapped_column(String(100), default="")
    harvested_on: Mapped[str] = mapped_column(String(10), index=True)
    hunter: Mapped[str] = mapped_column(String(200), default="")
    place: Mapped[str] = mapped_column(String(200), default="")
    # Gewicht aufgebrochen in g
    dressed_weight_g: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Batch(Base):
    """Wurst-Charge (ein Wursttag, kann mehrere Produkte enthalten)."""

    __tablename__ = "batches"

    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[int] = mapped_column(Integer, unique=True)
    produced_on: Mapped[str] = mapped_column(String(10), index=True)
    note: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Location(Base):
    """Lagerort (`external` = False) oder externer Empfänger ohne Bestandsführung (`external` = True)."""

    __tablename__ = "locations"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    external: Mapped[bool] = mapped_column(Boolean, default=False)
    # Alterswarnung nach so vielen Tagen (NULL = keine); bei externen Empfängern immer NULL
    max_age_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sort: Mapped[int] = mapped_column(Integer, default=0)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class Setting(Base):
    """Einstellungen als Schlüssel/JSON-Wert (z. B. `business_fields`, `print_defaults`)."""

    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[dict | list | str | int | None] = mapped_column(JSON, nullable=True)
