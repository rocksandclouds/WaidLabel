"""Startdaten: Stammdaten, Beispiel-Rezept, Standard-Templates, Einstellungen.

Wird nur in eine leere Datenbank geschrieben (je Bereich), überschreibt nie Änderungen.
"""

import base64
import re
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import MasterItem, Setting, Template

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

SAUSAGE_TYPES = ["Reh", "Rotwild", "Damwild", "Wildschwein", "Biber", "Reh/Wildschwein"]

# Zubereitungen mit Rezept: Mengen in g je 1 kg Wurstmasse, None = ohne Mengenangabe (z. B. Gewürze).
# {sorte} wird im Wizard durch die Wurstsorte ersetzt. Die Mengen sind Beispiele und müssen an das
# eigene Rezept angepasst werden.
S, SPECK, SALZ = "{sorte}", "Schweinerückenspeck", "Speisesalz"
SAUSAGE_STYLES: list[tuple[str, list[tuple[str, float | None]]]] = [
    ("Klassisch (grob)", [(S, 600), (SPECK, 300), ("Trinkwasser", 80), (SALZ, 18), ("Gewürze", None), ("Dextrose", None)]),
    ("Fein", [(S, 550), (SPECK, 300), ("Trinkwasser", 130), (SALZ, 18), ("Gewürze", None), ("Phosphat", None)]),
    ("Nürnberger Art", [(S, 620), (SPECK, 360), (SALZ, 18), ("Gewürze (u. a. Majoran)", None)]),
    ("Nürnberger mit Gouda",
     [(S, 500), (SPECK, 250), ("Gouda (Milch)", 100), ("Milch", 50), (SALZ, 18), ("Gewürze", None), ("Phosphat", None)]),
    ("Chili-Cheese",
     [(S, 500), (SPECK, 250), ("Cheddar (Milch)", 100), ("Trinkwasser", 80), (SALZ, 18), ("Chili", None), ("Gewürze", None)]),
    ("Käse", [(S, 500), (SPECK, 300), ("Emmentaler (Milch)", 150), (SALZ, 18), ("Gewürze", None)]),
    ("Kräuter", [(S, 620), (SPECK, 340), ("Kräuter", 20), (SALZ, 18), ("Gewürze", None)]),
    ("Bärlauch", [(S, 600), (SPECK, 340), ("Bärlauch", 30), (SALZ, 18), ("Gewürze", None)]),
    ("Knoblauch", [(S, 620), (SPECK, 340), ("Knoblauch", 10), (SALZ, 18), ("Gewürze", None)]),
    ("Thüringer Art", [(S, 620), (SPECK, 360), (SALZ, 18), ("Gewürze (u. a. Kümmel, Majoran)", None)]),
    ("Pfeffer", [(S, 620), (SPECK, 340), ("Pfeffer", 20), (SALZ, 18), ("Gewürze", None)]),
]


def _recipe(rows: list[tuple[str, float | None]]) -> list[dict]:
    return [{"name": n, "grams": g} for n, g in rows]


# Startwerte je Bereich: (Gruppe, Name, Rezept)
MASTER_DEFAULTS: dict[str, list[tuple[str | None, str, list[dict] | None]]] = {
    "species": [(None, n, None) for n in SPECIES],
    "cut": [(g, n, None) for g, n in CUTS],
    "sausage_type": [(None, n, None) for n in SAUSAGE_TYPES],
    "sausage_style": [(None, n, _recipe(r)) for n, r in SAUSAGE_STYLES],
}

# Freie Felder für alle Labels (Platzhalter = key)
BUSINESS_FIELDS = [
    {"key": "betrieb", "label": "Betrieb / Erleger", "value": ""},
    {"key": "adresse", "label": "Adresse", "value": ""},
    {"key": "lagerung", "label": "Lagerhinweis", "value": "Bei max. +7 °C lagern"},
]

