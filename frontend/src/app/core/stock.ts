import type { AnimalInput, Sex } from "./types";

/** "12,5", "12.5 kg" → 12500 g; Gewicht aufgebrochen wird immer in kg eingegeben. Ungültig/leer → null */
export const parseKg = (input: string): number | null => {
  const m = /^(\d+(?:[.,]\d+)?)\s*(?:kg)?$/i.exec(input.trim());
  if (!m) return null;
  const grams = Math.round(Number(m[1].replace(",", ".")) * 1000);
  return grams > 0 ? grams : null;
};

/** 12500 → "12,5" (für das Eingabefeld, ohne Tausenderpunkt) */
export const kgText = (grams: number | null | undefined): string =>
  grams ? String(grams / 1000).replace(".", ",") : "";

export const SEX_LABEL: Record<Sex, string> = { m: "männlich", w: "weiblich" };

const MALE = ["Bock", "Jährlingsbock", "Schmalspießer", "Hirsch", "Jährlingswidder", "Widder", "Keiler"];
const FEMALE = ["Schmalreh", "Ricke", "Schmaltier", "Alttier", "Schmalschaf", "Schaf", "Geiß", "Bache"];

/** Geschlecht, wenn es aus dem Typ eindeutig hervorgeht (Kitz, Überläufer … → null) */
export const sexOfType = (type: string): Sex | null =>
  MALE.includes(type) ? "m" : FEMALE.includes(type) ? "w" : null;

/** "Reh · Schmalreh", "Wildschwein · Überläufer (männlich)" – Geschlecht nur, wenn der Typ es nicht schon sagt */
export const animalTitle = (a: Pick<AnimalInput, "species" | "animal_type" | "sex">): string => {
  const sex = a.sex && a.sex !== sexOfType(a.animal_type) ? ` (${SEX_LABEL[a.sex]})` : "";
  return `${a.species}${a.animal_type ? ` · ${a.animal_type}` : ""}${sex}`;
};

/** Jagdjahr (1. April bis 31. März): "2026-03-31" → "2025/26" */
export const huntingYear = (iso: string): string => {
  const [y, m] = iso.split("-").map(Number);
  const start = m >= 4 ? y : y - 1;
  return `${start}/${String((start + 1) % 100).padStart(2, "0")}`;
};

/** Vorschläge aus früheren Einträgen: ohne Leere/Doppelte, häufigste zuerst */
export const suggestions = (values: string[]): string[] => {
  const count = new Map<string, number>();
  for (const v of values) if (v) count.set(v, (count.get(v) ?? 0) + 1);
  return [...count.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], "de")).map(([v]) => v);
};
