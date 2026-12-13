import { describe, expect, it } from "vitest";
import { ingredientsFromAmounts, parseAmount, rowsFromTemplate } from "./recipe";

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

describe("Zeilen aus der Vorlage", () => {
  it("teilt Mischsorten auf und entfernt Prozente", () => {
    const rows = rowsFromTemplate(
      "50% {sorte}, 25% Schweinerückenspeck, 10% Gouda (Milch), Speisesalz, Gewürze (u. a. Majoran, Kümmel)",
      "Reh/Wildschwein",
    );
    expect(rows.map((r) => r.name)).toEqual([
      "Reh",
      "Wildschwein",
      "Schweinerückenspeck",
      "Gouda (Milch)",
      "Speisesalz",
      "Gewürze (u. a. Majoran, Kümmel)",
    ]);
    expect(rows.every((r) => r.grams === null)).toBe(true);
  });
});