# Piktogramme: (Datei, Name, Suchbegriffe). Zuordnung über den längsten passenden Begriff,
# damit "Wildschwein" nicht als "Schwein" (Hausschwein) erkannt wird.
PICTOGRAMS = [
    ("reh.svg", "Reh", ["Reh", "Rehwild", "Rehbock"]),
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


def _label(width_px: int, height_px: int, objects: list[dict], direction: str = "top") -> dict:
    return {
        "canvas": {"version": FABRIC_VERSION, "objects": objects},
        "label": {"printDirection": direction, "size": {"width": width_px, "height": height_px}, "dpmm": DPMM},
    }


def meat_template() -> dict:
    """50×30 mm (Druckkopf 48 mm)."""
    w = 384 - 16
    return _label(384, 240, [
        _logo("waidfleisch.svg", 8, 34),
        _text("{piktogramme|8mm}", 8, 12, 110, left=384 - 8 - 110, align="right", autosize=False),
        _text("{tier}", 56, 38, w - 80, bold=True),
        _text("{teilstueck}", 102, 26, w),
        _text("{gewicht}", 140, 32, w, bold=True),
        _text("Produktionsdatum: {datum}", 196, 20, w),
    ])


def sausage_template() -> dict:
    w = 384 - 16
    return _label(384, 240, [
        _logo("waidwurscht.svg", 8, 32),
        _text("{bezeichnung}", 52, 26, w, bold=True),
        _text("{zubereitung}", 84, 20, w),
        _text("Zutaten: {zutaten}", 110, 15, w, autosize=False),
        _text("{piktogramme|4mm}", 168, 12, w, autosize=False),
        _text("Prod.: {datum}   {gewicht}", 208, 18, w),
    ])


# 50×70 mm quer: 70 mm lang, 48 mm bedruckbar; Druckrichtung "left" (Drucker läuft die 70 mm entlang)
QUER = (560, 384)


def meat_template_quer() -> dict:
    wd, ht = QUER
    w = wd - 28
    return _label(wd, ht, [
        _logo("waidfleisch.svg", 14, 52, left=14),
        _text("{piktogramme|14mm}", 14, 12, 120, left=wd - 14 - 120, align="right", autosize=False),
        _text("{tier}", 96, 60, w - 140, bold=True, left=14),
        _text("{teilstueck}", 166, 40, w, left=14),
        _text("{gewicht}", 222, 50, w, bold=True, left=14),
        _text("Produktionsdatum: {datum}", 318, 28, w, left=14),
    ], direction="left")


def sausage_template_quer() -> dict:
    wd, ht = QUER
    w = wd - 28
    return _label(wd, ht, [
        _logo("waidwurscht.svg", 14, 50, left=14),
        _text("{bezeichnung}", 82, 42, w, bold=True, left=14),
        _text("{zubereitung}", 132, 30, w, left=14),
        _text("Zutaten: {zutaten}", 174, 22, w, autosize=False, left=14),
        _text("{piktogramme|6mm}", 270, 14, w, autosize=False, left=14),
        _text("Prod.: {datum}   {gewicht}", 330, 26, w, left=14),
    ], direction="left")


DEFAULT_TEMPLATES = [
    ("Wildfleisch 50×30", "meat", 50, 30, meat_template()),
    ("Wildfleisch 50×70 quer", "meat", 70, 50, meat_template_quer()),
    ("Bratwurst 50×30", "sausage", 50, 30, sausage_template()),
    ("Bratwurst 50×70 quer", "sausage", 70, 50, sausage_template_quer()),
]


def restore_master(db: Session, kind: str) -> None:
    """Alle Stammdaten eines Bereichs durch die Startwerte ersetzen."""
    for item in db.scalars(select(MasterItem).where(MasterItem.kind == kind)):
        db.delete(item)
    db.flush()
    for i, (group, name, recipe) in enumerate(MASTER_DEFAULTS[kind]):
        db.add(MasterItem(kind=kind, name=name, group=group, recipe=recipe, sort=i * 10, active=True))
    db.commit()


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

    for kind, rows in MASTER_DEFAULTS.items():
        if not _empty(db, MasterItem, MasterItem.kind == kind):
            continue
        for i, (group, name, recipe) in enumerate(rows):
            db.add(MasterItem(kind=kind, name=name, group=group, recipe=recipe, sort=i * 10, active=True))
        added[kind] = len(rows)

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
