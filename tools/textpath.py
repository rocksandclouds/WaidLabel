"""Text mit Josefin Sans (variable TTF) in SVG-Pfade umwandeln.

Benötigt fonttools (nur Werkzeug, nicht zur Laufzeit): .venv/bin/pip install fonttools
"""

from functools import lru_cache
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

FONT_FILE = Path(__file__).parent / "fonts" / "JosefinSans[wght].ttf"


@lru_cache
def font(weight: int) -> TTFont:
    f = TTFont(FONT_FILE)
    return instantiateVariableFont(f, {"wght": weight})


def text_path(text: str, size: float, weight: int = 700, tracking: float = 0.0) -> tuple[str, float, float]:
    """SVG-Pfad (Grundlinie bei y=0, Großbuchstabenhöhe nach oben), Breite, Versalhöhe."""
    f = font(weight)
    upm = f["head"].unitsPerEm
    scale = size / upm
    cmap = f.getBestCmap()
    gs = f.getGlyphSet()
    hmtx = f["hmtx"]
    pen = SVGPathPen(gs)
    x = 0.0
    for i, ch in enumerate(text):
        name = cmap[ord(ch)]
        tp = TransformPen(pen, (scale, 0, 0, -scale, x, 0))
        gs[name].draw(tp)
        x += hmtx[name][0] * scale
        if i < len(text) - 1:
            x += tracking * size
    cap = getattr(f["OS/2"], "sCapHeight", 0) * scale or size * 0.7
    return pen.getCommands(), x, cap
