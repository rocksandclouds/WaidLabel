import * as fabric from "fabric";
import { CustomCanvas } from "$/fabric-object/custom_canvas";
import type { LabelKind } from "./types";

export interface Pictogram {
  name: string;
  keywords: string[];
  /** Bild als Data-URL (SVG/PNG) */
  data: string;
  /** Verwendung; fehlt = Wildfleisch und Bratwurst */
  kinds?: LabelKind[];
  /** Herkunft bei online übernommenen Bildern (Lizenzhinweis) */
  source?: PictogramSource;
}

export interface PictogramSource {
  site: string;
  author?: string;
  license?: string;
  url?: string;
}

const WILD_KINDS: LabelKind[] = ["meat", "sausage"];

export const pictogramKinds = (p: Pictogram): LabelKind[] => (p.kinds?.length ? p.kinds : WILD_KINDS);

/** Nur die Piktogramme einer Verwendung (Haushalt-Bilder wie „Salz“ nicht auf Bratwurst-Labels) */
export const pictogramsFor = (pictograms: Pictogram[], kind: LabelKind): Pictogram[] =>
  pictograms.filter((p) => pictogramKinds(p).includes(kind));

/** Variable, in der die Piktogramm-Bilder (JSON-Liste von Data-URLs) an das Rendering gehen */
export const PICTOGRAM_VAR = "__piktogramme";

const PLACEHOLDER_RX = /^\s*\{\s*piktogramme?\s*(?:\|\s*([\d.,]+)\s*(mm|px)?\s*)?\}\s*$/i;

/** Text in einzelne Bestandteile zerlegen ("50% Reh, 25% Speck" / "Reh/Wildschwein gemischt") */
const splitParts = (text: string): string[] =>
  text
    .split(/[,;/+&()]|\bund\b|\bmit\b/i)
    .map((s) => s.trim())
    .filter(Boolean);

/**
 * Passende Piktogramme zu einem Text finden. Je Bestandteil gewinnt der längste passende
 * Suchbegriff (z. B. "Wildschwein" vor "Schwein"); jedes Piktogramm erscheint nur einmal,
 * in der Reihenfolge des Textes.
 */
export const matchPictograms = (text: string, pictograms: Pictogram[]): Pictogram[] => {
  const result: Pictogram[] = [];
  for (const part of splitParts(text)) {
    const lower = part.toLocaleLowerCase("de");
    let best: Pictogram | null = null;
    let bestLen = 0;
    for (const p of pictograms) {
      for (const kw of p.keywords.length ? p.keywords : [p.name]) {
        const k = kw.trim().toLocaleLowerCase("de");
        if (k && lower.includes(k) && k.length > bestLen) {
          best = p;
          bestLen = k.length;
        }
      }
    }
    if (best && !result.includes(best)) result.push(best);
  }
  return result;
};

/**
 * SVGs ohne width/height haben im Browser keine feste Größe (Fabric zeichnet sie dann
 * abgeschnitten) – Größe aus der viewBox ergänzen.
 */
export const normalizeSvgDataUrl = (dataUrl: string): string => {
  const m = /^data:image\/svg\+xml(;base64)?,(.*)$/s.exec(dataUrl);
  if (!m) return dataUrl;
  const svg = m[1] ? new TextDecoder().decode(Uint8Array.from(atob(m[2]), (c) => c.charCodeAt(0))) : decodeURIComponent(m[2]);
  const tag = /<svg\b[^>]*>/i.exec(svg)?.[0];
  if (!tag || /\swidth\s*=/.test(tag)) return dataUrl;
  const vb = /viewBox\s*=\s*["']\s*[-\d.]+[\s,]+[-\d.]+[\s,]+([\d.]+)[\s,]+([\d.]+)/i.exec(tag);
  if (!vb) return dataUrl;
  const fixed = svg.replace(tag, tag.replace(/<svg/i, `<svg width="${vb[1]}" height="${vb[2]}"`));
  const bytes = new TextEncoder().encode(fixed);
  let bin = "";
  bytes.forEach((b) => (bin += String.fromCharCode(b)));
  return `data:image/svg+xml;base64,${btoa(bin)}`;
};

export const pictogramVariable = (pics: Pictogram[]): Record<string, string> => ({
  [PICTOGRAM_VAR]: JSON.stringify(pics.map((p) => p.data)),
});

/**
 * Textfelder mit {piktogramme} bzw. {piktogramme|9mm} / {piktogramme|60} durch die Bilder ersetzen.
 * Größe = Höhe der Piktogramme (Standard: Höhe des Textfelds); Breite und Ausrichtung vom Textfeld.
 */
export const applyPictograms = async (canvas: fabric.Canvas, variables: Record<string, string>): Promise<void> => {
  const dpmm = (canvas instanceof CustomCanvas ? canvas.getLabelProps().dpmm : undefined) ?? 8;
  const slots = canvas
    .getObjects()
    .filter((o): o is fabric.IText => o instanceof fabric.IText && PLACEHOLDER_RX.test(o.text ?? ""));
  if (slots.length === 0) return;

  let urls: string[] = [];
  try {
    urls = JSON.parse(variables[PICTOGRAM_VAR] ?? "[]");
  } catch {
    urls = [];
  }

  const images = await Promise.all(urls.map((u) => fabric.FabricImage.fromURL(u).catch(() => null)));

  for (const slot of slots) {
    const m = PLACEHOLDER_RX.exec(slot.text ?? "")!;
    const box = slot.getBoundingRect();
    let size = box.height;
    if (m[1]) {
      const n = parseFloat(m[1].replace(",", "."));
      size = m[2]?.toLowerCase() === "mm" ? n * dpmm : n;
    }
    canvas.remove(slot);

    const imgs = images.filter((i): i is fabric.FabricImage => i !== null);
    if (imgs.length === 0) continue;
    const gap = Math.round(size * 0.15);
    const maxWidth = Math.max(box.width, size);
    let s = size;
    if (imgs.length * s + (imgs.length - 1) * gap > maxWidth) {
      s = (maxWidth - (imgs.length - 1) * gap) / imgs.length;
    }
    const rowWidth = imgs.length * s + (imgs.length - 1) * gap;
    let x = box.left;
    if (slot.textAlign === "right") x = box.left + box.width - rowWidth;
    else if (slot.textAlign === "center") x = box.left + (box.width - rowWidth) / 2;

    for (const src of imgs) {
      const img = await src.clone();
      const scale = Math.min(s / (img.width || 1), s / (img.height || 1));
      img.set({
        originX: "left",
        originY: "top",
        left: x + (s - img.width * scale) / 2,
        top: box.top + (s - img.height * scale) / 2,
        scaleX: scale,
        scaleY: scale,
      });
      canvas.add(img);
      x += s + gap;
    }
  }
};
