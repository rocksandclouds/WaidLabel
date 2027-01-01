import { describe, expect, it } from "vitest";
import {
  ageRange, ageText, animalTitle, givenBy, groupStock, huntingYear, isGone, isOverdue, kgText, parseKg, placeGroups, placementText, sameProduct, setPublicUrl, sexOfType, splitPlacements,
  suggestions, withCodes, type StockRow,
} from "./stock";
import type { StorageLocation, StoreLevel } from "./types";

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
    const loc = { id: 1, name: "Kühlschrank", external: false, max_age_days: 5, sort: 0, active: true, store_id: 1, store_name: "", owner: "", level: "own" as const, can_put: true };
    const p = { location_id: 1, quantity: 1, since: "2026-12-25" };
    expect(isOverdue(p, loc, "2026-12-30")).toBe(false);
    expect(isOverdue(p, loc, "2026-12-31")).toBe(true);
    expect(isOverdue(p, { ...loc, external: true }, "2027-12-31")).toBe(false);
    expect(isOverdue(p, { ...loc, max_age_days: null }, "2027-12-31")).toBe(false);
    expect(isOverdue(p, undefined, "2027-12-31")).toBe(false);
    expect([0, 30, 31, 59, 200, 365].map(ageText)).toEqual(["< 1 Monat", "< 1 Monat", "1 Monat", "1 Monat", "6 Monate", "12 Monate"]);
  });

  it("unterscheidet Produkte einer Charge auch nach Packungsgröße, nicht nach Zutaten", () => {
    const a = { sausage_type: "Reh", sausage_style: "Käse", title: "Reh-Bratwurst", ingredients: "x", weight: "4 Stück" };
    expect(sameProduct(a, { ...a, ingredients: "y" })).toBe(true);
    expect(sameProduct(a, { ...a, weight: "6 Stück" })).toBe(false);
  });
});

it("fasst die Lagerdauer als Spanne zusammen", () => {
  expect(ageRange([65, 70])).toBe("2 Monate");
  expect(ageRange([239, 3, 58])).toBe("< 1 – 7 Monate");
  expect(ageRange([65, 239])).toBe("2 – 7 Monate");
  expect(ageRange([0, 35])).toBe("< 1 – 1 Monat");
});

it("erkennt, was nicht mehr im eigenen Lager liegt", () => {
  const locs = [{ id: 1, external: false }, { id: 2, external: true }] as unknown as StorageLocation[];
  const at = (...ids: (number | null)[]) => ids.map((location_id) => ({ location_id, quantity: 1, since: "2026-12-30" }));
  expect([at(), at(2)].map((p) => isGone(p, locs))).toEqual([true, true]);
  expect([at(1), at(1, 2), at(null)].map((p) => isGone(p, locs))).toEqual([false, false, false]);
});

