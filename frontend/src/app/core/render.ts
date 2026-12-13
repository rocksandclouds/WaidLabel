import { CustomCanvas } from "$/fabric-object/custom_canvas";
import type { ExportedLabelTemplate } from "$/types";
import { canvasPreprocess } from "$/utils/canvas_preprocess";
import { applyPictograms } from "./pictograms";

/** Template mit Variablen rendern (wie niimblues Druckvorschau, ohne Nachbearbeitung) → PNG-Data-URL */
export const renderLabel = async (tpl: ExportedLabelTemplate, variables: Record<string, string>): Promise<string> => {
  await document.fonts.ready;
  const canvas = new CustomCanvas(undefined, {
    width: tpl.label.size.width,
    height: tpl.label.size.height,
  });
  try {
    canvas.setCustomBackground(false);
    canvas.setHighlightMirror(false);
    canvas.setLabelProps(tpl.label);
    await canvas.loadFromJSON(tpl.canvas);
    canvasPreprocess(canvas, variables);
    await applyPictograms(canvas, variables);
    await canvas.createMirroredObjects();
    canvas.renderAll();
    return canvas.toCanvasElement().toDataURL("image/png");
  } finally {
    canvas.dispose();
  }
};

/** Leeres Label in der gewünschten Größe (mm) und Auflösung (8 = 203 dpi, 11.81 = 300 dpi) */
export const blankLabel = (widthMm: number, heightMm: number, dpmm = 8): ExportedLabelTemplate => {
  let width = Math.round(widthMm * dpmm);
  // Druckkopf B1/B21/B1 Pro: max. 48 mm; Breite muss durch 8 teilbar sein
  width = Math.min(width, Math.floor(48 * dpmm));
  width -= width % 8;
  return {
    canvas: { version: "7.0.0", objects: [] },
    label: { printDirection: "top", size: { width, height: Math.round(heightMm * dpmm) }, dpmm },
  };
};

/** Vorschaubild (JPEG, max. `maxWidth` px breit) eines Templates mit Beispielwerten */
export const renderThumbnail = async (
  tpl: ExportedLabelTemplate,
  variables: Record<string, string>,
  maxWidth = 360,
): Promise<string> => {
  const url = await renderLabel(tpl, variables);
  const img = new Image();
  img.src = url;
  await img.decode();
  const scale = Math.min(1, maxWidth / img.width);
  const c = document.createElement("canvas");
  c.width = Math.round(img.width * scale);
  c.height = Math.round(img.height * scale);
  const ctx = c.getContext("2d")!;
  ctx.fillStyle = "#fff";
  ctx.fillRect(0, 0, c.width, c.height);
  ctx.imageSmoothingQuality = "high";
  ctx.drawImage(img, 0, 0, c.width, c.height);
  return c.toDataURL("image/jpeg", 0.85);
};
