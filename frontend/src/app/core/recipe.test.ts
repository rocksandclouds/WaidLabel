import { describe, expect, it } from "vitest";
import { expandRecipe, ingredientsFromAmounts, ingredientsFromRecipe, parseAmount, recipeFromRows } from "./recipe";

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

  it("Zutatenliste aus dem Rezept", () => {
    expect(ingredientsFromRecipe(recipe, "Reh")).toBe("65% Reh, 33% Schweinerückenspeck, 2% Speisesalz, Gewürze");
  });
});
