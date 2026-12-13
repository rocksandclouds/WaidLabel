"""Startdaten: Stammdaten, Beispiel-Rezept, Standard-Templates, Einstellungen.

Wird nur in eine leere Datenbank geschrieben (je Bereich), überschreibt nie Änderungen.
"""

import base64
import re
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import MasterItem, Recipe, Setting, Template

SPECIES = [
    "Reh", "Rotwild", "Damwild", "Sikawild", "Muffelwild", "Gamswild", "Wildschwein",
    "Feldhase", "Wildkaninchen", "Fasan", "Wildente", "Wildgans", "Biber",
]

# (Gruppe, Name) – Gruppe steuert die Gliederung der Schnellauswahl
CUTS = [
    ("Keule", "Keule (mit Knochen)"),
    ("Keule", "Keule (ohne Knochen)"),
    ("Keule", "Oberschale"),
    ("Keule", "Unterschale"),
    ("Keule", "Nuss"),
    ("Keule", "Hüfte"),
    ("Keule", "Haxe"),
    ("Rücken", "Rücken (mit Knochen)"),
    ("Rücken", "Rücken (ausgelöst)"),
    ("Rücken", "Lachse"),
    ("Rücken", "Filet"),
    ("Rücken", "Kotelett"),
    ("Schulter", "Schulter (mit Knochen)"),
    ("Schulter", "Schulter (ohne Knochen)"),
    ("Sonstiges", "Hals"),
    ("Sonstiges", "Rippen / Bauch"),
    ("Sonstiges", "Gulasch"),
    ("Sonstiges", "Ragout"),
    ("Sonstiges", "Hackfleisch"),
    ("Sonstiges", "Bratwurstbrät"),
    ("Innereien", "Leber"),
    ("Innereien", "Herz"),
    ("Innereien", "Nieren"),
]

SAUSAGE_TYPES = ["Reh", "Rotwild", "Damwild", "Wildschwein", "Biber", "Reh/Wildschwein gemischt"]

SAUSAGE_STYLES = [
    "Klassisch (grob)", "Fein", "Nürnberger Art", "Nürnberger mit Gouda", "Chili-Cheese",
    "Käse", "Kräuter", "Bärlauch", "Knoblauch", "Thüringer Art", "Pfeffer",
]

RECIPES = [
    ("Reh", "Nürnberger mit Gouda",
     "50% Reh, 25% Schweinerückenspeck, 10% Gouda (Milch), 5% Milch, Speisesalz, Gewürze, Phosphat"),
]

# Freie Felder für alle Labels (Platzhalter = key)
BUSINESS_FIELDS = [
    {"key": "betrieb", "label": "Betrieb / Erleger", "value": ""},
    {"key": "adresse", "label": "Adresse", "value": ""},
    {"key": "lagerung", "label": "Lagerhinweis", "value": "Bei max. +7 °C lagern"},
]

# Piktogramme: (Datei, Name, Suchbegriffe). Zuordnung über den längsten passenden Begriff,
# damit "Wildschwein" nicht als "Schwein" (Hausschwein) erkannt wird.
PICTOGRAMS = [
    ("reh.svg", "Reh", ["Reh", "Rehwild"]),
    ("rotwild.svg", "Rotwild", ["Rotwild", "Hirsch", "Damwild", "Sikawild"]),
    ("wildschwein.svg", "Wildschwein", ["Wildschwein", "Schwarzwild", "Frischling", "Überläufer"]),
    ("hausschwein.svg", "Hausschwein", ["Schwein", "Speck", "Schweinefleisch"]),
    ("hase.svg", "Hase", ["Hase", "Feldhase", "Kaninchen"]),
    ("ente.svg", "Ente", ["Ente", "Wildente"]),
    ("gans.svg", "Gans", ["Gans", "Wildgans"]),
    ("biber.svg", "Biber", ["Biber"]),
    ("rind.svg", "Rind", ["Rind", "Kalb"]),
    ("schaf.svg", "Schaf", ["Schaf", "Lamm", "Muffel"]),
    ("gams.svg", "Gams", ["Gams", "Ziege"]),
]
PICTOGRAM_DIR = Path(__file__).parent / "pictograms"
# Produktlogos (erzeugt von tools/logos.py), als eigene Icons im Designer verfügbar
LOGO_DIR = Path(__file__).parent / "logos"
LOGOS = [
    ("waidfleisch.svg", "WAIDFLEISCH"),
    ("waidwurscht.svg", "WAIDWURSCHT"),
]


