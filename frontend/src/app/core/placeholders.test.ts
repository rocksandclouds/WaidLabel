import { describe, expect, it } from "vitest";
import {
  formatDate, formatWeight, formatWeightKg, householdPages, meatPages, parseWeight, sausagePages, sausageTitle,
} from "./placeholders";
import { PICTOGRAM_VAR, type Pictogram } from "./pictograms";

describe("Gewicht", () => {
  it("formatiert g und kg", () => {
    expect(formatWeight(520)).toBe("520 g");
    expect(formatWeight(1240)).toBe("1,24 kg");
    expect(formatWeight(1000)).toBe("1 kg");
    expect(formatWeight(1245)).toBe("1,245 kg");
    expect(formatWeight(null)).toBe("");
    expect(formatWeightKg(885)).toBe("0,885 kg");
  });

  it("liest Eingaben", () => {
    expect(parseWeight("885")).toBe(885);
    expect(parseWeight("885 g")).toBe(885);
    expect(parseWeight("1,24 kg")).toBe(1240);
    expect(parseWeight("1,24")).toBe(1240);
    expect(parseWeight("1.240")).toBe(1240);
    expect(parseWeight("0.9kg")).toBe(900);
    expect(parseWeight("")).toBeNull();
    expect(parseWeight("abc")).toBeNull();
  });
});

describe("Platzhalter", () => {
  const fields = [{ key: "betrieb", label: "Betrieb", value: "Jagd Müller" }];

  it("Wildfleisch: ein Label je Zeile", () => {
    const pages = meatPages(
      {
        species: "Reh",
        items: [
          { cut: "Keule (mit Knochen)", weight_g: 1240, quantity: 1 },
          { cut: "  ", weight_g: 100, quantity: 1 },
          { cut: "Hackfleisch", weight_g: 900, quantity: 2 },
        ],
      },
      "2026-12-12",
      fields,
    );
    expect(pages).toHaveLength(2);
    expect(pages[0].variables).toMatchObject({
      tier: "Reh",
      teilstueck: "Keule (mit Knochen)",
      gewicht: "1,24 kg",
      datum: "12.12.2026",
      betrieb: "Jagd Müller",
      bezeichnung: "Reh – Keule (mit Knochen)",
    });
    expect(pages[1].quantity).toBe(2);
  });

  it("Bratwurst", () => {
    const [page] = sausagePages(
      {
        sausage_type: "Reh", sausage_style: "Chili-Cheese", title: "Reh-Bratwurst",
        ingredients: "50% Reh", weight: "", quantity: 12,
      },
      "2026-01-05",
      fields,
    );
    expect(page.quantity).toBe(12);
    expect(page.variables.zubereitung).toBe("Chili-Cheese");
    expect(page.variables.datum).toBe("05.01.2026");
  });

  it("Haushalt: ein Label je Zeile, nur Haushalt-Piktogramme", () => {
    const pics: Pictogram[] = [
      { name: "Hausschwein", keywords: ["Schwein", "Speck"], data: "data:schwein" },
      { name: "Salz", keywords: ["Salz"], data: "data:salz", kinds: ["household"] },
      { name: "Mehl", keywords: ["Mehl"], data: "data:mehl", kinds: ["household"] },
    ];
    const pages = householdPages(
      { items: [{ name: "Dinkelmehl", extra: "Type 630", quantity: 2 }, { name: " ", extra: "", quantity: 1 }, { name: "Speck-Salz", extra: "", quantity: 1 }] },
      fields,
      pics,
    );
    expect(pages).toHaveLength(2);
    expect(pages[0]).toMatchObject({ quantity: 2, variables: { inhalt: "Dinkelmehl", zusatz: "Type 630", bezeichnung: "Dinkelmehl Type 630" } });
    expect(JSON.parse(pages[0].variables[PICTOGRAM_VAR])).toEqual(["data:mehl"]);
    expect(JSON.parse(pages[1].variables[PICTOGRAM_VAR])).toEqual(["data:salz"]);
    // Bratwurst ignoriert Haushalt-Piktogramme ("Speisesalz")
    const [wurst] = sausagePages(
      { sausage_type: "Reh", sausage_style: "", title: "", ingredients: "Schweinespeck, Speisesalz", weight: "", quantity: 1 },
      "2026-01-05",
      fields,
      pics,
    );
    expect(JSON.parse(wurst.variables[PICTOGRAM_VAR])).toEqual(["data:schwein"]);
  });

  it("Bezeichnung und Datum", () => {
    expect(sausageTitle("Reh")).toBe("Reh-Bratwurst");
    expect(sausageTitle("Reh/Wildschwein gemischt")).toBe("Bratwurst (Reh/Wildschwein gemischt)");
    expect(formatDate("2026-12-01")).toBe("01.12.2026");
  });
});
