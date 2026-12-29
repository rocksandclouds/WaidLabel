import { describe, expect, it } from "vitest";
import {
  ageText, animalTitle, huntingYear, isOverdue, kgText, parseKg, sameProduct, setPublicUrl, sexOfType, splitPlacements,
  suggestions, withCodes,
} from "./stock";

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

describe("Codes und Bestand", () => {
  const page = (quantity: number) => ({ quantity, variables: { tier: "Reh" } });

  it("gibt jeder Fleisch-Packung einen eigenen Code, Wurst teilt ihn sich", () => {
    setPublicUrl("https://waidlabel.example.de");
    const meat = withCodes([page(2), page(1)], ["AAAAAA", "BBBBBB", "CCCCCC"], "meat");
    expect(meat.map((p) => [p.quantity, p.variables.code])).toEqual([[1, "AAAAAA"], [1, "BBBBBB"], [1, "CCCCCC"]]);
    expect(meat[1].variables.qr).toBe("https://waidlabel.example.de/#/s/BBBBBB");
    const sausage = withCodes([page(20)], ["DDDDDD"], "sausage");
    expect(sausage).toHaveLength(1);
    expect([sausage[0].quantity, sausage[0].variables.code]).toEqual([20, "DDDDDD"]);
  });

  it("verteilt auf Orte, der Rest ist nicht eingelagert", () => {
    expect(splitPlacements(20, { 1: 9, 2: 11 })).toEqual([{ location_id: 1, quantity: 9 }, { location_id: 2, quantity: 11 }]);
    expect(splitPlacements(20, { 1: 9, 2: null })).toEqual([{ location_id: 1, quantity: 9 }, { location_id: null, quantity: 11 }]);
    expect(splitPlacements(5, { 1: 6 })).toBeNull();
  });

  it("warnt erst nach Ablauf der Frist und nie bei Externen", () => {
    const loc = { id: 1, name: "Kühlschrank", external: false, max_age_days: 5, sort: 0, active: true };
    const p = { location_id: 1, quantity: 1, since: "2026-12-25" };
    expect(isOverdue(p, loc, "2026-12-30")).toBe(false);
    expect(isOverdue(p, loc, "2026-12-31")).toBe(true);
    expect(isOverdue(p, { ...loc, external: true }, "2027-12-31")).toBe(false);
    expect(isOverdue(p, { ...loc, max_age_days: null }, "2027-12-31")).toBe(false);
    expect(isOverdue(p, undefined, "2027-12-31")).toBe(false);
    expect([ageText(0), ageText(1), ageText(59), ageText(200)]).toEqual(["heute", "1 Tag", "59 Tage", "6 Monate"]);
  });

  it("unterscheidet Produkte einer Charge auch nach Packungsgröße, nicht nach Zutaten", () => {
    const a = { sausage_type: "Reh", sausage_style: "Käse", title: "Reh-Bratwurst", ingredients: "x", weight: "4 Stück" };
    expect(sameProduct(a, { ...a, ingredients: "y" })).toBe(true);
    expect(sameProduct(a, { ...a, weight: "6 Stück" })).toBe(false);
  });
});
