import { z } from "zod";
import { ExportedLabelTemplateSchema, type PrintPage } from "$/types";

/**
 * Druckauftrag als Datei: Template und fertig ausgefüllte Seiten (samt Codes). Gerendert wird erst beim Druck,
 * dadurch passt die Auflösung zum dann verbundenen Drucker.
 */
export const PrintFileSchema = z.object({
  format: z.literal("waidlabel-print"),
  version: z.literal(1),
  created: z.string(),
  title: z.string(),
  template: z.object({ name: z.string(), label: ExportedLabelTemplateSchema }),
  pages: z
    .array(z.object({ variables: z.record(z.string(), z.string()), quantity: z.number().int().min(1).max(1000) }))
    .min(1)
    .max(1000),
});
export type PrintFile = z.infer<typeof PrintFileSchema>;

export const makePrintFile = (template: PrintFile["template"], pages: PrintPage[], now = new Date()): PrintFile => {
  const { thumbnailBase64: _thumbnail, ...label } = template.label;
  const first = pages[0]?.variables ?? {};
  return {
    format: "waidlabel-print",
    version: 1,
    created: now.toISOString(),
    title: first.bezeichnung || first.inhalt || template.name,
    template: { name: template.name, label },
    pages: pages.map(({ variables, quantity }) => ({ variables, quantity })),
  };
};

/** Fehlertext für die Anzeige statt technischer Details */
export const parsePrintFile = (text: string): PrintFile => {
  let raw: unknown;
  try {
    raw = JSON.parse(text);
  } catch {
    throw new Error("Das ist keine WaidLabel-Druckdatei");
  }
  if ((raw as { format?: unknown } | null)?.format !== "waidlabel-print") throw new Error("Das ist keine WaidLabel-Druckdatei");
  if ((raw as { version?: unknown }).version !== 1) throw new Error("Die Druckdatei stammt aus einer neueren WaidLabel-Version");
  const res = PrintFileSchema.safeParse(raw);
  if (!res.success) throw new Error("Die Druckdatei ist beschädigt");
  return res.data;
};

/** "WaidLabel-Druck_2026-12-30_Reh.json" */
export const printFileName = (file: PrintFile): string => {
  const name = file.title.replace(/[^\p{L}\p{N}]+/gu, "-").replace(/^-+|-+$/g, "").slice(0, 50);
  return `WaidLabel-Druck_${file.created.slice(0, 10)}${name ? `_${name}` : ""}.json`;
};

export const downloadPrintFile = (file: PrintFile): void => {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([JSON.stringify(file)], { type: "application/json" }));
  a.download = printFileName(file);
  a.click();
  // Safari braucht die Adresse noch für seine Rückfrage
  setTimeout(() => URL.revokeObjectURL(a.href), 60_000);
};
