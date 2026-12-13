"""Erzeugt die Logos (WaidLabel, WAIDFLEISCH, WAIDWURSCHT) als SVG mit Josefin Sans als Pfaden.

Schwarz/Weiß-tauglich: "WAID" dünn (300), Produktname fett (700).
Aufruf: .venv/bin/python tools/logos.py [OUTDIR]   (benötigt fonttools)
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from textpath import text_path  # noqa: E402

HERE = Path(__file__).parent
TRACK = 0.06  # Laufweite (em)


def svg(w: float, h: float, inner: str) -> str:
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:.1f} {h:.1f}" width="{w:.1f}" height="{h:.1f}">{inner}</svg>\n'


ROE_HEAD = (HERE / "roe-head.txt").read_text().strip()  # Box 48×48, schwarz/weiß


def icon_roe(height: float) -> tuple[str, float]:
    """Rehbock-Kopf im Profil (Lauscher, Gehörn mit Rose, Auge); sichtbare Box x 10..46, y 2..48."""
    k = height / 46
    return f'<g transform="scale({k:.3f}) translate(-10 -2)">{ROE_HEAD}</g>', 36 * k


def icon_fir(color: str, height: float) -> tuple[str, float]:
    """Tanne aus drei Stufen mit Stamm, Box 0..34 × 0..46."""
    k = height / 46
    inner = (
        f'<path d="M17 0 27 13h-5l9 12h-5l9 13H1l9-13H5l9-12H7z" fill="{color}"/>'
        f'<rect x="14" y="37" width="6" height="9" rx="1" fill="{color}"/>'
    )
    return f'<g transform="scale({k:.3f})">{inner}</g>', 35 * k


def wordmark(product: str, size: float, color_waid: str, color_prod: str) -> tuple[str, float, float]:
    """WAID (dünn) + PRODUKT (fett) direkt hintereinander; Grundlinie y=0."""
    d1, w1, cap = text_path("WAID", size, 300, TRACK)
    d2, w2, _ = text_path(product, size, 700, TRACK)
    gap = size * 0.12
    g = f'<path d="{d1}" fill="{color_waid}"/><g transform="translate({w1 + gap:.2f} 0)"><path d="{d2}" fill="{color_prod}"/></g>'
    return g, w1 + gap + w2, cap


def lockup_line(product: str, icon, size: float = 40) -> str:
    """Zeichen links, Wortmarke rechts (vertikal an der Versalhöhe ausgerichtet)."""
    wm, ww, cap = wordmark(product, size, "#000", "#000")
    isvg, iw, ih = icon
    h = max(ih, cap, size * 0.9)
    x = iw + size * 0.35
    inner = (
        f'<g transform="translate(0 {(h - ih) / 2:.2f})">{isvg}</g>'
        f'<g transform="translate({x:.2f} {(h + cap) / 2:.2f})">{wm}</g>'
    )
    return svg(x + ww + 1, h, inner)


def lockup_stacked(product: str, icon, size: float = 40, tagline: str = "AUS HEIMISCHER JAGD") -> str:
    """Zeichen oben, Wortmarke, darunter Unterzeile mit Linien."""
    wm, ww, cap = wordmark(product, size, "#000", "#000")
    isvg, iw, ih = icon
    td, tw, tcap = text_path(tagline, size * 0.32, 500, 0.18)
    width = max(ww, tw + size * 1.6)
    y_wm = ih + size * 0.35 + cap
    y_tag = y_wm + size * 0.45 + tcap
    line = size * 0.06
    lx = (width - tw) / 2
    inner = (
        f'<g transform="translate({(width - iw) / 2:.2f} 0)">{isvg}</g>'
        f'<g transform="translate({(width - ww) / 2:.2f} {y_wm:.2f})">{wm}</g>'
        f'<g transform="translate({lx:.2f} {y_tag:.2f})"><path d="{td}" fill="#000"/></g>'
        f'<rect x="0" y="{y_tag - tcap / 2 - line / 2:.2f}" width="{lx - size * 0.25:.2f}" height="{line:.2f}" fill="#000"/>'
        f'<rect x="{lx + tw + size * 0.25:.2f}" y="{y_tag - tcap / 2 - line / 2:.2f}" width="{width - lx - tw - size * 0.25:.2f}" height="{line:.2f}" fill="#000"/>'
    )
    return svg(width, y_tag + 1, inner)


def lockup_badge(product: str, icon_white, size: float = 40) -> str:
    """Schwarzer Balken, Zeichen und Schrift weiß."""
    wm, ww, cap = wordmark(product, size, "#fff", "#fff")
    isvg, iw, ih = icon_white
    pad = size * 0.4
    h = max(ih, cap, size * 0.9) + 2 * pad
    x = pad + iw + size * 0.35
    inner = (
        f'<rect width="{x + ww + pad:.2f}" height="{h:.2f}" rx="{size * 0.22:.2f}" fill="#000"/>'
        f'<g transform="translate({pad:.2f} {(h - ih) / 2:.2f})">{isvg}</g>'
        f'<g transform="translate({x:.2f} {(h + cap) / 2:.2f})">{wm}</g>'
    )
    return svg(x + ww + pad, h, inner)


APP_MARK = (HERE / "antler-paths.txt").read_text().strip()


def app_mark(green: str, antler: str, hole: str) -> str:
    """WaidLabel-Zeichen: Rehgehörn (mit Perlung) im Etikett, Box 64×64."""
    return (
        f'<path d="M8 8h37l15 24-15 24H8a6 6 0 0 1-6-6V14a6 6 0 0 1 6-6z" fill="{green}"/>'
        f'<circle cx="46.5" cy="32" r="3" fill="{hole}"/>'
        f'<g fill="{antler}" transform="translate(4.5 11) scale(.8)">{APP_MARK}</g>'
    )


def app_logos(out_docs: Path, out_frontend: Path) -> None:
    """WaidLabel-Schriftzug (App, Theme-Farben per CSS-Variablen) und Logo-Dateien für docs/."""
    wm, ww, cap = wordmark("LABEL", 40, "var(--wl-brown)", "var(--wl-green)")
    (out_frontend / "wordmark.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {ww + 1:.1f} {cap:.1f}" class="word" aria-label="WaidLabel">'
        f'<g transform="translate(0 {cap:.2f})">{wm}</g></svg>\n'
    )
    wm, ww, cap = wordmark("LABEL", 40, "#8f5f27", "#39582d")
    mark = app_mark("#39582d", "#efe2cf", "#ffffff")
    (out_docs / "logo.svg").write_text(svg(
        76 + ww + 2, 64, f"{mark}<g transform=\"translate(76 {32 + cap / 2:.2f})\">{wm}</g>"))
    (out_docs / "logo-stacked.svg").write_text(svg(
        ww + 2, 96 + cap + 4,
        f'<g transform="translate({(ww - 96) / 2:.2f} 0) scale(1.5)">{mark}</g>'
        f'<g transform="translate(1 {100 + cap:.2f})">{wm}</g>'))


def build(out: Path) -> dict[str, str]:
    """Produktlogos: Rehbock-Kopf + Schrift nebeneinander, ohne Rahmen/Unterzeile."""
    out.mkdir(parents=True, exist_ok=True)
    files = {}
    for product, key in (("FLEISCH", "waidfleisch"), ("WURSCHT", "waidwurscht")):
        files[f"{key}.svg"] = lockup_line(product, (*icon_roe(46), 46))
    for name, content in files.items():
        (out / name).write_text(content)
    return files


if __name__ == "__main__":
    root = HERE.parent
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else root / "waidlabel" / "logos")
    if len(sys.argv) == 1:
        app_logos(root / "docs", root / "frontend" / "src" / "app" / "components")
