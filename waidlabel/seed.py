"""Startdaten: Stammdaten, Beispiel-Rezept, Standard-Templates, Einstellungen.

Wird nur in eine leere Datenbank geschrieben (je Bereich), überschreibt nie Änderungen.
"""

import base64
import re
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import Location, MasterItem, Setting, Template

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

# Zubereitungen mit Rezept: Mengen in g je 1 kg Wurstmasse, None = ohne Mengenangabe.
# {sorte} wird im Wizard durch die Wurstsorte ersetzt. Alle Mengen sind Beispiele und müssen an das eigene
# Rezept angepasst werden. Einzelgewürze werden auf dem Label unter "Gewürze" zusammengefasst.
S, SPECK, SALZ = "{sorte}", "Schweinerückenspeck", "Speisesalz"
SPECK_FETT = 100  # Rückenfett/-speck: praktisch reines Fett


def _r(name: str, grams: float | None, *, pct: bool = True, group: str | None = None,
       fat: float | None = None) -> dict:
    return {"name": name, "grams": grams, "show_percent": pct, "label_group": group, "fat_percent": fat}


def _spices(*items: tuple[str, float | None]) -> list[dict]:
    return [_r(n, g, pct=False, group="Gewürze") for n, g in items]


def _base(meat: float, speck: float, salz: float = 18) -> list[dict]:
    return [_r(S, meat), _r(SPECK, speck, fat=SPECK_FETT), _r(SALZ, salz, pct=False)]


FETT, KUTTER = "Schweinerückenfett", "Kutterhilfsmittel"


def _fat(grams: float) -> dict:
    return _r(FETT, grams, fat=SPECK_FETT)


# Hausrezepte (Originalmengen auf 1 kg Gesamtmasse umgerechnet, ganze Gramm, ml Milch = g)
HOUSE_STYLES: list[tuple[str, list[dict]]] = [
    ("Merguez", [_r(S, 694), _fat(167), _r(SALZ, 14, pct=False),
                 *_spices(("Merguez-Gewürzmischung", 17), ("Chili", 2)), _r("Brauner Zucker", 3, pct=False),
                 _r(KUTTER, 5, pct=False), _r("Trinkwasser (Eis)", 28, pct=False), _r("Milch", 70)]),
    ("Nürnberger", [_r(S, 726), _fat(174), _r(SALZ, 15, pct=False),
                    *_spices(("Nürnberger Gewürzmischung", 7)), _r(KUTTER, 5, pct=False), _r("Milch", 73)]),
    ("Gyros", [_r(S, 564), _fat(186), *_spices(("Gyros-Gewürzmischung", 11)), _r(SALZ, 4, pct=False),
               _r(KUTTER, 4, pct=False), _r("Milch", 90), _r("Cheddar", 141)]),
    ("Feuerwurst", [_r(S, 527), _fat(219), _r(SALZ, 10, pct=False),
                    *_spices(("Merguez-Gewürzmischung", 9), ("Chili", 7), ("Paprika Extra Rot", 4)),
                    _r(KUTTER, 4, pct=False), _r("Brauner Zucker", 4, pct=False), _r("Milch", 84),
                    _r("Käse", 132)]),
]

SAUSAGE_STYLES: list[tuple[str, list[dict]]] = [
    *HOUSE_STYLES,
    ("Klassisch (grob)", [*_base(600, 300), _r("Trinkwasser", 70, pct=False),
                          *_spices(("Pfeffer", 2.5), ("Muskat", 0.5), ("Knoblauch", 1)), _r("Dextrose", None, pct=False)]),
    ("Fein", [*_base(550, 300), _r("Trinkwasser", 120, pct=False),
              *_spices(("Pfeffer, weiß", 2), ("Macis", 0.5), ("Ingwer", 0.5)), _r("Phosphat", None, pct=False)]),
    ("Chili-Cheese", [*_base(500, 250), _r("Cheddar", 100), _r("Trinkwasser", 70, pct=False),
                      *_spices(("Chili", 3), ("Paprika, edelsüß", 3), ("Pfeffer", 1.5))]),
    ("Käse", [*_base(500, 300), _r("Emmentaler", 150), *_spices(("Pfeffer", 2), ("Muskat", 0.5))]),
    ("Kräuter", [*_base(620, 330), _r("Kräuter", 20), *_spices(("Pfeffer", 2))]),
    ("Bärlauch", [*_base(600, 340), _r("Bärlauch", 30), *_spices(("Pfeffer", 2))]),
    ("Knoblauch", [*_base(620, 340), _r("Knoblauch", 10), *_spices(("Pfeffer", 2), ("Majoran", 1))]),
    ("Thüringer Art", [*_base(620, 350), *_spices(("Kümmel", 2), ("Majoran", 2), ("Pfeffer", 2))]),
    ("Pfeffer", [*_base(620, 340), _r("Pfeffer, grob", 8, group="Gewürze", pct=False)]),
]


