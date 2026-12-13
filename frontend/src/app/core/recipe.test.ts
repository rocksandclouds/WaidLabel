import { describe, expect, it } from "vitest";
import {
  expandRecipe,
  fatContent,
  ingredientsFromAmounts,
  normalizeRecipe,
  totalForIngredient,
  ingredientsFromRecipe,
  parseAmount,
  recipeFromRows,
} from "./recipe";

describe("Mengen → Zutatenliste", () => {
  it("Beispiel: Reh/Wildschwein mit Gouda", () => {
    const rows = [
      { name: "Reh", grams: parseAmount("2 kg") },
      { name: "Wildschwein", grams: parseAmount("1kg") },
      { name: "Schweinespeck", grams: parseAmount("1,3 kg") },
      { name: "Milch", grams: parseAmount("400 g") },
      { name: "Speisesalz", grams: parseAmount("60g") },
      { name: "Gouda (Milch)", grams: parseAmount("1 kg") },
      { name: "Gewürze", grams: null },
      { name: "Phosphat", grams: null },
    ];
    expect(ingredientsFromAmounts(rows)).toBe(
      "35% Reh, 23% Schweinespeck, 17% Wildschwein, 17% Gouda (Milch), 7% Milch, 1% Speisesalz, Gewürze, Phosphat",
    );
  });

  it("kleine Anteile mit Nachkommastelle, leere Namen ignoriert", () => {
    const rows = [
      { name: "Reh", grams: 995 },
      { name: "Pfeffer", grams: 5 },
      { name: " ", grams: 100 },
    ];
    expect(ingredientsFromAmounts(rows)).toBe("99,5% Reh, 0,5% Pfeffer");
  });

  it("ohne Mengen bleibt die Reihenfolge", () => {
    expect(ingredientsFromAmounts([{ name: "A", grams: null }, { name: "B", grams: null }])).toBe("A, B");
  });
});

describe("Rezept je 1 kg", () => {
  const recipe = [
    { name: "{sorte}", grams: 500 },
    { name: "Schweinerückenspeck", grams: 250 },
    { name: "Speisesalz", grams: 18 },
    { name: "Gewürze", grams: null },
  ];

  it("rechnet auf die Gesamtmenge hoch, Mischsorten hälftig", () => {
    expect(expandRecipe(recipe, "Reh/Wildschwein", 4000)).toEqual([
      { name: "Reh", grams: 1000 },
      { name: "Wildschwein", grams: 1000 },
      { name: "Schweinerückenspeck", grams: 1000 },
      { name: "Speisesalz", grams: 72 },
      { name: "Gewürze", grams: null },
    ]);
    expect(expandRecipe(recipe, "Reh")[0]).toEqual({ name: "Reh", grams: 500 });
  });

  it("rechnet tatsächliche Mengen auf 1 kg zurück", () => {
    const rows = [
      { name: "Reh", grams: 3000 },
      { name: "Speck", grams: 1000 },
      { name: "Gewürze", grams: null },
    ];
    expect(recipeFromRows(rows, "Reh")).toEqual([
      { name: "{sorte}", grams: 750 },
      { name: "Speck", grams: 250 },
      { name: "Gewürze", grams: null },
    ]);
    // Mischsorte: Sorten-Zeilen werden zu {sorte} zusammengefasst
    expect(
      recipeFromRows(
        [
          { name: "Reh", grams: 2000 },
          { name: "Wildschwein", grams: 1000 },
          { name: "Speck", grams: 1000 },
        ],
        "Reh/Wildschwein",
      ),
    ).toEqual([
      { name: "{sorte}", grams: 750 },
      { name: "Speck", grams: 250 },
    ]);
  });

  it("normiert eingegebene Mengen auf 1 kg in ganzen Gramm", () => {
    const rows = normalizeRecipe([
      { name: "{sorte}", grams: 2500 },
      { name: "Rückenfett", grams: 600 },
      { name: "Salz", grams: 50 },
      { name: "Chili", grams: 7 },
      { name: "Muskat", grams: 1 },
      { name: "Gewürze", grams: null },
    ]);
    expect(rows.map((r) => r.grams)).toEqual([791, 190, 16, 2, 1, null]);
    expect(rows.reduce((s, r) => s + (r.grams ?? 0), 0)).toBe(1000);
    const none = [{ name: "A", grams: null }];
    expect(normalizeRecipe(none)).toBe(none);
  });

  it("hochgerechnete Mengen in ganzen Gramm", () => {
    expect(expandRecipe([{ name: "Salz", grams: 13.9 }, { name: "Muskat", grams: 0.3 }], "Reh")).toEqual([
      { name: "Salz", grams: 14 },
      { name: "Muskat", grams: 1 },
    ]);
  });

  it("Zutatenliste aus dem Rezept", () => {
    expect(ingredientsFromRecipe(recipe, "Reh")).toBe("65% Reh, 33% Schweinerückenspeck, 2% Speisesalz, Gewürze");
  });
});

describe("Label-Gruppen, Prozent-Flag, Fett", () => {
  const rows = [
    { name: "Reh", grams: 620 },
    { name: "Schweinerückenspeck", grams: 340, fat_percent: 85 },
    { name: "Speisesalz", grams: 18, show_percent: false },
    { name: "Majoran", grams: 3, show_percent: false, label_group: "Gewürze" },
    { name: "Pfeffer", grams: 2, show_percent: false, label_group: "Gewürze" },
    { name: "Phosphat", grams: null, show_percent: false },
  ];

  it("fasst Gruppen zusammen, ohne Prozent wo abgewählt", () => {
    expect(ingredientsFromAmounts(rows)).toBe("63% Reh, 35% Schweinerückenspeck, Speisesalz, Gewürze, Phosphat");
  });

  it("Gruppe wird nach summiertem Gewicht einsortiert", () => {
    const r = [
      { name: "A", grams: 10, label_group: "G" },
      { name: "B", grams: 15 },
      { name: "C", grams: 10, label_group: "G" },
    ];
    expect(ingredientsFromAmounts(r)).toBe("57% G, 43% B");
  });

  it("Fettgehalt aus Zeilen mit Fettanteil", () => {
    const fat = fatContent(rows)!;
    expect(fat.grams).toBeCloseTo(289);
    expect(fat.share).toBeCloseTo(289 / 983);
    expect(fatContent([{ name: "Reh", grams: 100 }])).toBeNull();
  });

  it("Flags bleiben bei Hoch- und Zurückrechnen erhalten", () => {
    const recipe = [
      { name: "{sorte}", grams: 600 },
      { name: "Speck", grams: 400, fat_percent: 85 },
      { name: "Majoran", grams: null, show_percent: false, label_group: "Gewürze" },
    ];
    const expanded = expandRecipe(recipe, "Reh", 2000);
    expect(expanded[1]).toEqual({ name: "Speck", grams: 800, fat_percent: 85 });
    expect(expanded[2]).toEqual({ name: "Majoran", grams: null, show_percent: false, label_group: "Gewürze" });
    expect(recipeFromRows(expanded, "Reh")).toEqual(recipe);
  });

  it("Gesamtmenge aus einer Zutat", () => {
    const perKg = expandRecipe([{ name: "{sorte}", grams: 500 }, { name: "Speck", grams: 500 }], "Reh");
    expect(totalForIngredient(perKg, 0, 2000)).toBe(4000);
    expect(totalForIngredient([{ name: "Gewürze", grams: null }], 0, 10)).toBeNull();
  });
});
