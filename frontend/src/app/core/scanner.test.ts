import { describe, expect, it } from "vitest";
import { parseCode, ScanGate } from "./scanner";

describe("scanner", () => {
  it("liest den Code unabhängig von der Adresse", () => {
    for (const text of ["https://waidlabel.example.de/#/s/K7F3QX", "http://alt.local:8080/x/#/s/k7f3qx/", " k7f3qx "])
      expect(parseCode(text)).toBe("K7F3QX");
    for (const text of ["", "https://example.de/K7F3QX", "K7F3Q", "K7F3QXA", "K7F3Q0", "https://example.de/#/s/K7F3QX?x=1"])
      expect(parseCode(text)).toBeNull();
  });

  it("zählt einen Code erst wieder, wenn er aus dem Bild war", () => {
    const gate = new ScanGate(1500);
    expect(gate.accept("A", 0)).toBe(true);
    for (let t = 200; t <= 5000; t += 200) expect(gate.accept("A", t)).toBe(false);
    // zweiter Code gleichzeitig im Bild löst A nicht erneut aus
    expect(gate.accept("B", 5100)).toBe(true);
    expect(gate.accept("A", 5200)).toBe(false);
    expect(gate.accept("A", 7000)).toBe(true);
  });
});