# Haushalt (Behälter, Dosen, Vorräte): (Gruppe, Name) – Gruppe gliedert die Schnellauswahl
HOUSEHOLD_ITEMS = [
    *(("Backen", n) for n in (
        "Mehl", "Dinkelmehl", "Vollkornmehl", "Zucker", "Brauner Zucker", "Puderzucker", "Vanillezucker",
        "Speisestärke", "Backpulver", "Natron", "Kakao", "Schokodrops")),
    *(("Vorrat", n) for n in (
        "Reis", "Basmatireis", "Risottoreis", "Nudeln", "Spaghetti", "Linsen", "Couscous", "Bulgur", "Grieß",
        "Semmelbrösel", "Popcorn-Mais")),
    *(("Frühstück", n) for n in ("Haferflocken", "Müsli", "Honig", "Kaffee", "Espresso", "Tee", "Kekse")),
    *(("Gewürze & Kräuter", n) for n in (
        "Salz", "Pfeffer", "Paprika edelsüß", "Chili", "Curry", "Zimt", "Muskat", "Kümmel", "Wildgewürz",
        "Oregano", "Basilikum", "Thymian", "Rosmarin", "Majoran", "Lorbeer", "Knoblauch")),
    *(("Nüsse & Saaten", n) for n in (
        "Mandeln", "Haselnüsse", "Walnüsse", "Sonnenblumenkerne", "Kürbiskerne", "Leinsamen", "Sesam")),
]

# Typen/Altersklassen erlegter Stücke: (Wildart = Gruppe, Name)
ANIMAL_TYPES = [
    *(("Reh", n) for n in ("Kitz", "Schmalreh", "Ricke", "Jährlingsbock", "Bock")),
    *((art, n) for art in ("Rotwild", "Damwild", "Sikawild")
      for n in ("Kalb", "Schmaltier", "Alttier", "Schmalspießer", "Hirsch")),
    *(("Muffelwild", n) for n in ("Lamm", "Schmalschaf", "Schaf", "Jährlingswidder", "Widder")),
    *(("Gamswild", n) for n in ("Kitz", "Jährling", "Geiß", "Bock")),
    *(("Wildschwein", n) for n in ("Frischling", "Überläufer", "Bache", "Keiler")),
]

# Lagerorte: (Name, Alterswarnung in Tagen)
LOCATIONS = [("Kühlschrank", 5), ("Gefriertruhe", 365)]

