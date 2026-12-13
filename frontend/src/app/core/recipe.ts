import { parseWeight } from "./placeholders";

/** Eine Zutat im Mengen-Schritt; grams = null → ohne Mengenangabe (z. B. Gewürze) */
export interface AmountRow {
  name: string;
  grams: number | null;
}

/** Zutatenliste an Kommas trennen, aber nicht innerhalb von Klammern ("Gewürze (Majoran, Kümmel)") */
const splitTopLevel = (text: string): string[] => {
  const parts: string[] = [];
  let depth = 0;
  let current = "";
  for (const ch of text) {
    if (ch === "(") depth++;
    if (ch === ")") depth = Math.max(0, depth - 1);
    if (ch === "," && depth === 0) {
      parts.push(current);
      current = "";
    } else {
      current += ch;
    }
  }
  parts.push(current);
  return parts.map((p) => p.trim()).filter(Boolean);
};

/**
 * Zeilen für den Mengen-Schritt aus der Zutaten-Vorlage der Zubereitung.
 * Prozentangaben werden entfernt; {sorte} wird bei Mischungen ("Reh/Wildschwein") in einzelne Zeilen aufgeteilt.
 */
export const rowsFromTemplate = (template: string | null | undefined, sausageType: string): AmountRow[] => {
  const sorts = sausageType
    .split("/")
    .map((s) => s.trim())
    .filter(Boolean);
  const rows: AmountRow[] = [];
  for (const part of splitTopLevel(template ?? "")) {
    const name = part.replace(/^\d+(?:[.,]\d+)?\s*%\s*/, "").trim();
    if (!name) continue;
    if (name.includes("{sorte}") && sorts.length > 0) {
      for (const s of sorts) rows.push({ name: name.replaceAll("{sorte}", s), grams: null });
    } else {
      rows.push({ name: name.replaceAll("{sorte}", sausageType.trim()), grams: null });
    }
  }
  return rows;
};

const pct = new Intl.NumberFormat("de-DE", { maximumFractionDigits: 0 });
const pctSmall = new Intl.NumberFormat("de-DE", { maximumFractionDigits: 1 });

/** Anteil formatieren: ganze Prozent; unter 1 % und knapp unter 100 % eine Nachkommastelle (nie "100%" bei Rest) */
export const formatPercent = (share: number): string => {
  const p = share * 100;
  return `${p < 1 || (p > 99 && p < 100) ? pctSmall.format(p) : pct.format(p)}%`;
};

export const totalGrams = (rows: AmountRow[]): number =>
  rows.reduce((sum, r) => sum + (r.grams && r.grams > 0 ? r.grams : 0), 0);

/**
 * Zutatenliste für das Etikett: Zutaten mit Menge absteigend nach Gewicht mit Anteil (LMIV),
 * danach Zutaten ohne Menge in der eingegebenen Reihenfolge ohne Prozentangabe.
 */
export const ingredientsFromAmounts = (rows: AmountRow[]): string => {
  const named = rows.filter((r) => r.name.trim());
  const total = totalGrams(named);
  const withAmount = named
    .filter((r) => r.grams && r.grams > 0)
    .sort((a, b) => (b.grams ?? 0) - (a.grams ?? 0))
    .map((r) => `${formatPercent((r.grams ?? 0) / total)} ${r.name.trim()}`);
  const without = named.filter((r) => !(r.grams && r.grams > 0)).map((r) => r.name.trim());
  return [...withAmount, ...without].join(", ");
};

/** Mengen-Eingabe ("2 kg", "400 g", "60") → Gramm; leer → null */
export const parseAmount = (input: string): number | null => (input.trim() ? parseWeight(input) : null);