def logo_icons() -> list[dict]:
    """niimblue-Format für eigene Icons: {name, data: SVG-Quelltext}."""
    return [{"name": name, "data": (LOGO_DIR / file).read_text()} for file, name in LOGOS]


def pictogram_assets() -> list[dict]:
    out = []
    for file, name, keywords in PICTOGRAMS:
        data = base64.b64encode((PICTOGRAM_DIR / file).read_bytes()).decode()
        out.append({"name": name, "keywords": keywords, "data": f"data:image/svg+xml;base64,{data}"})
    return out


PRINT_DEFAULTS = {"density": 3, "labelType": 1, "printTaskName": None}

FONT = "Josefin Sans Variable"
FABRIC_VERSION = "7.0.0"
DPMM = 8  # 203 dpi (B1/B21/B3S)


def _text(text: str, top: int, size: int, width: int, *, bold: bool = False, left: int = 8,
          align: str = "left", autosize: bool = True) -> dict:
    return {
        "type": "Textbox",
        "version": FABRIC_VERSION,
        "originX": "left",
        "originY": "top",
        "left": left,
        "top": top,
        "width": width,
        "fill": "black",
        "text": text,
        "fontSize": size,
        "fontWeight": "bold" if bold else "normal",
        "fontFamily": FONT,
        "textAlign": align,
        "lineHeight": 1,
        "fontAutoSize": autosize,
        "splitByGrapheme": False,
    }


def _logo(file: str, top: int, height: float, left: int = 8) -> dict:
    """Logo als Bild-Objekt (SVG als Data-URL), auf die gewünschte Höhe skaliert."""
    svg = (LOGO_DIR / file).read_text()
    w, h = (float(v) for v in re.search(r'width="([\d.]+)" height="([\d.]+)"', svg).groups())
    scale = height / h
    return {
        "type": "Image",
        "version": FABRIC_VERSION,
        "originX": "left",
        "originY": "top",
        "left": left,
        "top": top,
        "width": w,
        "height": h,
        "scaleX": scale,
        "scaleY": scale,
        "src": "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode(),
        "crossOrigin": None,
    }


def _label(width_px: int, height_px: int, objects: list[dict]) -> dict:
    return {
        "canvas": {"version": FABRIC_VERSION, "objects": objects},
        "label": {"printDirection": "top", "size": {"width": width_px, "height": height_px}, "dpmm": DPMM},
    }


def meat_template(width_px: int, height_px: int) -> dict:
    w = width_px - 16
    s = width_px / 384
    pic = round(64 * s)  # Piktogramm oben rechts (Platz in px), Größe im Platzhalter in mm
    return _label(width_px, height_px, [
        _logo("waidfleisch.svg", 8, round(24 * s)),
        _text(f"{{piktogramme|{round(64 * s / DPMM)}mm}}", 8, 12, 110, left=width_px - 8 - 110, align="right", autosize=False),
        _text("{tier}", 42, round(40 * s), w - pic - 8, bold=True),
        _text("{teilstueck}", 88, round(28 * s), w),
        _text("{gewicht}", 124, round(44 * s), w, bold=True),
        _text("Produktionsdatum: {datum}", 182, round(20 * s), w),
        _text("{lagerung}", 210, round(17 * s), w),
    ])