# Startwerte je Bereich: (Gruppe, Name, Rezept)
MASTER_DEFAULTS: dict[str, list[tuple[str | None, str, list[dict] | None]]] = {
    "species": [(None, n, None) for n in SPECIES],
    "cut": [(g, n, None) for g, n in CUTS],
    "sausage_type": [(None, n, None) for n in SAUSAGE_TYPES],
    "sausage_style": [(None, n, r) for n, r in SAUSAGE_STYLES],
    "household_item": [(g, n, None) for g, n in HOUSEHOLD_ITEMS],
    "animal_type": [(g, n, None) for g, n in ANIMAL_TYPES],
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
# Haushalt: eigene Piktogramme (kinds), damit z. B. "Salz" nicht auf Bratwurst-Labels erscheint
HOUSEHOLD_PICTOGRAMS = [
    ("haushalt-mehl.svg", "Mehl", ["Mehl", "Grieß", "Stärke"]),
    ("haushalt-getreide.svg", "Getreide", ["Getreide", "Hafer", "Müsli", "Dinkel", "Weizen", "Roggen", "Couscous", "Bulgur"]),
    ("haushalt-zucker.svg", "Zucker", ["Zucker"]),
    ("haushalt-backpulver.svg", "Backpulver", ["Backpulver", "Natron", "Hefe"]),
    ("haushalt-salz.svg", "Salz", ["Salz"]),
    ("haushalt-gewuerze.svg", "Gewürze", ["Gewürz", "Pfeffer", "Paprika", "Curry", "Zimt", "Muskat", "Kümmel"]),
    ("haushalt-kraeuter.svg", "Kräuter", ["Kräuter", "Oregano", "Basilikum", "Thymian", "Rosmarin", "Majoran",
                                          "Lorbeer", "Petersilie", "Schnittlauch"]),
    ("haushalt-chili.svg", "Chili", ["Chili", "Cayenne", "Peperoni"]),
    ("haushalt-knoblauch.svg", "Knoblauch", ["Knoblauch"]),
    ("haushalt-kaffee.svg", "Kaffee", ["Kaffee", "Espresso"]),
    ("haushalt-tee.svg", "Tee", ["Tee"]),
    ("haushalt-reis.svg", "Reis", ["Reis"]),
    ("haushalt-nudeln.svg", "Nudeln", ["Nudeln", "Pasta", "Spaghetti", "Penne", "Spätzle"]),
    ("haushalt-honig.svg", "Honig", ["Honig"]),
    ("haushalt-nuesse.svg", "Nüsse", ["Nuss", "Nüsse", "Mandel", "Cashew", "Pistazie", "Kerne", "Saaten", "Leinsamen", "Sesam"]),
    ("haushalt-kekse.svg", "Kekse", ["Kekse", "Plätzchen", "Cookies"]),
    ("haushalt-schokolade.svg", "Schokolade", ["Schoko", "Kakao", "Kuvertüre"]),
    ("haushalt-oel.svg", "Öl", ["Öl", "Oliven"]),
    ("haushalt-pilze.svg", "Pilze", ["Pilze", "Steinpilz", "Pfifferling", "Champignon"]),
    ("haushalt-mais.svg", "Mais", ["Mais", "Popcorn", "Polenta"]),
    ("haushalt-beeren.svg", "Beeren", ["Beeren", "Erdbeer", "Marmelade", "Konfitüre"]),
    ("haushalt-milch.svg", "Milch", ["Milch", "Sahne"]),
    ("haushalt-brot.svg", "Brot", ["Brot", "Semmelbrösel", "Paniermehl"]),
    ("haushalt-tomate.svg", "Tomate", ["Tomate"]),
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


def _pictograms(defs: list[tuple[str, str, list[str]]], kinds: list[str] | None = None) -> list[dict]:
    out = []
    for file, name, keywords in defs:
        data = base64.b64encode((PICTOGRAM_DIR / file).read_bytes()).decode()
        item = {"name": name, "keywords": keywords, "data": f"data:image/svg+xml;base64,{data}"}
        if kinds:
            item["kinds"] = kinds  # fehlt = Wildfleisch und Bratwurst
        out.append(item)
    return out


def household_pictograms() -> list[dict]:
    return _pictograms(HOUSEHOLD_PICTOGRAMS, ["household"])


def pictogram_assets() -> list[dict]:
    return _pictograms(PICTOGRAMS) + household_pictograms()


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


def _code_vertical(right: int, bottom: int, size: int, length: int, align: str = "left") -> dict:
    """Lager-Code hochkant (von unten nach oben) am rechten Rand; `length` = Platz in der Höhe."""
    # um 270° um die linke obere Ecke gedreht: left/top ist dann die linke untere Ecke
    text = _text("{code}", bottom, size, length, bold=True, left=right - round(size * 1.13), align=align)
    return {**text, "angle": 270}


def _qr(left: int, top: int, size: int) -> dict:
    """QR-Code mit Link zur Packung; {qr} setzt die Oberfläche aus Adresse und Code zusammen."""
    return {
        "type": "QRCode",
        "version": FABRIC_VERSION,
        "originX": "left",
        "originY": "top",
        "left": left,
        "top": top,
        "width": size,
        "height": size,
        "fill": "#ffffff",
        "stroke": "#000000",
        "text": "{qr}",
        "ecl": "M",
        "mode": "Byte",
        "qrVersion": 0,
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
        _text("{gewicht}", 138, 40, w - 40, bold=True),
        _text("Produktion: {datum}", 204, 22, w - 40),
        _code_vertical(384 - 6, 230, 24, 100),
    ])


def sausage_template() -> dict:
    w = 384 - 16
    return _label(384, 240, [
        _logo("waidwurscht.svg", 8, 32),
        _text("{gewicht}", 84, 20, 160, bold=True, left=384 - 8 - 160, align="right"),
        _text("{bezeichnung}", 52, 26, w, bold=True),
        _text("{zubereitung}", 84, 20, w - 170),
        _text("Zutaten: {zutaten}", 108, 14, w - 34, autosize=False),
        _text("{piktogramme|4mm}", 172, 12, w - 34, autosize=False),
        _text("Produktion: {datum}", 210, 20, w - 34),
        _code_vertical(384 - 6, 230, 24, 100),
    ])


# 50×70 mm quer: 70 mm lang, 48 mm bedruckbar; Druckrichtung "left" (Drucker läuft die 70 mm entlang)
QUER = (560, 384)
# Kantenlänge QR-Code: 15 mm, bei üblicher Adresslänge 0,5 mm je Modul
QR = 120
# rechts davon steht der Code hochkant; dazwischen bleibt der nötige weiße Rand
QR_LEFT = QUER[0] - 10 - 32 - 12 - QR


def meat_template_quer() -> dict:
    wd, ht = QUER
    w = wd - 28
    return _label(wd, ht, [
        _logo("waidfleisch.svg", 14, 52, left=14),
        _text("{piktogramme|14mm}", 14, 12, 120, left=wd - 14 - 120, align="right", autosize=False),
        _text("{tier}", 96, 60, w - 140, bold=True, left=14),
        _text("{teilstueck}", 166, 40, w, left=14),
        _text("{gewicht}", 230, 60, QR_LEFT - 30, bold=True, left=14),
        _text("Produktion: {datum}", 341, 28, QR_LEFT - 30, left=14),
        _qr(QR_LEFT, ht - 14 - QR, QR),
        _code_vertical(wd - 10, ht - 14, 28, QR, align="center"),
    ], direction="left")


def sausage_template_quer() -> dict:
    wd, ht = QUER
    w = wd - 28
    return _label(wd, ht, [
        _logo("waidwurscht.svg", 14, 50, left=14),
        _text("{gewicht}", 132, 30, 230, bold=True, left=wd - 14 - 230, align="right"),
        _text("{bezeichnung}", 82, 42, w, bold=True, left=14),
        _text("{zubereitung}", 132, 30, w - 240, left=14),
        _text("Zutaten: {zutaten}", 174, 20, w, autosize=False, left=14),
        _text("{piktogramme|6mm}", 274, 14, QR_LEFT - 30, autosize=False, left=14),
        _text("Produktion: {datum}", 341, 28, QR_LEFT - 30, left=14),
        _qr(QR_LEFT, ht - 14 - QR, QR),
        _code_vertical(wd - 10, ht - 14, 28, QR, align="center"),
    ], direction="left")


def household_template() -> dict:
    """50×30: Inhalt groß in der Mitte, Zusatz klein darunter, unten Abfüllung/MHD (nur wenn befüllt)."""
    w = 384 - 24
    return _label(384, 240, [
        _text("{inhalt}", 58, 72, w, bold=True, left=12, align="center"),
        _text("{zusatz}", 142, 28, w, left=12, align="center"),
        _text("{datumszeile}", 198, 22, w, left=12, align="center"),
    ])


def household_template_pictogram() -> dict:
    """50×30 mit Piktogramm links, unten Abfüllung/MHD (nur wenn befüllt)."""
    left = 12 + 136 + 12
    w = 384 - left - 12
    return _label(384, 240, [
        _text("{piktogramme|16mm}", 36, 12, 136, left=12, align="center", autosize=False),
        _text("{inhalt}", 62, 56, w, bold=True, left=left),
        _text("{zusatz}", 128, 26, w, left=left),
        _text("{datumszeile}", 198, 22, 384 - 24, left=12, align="center"),
    ])


DEFAULT_TEMPLATES = [
    ("Wildfleisch 50×30", "meat", 50, 30, meat_template()),
    ("Wildfleisch 50×70 quer", "meat", 70, 50, meat_template_quer()),
    ("Bratwurst 50×30", "sausage", 50, 30, sausage_template()),
    ("Bratwurst 50×70 quer", "sausage", 70, 50, sausage_template_quer()),
    ("Haushalt 50×30", "household", 50, 30, household_template()),
    ("Haushalt 50×30 mit Piktogramm", "household", 50, 30, household_template_pictogram()),
]

# Funktionen, die nach dem ersten Release dazukamen: in bestehende Installationen einmalig nachtragen
# (Setting "seeded" merkt sich, was schon angeboten wurde – Gelöschtes kommt nicht wieder).
FEATURE_TEMPLATES = {"household": [t for t in DEFAULT_TEMPLATES if t[1] == "household"]}
FEATURE_PICTOGRAMS = {"household": household_pictograms}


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

    fresh = _empty(db, Template)
    if fresh:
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

    fresh_pictograms = db.get(Setting, "assets_pictograms") is None
    seeded = db.get(Setting, "seeded")
    done = list(seeded.value) if seeded is not None else []
    for feature, templates in FEATURE_TEMPLATES.items():
        if feature in done:
            continue
        if not fresh:
            names = set(db.scalars(select(Template.name)))
            for name, kind, w, h, label in templates:
                if name not in names:
                    db.add(Template(name=name, kind=kind, width_mm=w, height_mm=h, label=label, is_default=True))
                    added["templates"] = added.get("templates", 0) + 1
        if not fresh_pictograms and feature in FEATURE_PICTOGRAMS:
            row = db.get(Setting, "assets_pictograms")
            have = {p.get("name") for p in row.value}
            extra = [p for p in FEATURE_PICTOGRAMS[feature]() if p["name"] not in have]
            if extra:
                row.value = [*row.value, *extra]
                added["pictograms"] = len(extra)
        done.append(feature)
    if "locations" not in done:
        if _empty(db, Location):
            for i, (name, days) in enumerate(LOCATIONS):
                db.add(Location(name=name, external=False, max_age_days=days, sort=i * 10, active=True))
            added["locations"] = len(LOCATIONS)
        done.append("locations")
    if seeded is None:
        db.add(Setting(key="seeded", value=done))
    else:
        seeded.value = done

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
