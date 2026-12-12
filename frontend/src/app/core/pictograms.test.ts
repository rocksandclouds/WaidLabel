import { describe, expect, it } from "vitest";
import { matchPictograms, normalizeSvgDataUrl, type Pictogram } from "./pictograms";

const pic = (name: string, keywords: string[]): Pictogram => ({ name, keywords, data: `data:${name}` });
const PICS = [
  pic("Reh", ["Reh", "Rehwild"]),
  pic("Wildschwein", ["Wildschwein", "Schwarzwild"]),
  pic("Hausschwein", ["Schwein", "Speck"]),
  pic("Rind", ["Rind"]),
];
const names = (text: string) => matchPictograms(text, PICS).map((p) => p.name);

describe("Piktogramme", () => {
  it("erkennt Zutaten in Reihenfolge, längster Begriff gewinnt", () => {
    expect(names("30% Reh, 30% Wildschwein, 30% Schweinerückenspeck, Speisesalz, Gewürze, Phosphat")).toEqual([
      "Reh",
      "Wildschwein",
      "Hausschwein",
    ]);
  });

  it("jedes Piktogramm nur einmal", () => {
    expect(names("50% Reh, 20% Schweinebauch, 10% Speck")).toEqual(["Reh", "Hausschwein"]);
  });

  it("Tierart und gemischte Sorten", () => {
    expect(names("Reh/Wildschwein gemischt")).toEqual(["Reh", "Wildschwein"]);
    expect(names("Schwarzwild")).toEqual(["Wildschwein"]);
    expect(names("Fasan")).toEqual([]);
  });
});

describe("SVG-Größe", () => {
  it("ergänzt width/height aus der viewBox", () => {
    const url = "data:image/svg+xml;base64," + btoa('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 256"><path/></svg>');
    const out = atob(normalizeSvgDataUrl(url).split(",")[1]);
    expect(out).toContain('width="512" height="256"');
    expect(normalizeSvgDataUrl("data:image/png;base64,AAA")).toBe("data:image/png;base64,AAA");
  });
});
