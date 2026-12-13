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

/** Leeres Label in der gewünschten Größe (mm, 203 dpi) */
export const blankLabel = (widthMm: number, heightMm: number, dpmm = 8): ExportedLabelTemplate => {
  let width = Math.round(widthMm * dpmm);
  // Druckkopf B1/B21: max. 384 px (48 mm); Breite muss durch 8 teilbar sein
  width = Math.min(width, 384);
  width -= width % 8;
  return {
    canvas: { version: "7.0.0", objects: [] },
    label: { printDirection: "top", size: { width, height: Math.round(heightMm * dpmm) } },
  };
};
