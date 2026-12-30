import { describe, expect, it } from "vitest";
import { makePrintFile, parsePrintFile, printFileName } from "./printFile";

const template = {
  name: "50×70",
  label: { canvas: { version: "6", objects: [] }, label: { printDirection: "left" as const, size: { width: 400, height: 560 } }, thumbnailBase64: "x" },
};
const pages = [{ variables: { bezeichnung: "Reh / Rücken", code: "AAAAAA" }, quantity: 2 }];

describe("Druckdatei", () => {
  it("übersteht Speichern und Laden, ohne Vorschaubild", () => {
    const file = makePrintFile(template, pages, new Date("2026-12-30T10:00:00Z"));
    const back = parsePrintFile(JSON.stringify(file));
    expect(back.pages).toEqual(pages);
    expect(back.template.label.label.size).toEqual({ width: 400, height: 560 });
    expect(back.template.label.thumbnailBase64).toBeUndefined();
    expect(printFileName(back)).toBe("WaidLabel-Druck_2026-12-30_Reh-Rücken.json");
  });

  it("lehnt andere und beschädigte Dateien verständlich ab", () => {
    const file = makePrintFile(template, pages);
    for (const bad of ["kein json", "null", "[]", JSON.stringify(template.label)]) expect(() => parsePrintFile(bad)).toThrow("keine WaidLabel-Druckdatei");
    expect(() => parsePrintFile(JSON.stringify({ ...file, version: 2 }))).toThrow("neueren");
    expect(() => parsePrintFile(JSON.stringify({ ...file, pages: [] }))).toThrow("beschädigt");
  });
});