describe("groupStock", () => {
  const locs = [
    { id: 2, name: "Truhe", external: false, max_age_days: null, active: true },
    { id: 1, name: "Kühlschrank", external: false, max_age_days: null, active: true },
  ] as unknown as StorageLocation[];
  let id = 0;
  const row = (kind: "meat" | "sausage", a: string, b: string, weight_g: number, location_id: number | null, quantity = 1, since = "2026-12-01") =>
    ({
      item: {
        id: ++id, kind, title: kind === "meat" ? `${a} – ${b}` : b,
        data: kind === "meat" ? { species: a, cut: b, weight_g } : { sausage_type: a, sausage_style: "", title: b, weight: "6 Stück" },
      },
      p: { location_id, quantity, since }, loc: locs.find((l) => l.id === location_id), days: 0, overdue: false,
    }) as unknown as StockRow;
  const rows = [
    row("sausage", "Reh", "Nürnberger", 0, 2, 9),
    row("meat", "Wildschwein", "Filet", 400, 2),
    row("meat", "Reh", "Oberschale", 900, 2),
    row("meat", "Reh", "Oberschale", 800, 1, 1, "2026-05-01"),
    row("meat", "Reh", "Filet", 300, null),
  ];

  it("nach Wildart, Wurst am Ende, gleiche Teilstücke in einer Box", () => {
    const s = groupStock(rows, "species", locs);
    expect(s.map((x) => [x.title, x.count, x.grams])).toEqual([["Reh", 3, 2000], ["Wildschwein", 1, 400], ["Wildbratwurst", 9, 0]]);
    expect(s[0].tiles.map((t) => [t.name, t.count, t.grams])).toEqual([["Filet", 1, 300], ["Oberschale", 2, 1700]]);
    expect(s[0].tiles[1].rows[0].p.since).toBe("2026-05-01");
  });

  it("nach Lagerort in deren Reihenfolge, nicht Eingelagertes am Ende", () => {
    const s = groupStock(rows, "location", locs);
    expect(s.map((x) => [x.title, x.count])).toEqual([["Truhe", 11], ["Kühlschrank", 1], ["Nicht eingelagert", 1]]);
    expect(new Set(s.flatMap((x) => x.tiles.map((t) => t.key))).size).toBe(5);
  });
});

describe("mehrere Lager", () => {
  const loc = (id: number, name: string, store_id = 1, store_name = "", level: StoreLevel = "own", more = {}): StorageLocation => ({
    id, name, store_id, store_name, level, owner: store_name.replace("Lager ", ""), can_put: level !== "view", external: false, max_age_days: null, sort: 0, active: true, ...more,
  });
  const locs = [
    loc(1, "Truhe"), loc(2, "Alt", 1, "", "own", { active: false }), loc(3, "Haken", 5, "Wildkammer", "take"),
    loc(4, "Keller", 6, "Lager Max", "view"), loc(9, "Freund", 1, "", "own", { external: true }),
    loc(-5, "nicht eingelagert", 5, "Wildkammer", "take"), loc(-6, "nicht eingelagert", 6, "Lager Max", "view", { can_put: true }),
    loc(-7, "nicht eingelagert", 7, "Lager Anna", "give"),
  ];

  it("gliedert die Ziele und lässt aus, wo nichts hin darf", () => {
    expect(placeGroups(locs).map((g) => [g.kind, g.label, g.places.map((p) => p.name)])).toEqual([
      ["main", "", ["Truhe"]], ["store", "Wildkammer", ["Haken", "nicht eingelagert"]], ["external", "Extern", ["Freund"]],
      ["give", "An andere übergeben", ["Max", "Anna"]],
    ]);
    expect(placeGroups(locs, 2)[0].places.map((p) => p.id)).toEqual([1, 2]);
  });

  it("nennt fremde Lager und was dort nicht einsehbar ist", () => {
    const placements = [1, 3, -6, null].map((location_id) => ({ location_id, quantity: 1, since: "2026-12-30" }));
    expect(placementText({ placements, elsewhere: 2 }, locs)).toBe(
      "1 × Truhe, 1 × Wildkammer: Haken, 1 × Lager Max: nicht eingelagert, 1 × nicht eingelagert, 2 × bei anderen",
    );
    expect(placementText({ placements: [], elsewhere: 0 }, locs)).toBe("alles entnommen");
  });

  it("zählt Erhaltenes je Person", () => {
    const p = (quantity: number, given_by: string) => ({ location_id: null, quantity, since: "2026-12-30", given_by });
    expect(givenBy([{ placements: [p(2, "Max"), p(1, "")] }, { placements: [p(3, "Max"), p(1, "Anna")] }])).toEqual([["Max", 5], ["Anna", 1]]);
  });

  it("verteilt auch an andere (negative Nummer)", () => {
    expect(splitPlacements(5, { [-7]: 2 })).toEqual([{ location_id: -7, quantity: 2 }, { location_id: null, quantity: 3 }]);
  });
});