def sausage_template(width_px: int, height_px: int) -> dict:
    w = width_px - 16
    s = width_px / 384
    return _label(width_px, height_px, [
        _logo("waidwurscht.svg", 8, round(22 * s)),
        _text("{bezeichnung}", 38, round(28 * s), w, bold=True),
        _text("{zubereitung}", 70, round(22 * s), w),
        _text("Zutaten: {zutaten}", 98, round(15 * s), w, autosize=False),
        _text("{piktogramme|4mm}", 152, 12, w, autosize=False),
        _text("Prod.: {datum}   {gewicht}", 190, round(18 * s), w),
        _text("{lagerung}", 214, round(15 * s), w),
    ])


DEFAULT_TEMPLATES = [
    ("Wildfleisch 50×30", "meat", 50, 30, meat_template(384, 240)),
    ("Wildfleisch 40×30", "meat", 40, 30, meat_template(320, 240)),
    ("Bratwurst 50×30", "sausage", 50, 30, sausage_template(384, 240)),
    ("Bratwurst 40×30", "sausage", 40, 30, sausage_template(320, 240)),
]


def restore_default_templates(db: Session) -> int:
    """Standard-Templates auf Auslieferungszustand setzen (gleichnamige ersetzen, fehlende anlegen)."""
    count = 0
    for name, kind, w, h, label in DEFAULT_TEMPLATES:
        tpl = db.scalar(select(Template).where(Template.name == name).order_by(Template.id))
        if tpl is None:
            tpl = Template(name=name)
            db.add(tpl)
        tpl.kind, tpl.width_mm, tpl.height_mm, tpl.label = kind, w, h, label
        tpl.thumbnail = None
        tpl.is_default = True
        count += 1
    db.commit()
    return count


def _empty(db: Session, model, *where) -> bool:
    return db.scalar(select(func.count()).select_from(model).where(*where)) == 0


def seed(db: Session) -> dict[str, int]:
    """Füllt leere Bereiche mit Startdaten. Gibt die Anzahl neuer Einträge je Bereich zurück."""
    added: dict[str, int] = {}

    def master(kind: str, rows: list[tuple[str | None, str]]) -> None:
        if not _empty(db, MasterItem, MasterItem.kind == kind):
            return
        for i, (group, name) in enumerate(rows):
            db.add(MasterItem(kind=kind, name=name, group=group, sort=i * 10, active=True))
        added[kind] = len(rows)

    master("species", [(None, n) for n in SPECIES])
    master("cut", CUTS)
    master("sausage_type", [(None, n) for n in SAUSAGE_TYPES])
    master("sausage_style", [(None, n) for n in SAUSAGE_STYLES])

    if _empty(db, Recipe):
        for st, style, ingredients in RECIPES:
            db.add(Recipe(sausage_type=st, sausage_style=style, ingredients=ingredients))
        added["recipes"] = len(RECIPES)

    if _empty(db, Template):
        for name, kind, w, h, label in DEFAULT_TEMPLATES:
            db.add(Template(name=name, kind=kind, width_mm=w, height_mm=h, label=label, is_default=True))
        added["templates"] = len(DEFAULT_TEMPLATES)
    else:
        # Nie bearbeitete Standard-Templates (is_default) auf die aktuelle Fassung bringen
        current = {name: label for name, _kind, _w, _h, label in DEFAULT_TEMPLATES}
        updated = 0
        for tpl in db.scalars(select(Template).where(Template.is_default.is_(True))):
            if tpl.name in current and tpl.label != current[tpl.name]:
                tpl.label = current[tpl.name]
                tpl.thumbnail = None  # alte Vorschau passt nicht mehr
                updated += 1
        if updated:
            added["templates_updated"] = updated

    for key, value in (
        ("business_fields", BUSINESS_FIELDS),
        ("print_defaults", PRINT_DEFAULTS),
        ("assets_pictograms", pictogram_assets),
        ("assets_icons", logo_icons),
    ):
        if db.get(Setting, key) is None:
            db.add(Setting(key=key, value=value() if callable(value) else value))
            added[f"setting:{key}"] = 1

    db.commit()
    return added
