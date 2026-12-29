import { describe, expect, it } from "vitest";
import { animalTitle, huntingYear, kgText, parseKg, sexOfType, suggestions } from "./stock";

describe("stock", () => {
  it("liest das Gewicht immer als kg", () => {
    expect(parseKg("12")).toBe(12000);
    expect(parseKg("12,5")).toBe(12500);
    expect(parseKg(" 12.45 KG ")).toBe(12450);
    for (const bad of ["", "0", "abc", "-3", "12 g"]) expect(parseKg(bad)).toBeNull();
    expect(kgText(12500)).toBe("12,5");
    expect(parseKg(kgText(1234567))).toBe(1234567);
    expect(kgText(null)).toBe("");
  });

  it("wechselt das Jagdjahr am 1. April", () => {
    expect(huntingYear("2026-03-31")).toBe("2025/26");
    expect(huntingYear("2026-04-01")).toBe("2026/27");
    expect(huntingYear("2099-12-01")).toBe("2099/00");
  });

  it("nennt das Geschlecht nur, wenn der Typ es offen lässt", () => {
    expect(sexOfType("Kitz")).toBeNull();
    expect(animalTitle({ species: "Reh", animal_type: "Schmalreh", sex: "w" })).toBe("Reh · Schmalreh");
    expect(animalTitle({ species: "Reh", animal_type: "Kitz", sex: "m" })).toBe("Reh · Kitz (männlich)");
    expect(animalTitle({ species: "Feldhase", animal_type: "", sex: null })).toBe("Feldhase");
  });

  it("schlägt Häufiges zuerst vor", () => {
    expect(suggestions(["B", "A", "", "B", "C"])).toEqual(["B", "A", "C"]);
  });
});
