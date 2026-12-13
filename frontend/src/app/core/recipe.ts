import { parseWeight } from "./placeholders";
import type { RecipeRow } from "./types";

/** Eine Zutat im Mengen-Schritt; grams = null → ohne Mengenangabe (z. B. Gewürze) */
export interface AmountRow {
  name: string;
  grams: number | null;
}

/** Rezeptmengen beziehen sich auf diese Referenzmasse (g) */
export const REFERENCE_GRAMS = 1000;

const sortsOf = (sausageType: string): string[] =>
  sausageType
    .split("/")
    .map((s) => s.trim())
    .filter(Boolean);

/**
 * Rezept der Zubereitung → Zeilen für eine Charge mit `totalGrams` Gesamtmasse.
 * {sorte} wird ersetzt; Mischsorten ("Reh/Wildschwein") werden in Einzelzeilen mit gleichen Teilen aufgeteilt.
 */
export const expandRecipe = (
  recipe: RecipeRow[] | null | undefined,
  sausageType: string,
  totalGrams = REFERENCE_GRAMS,
): AmountRow[] => {
  const factor = totalGrams / REFERENCE_GRAMS;
  const sorts = sortsOf(sausageType);
  const scale = (g: number | null, parts = 1) => (g === null ? null : Math.round(((g * factor) / parts) * 10) / 10);
  const rows: AmountRow[] = [];
  for (const r of recipe ?? []) {
    if (r.name.includes("{sorte}") && sorts.length > 1) {
      for (const s of sorts) rows.push({ name: r.name.replaceAll("{sorte}", s), grams: scale(r.grams, sorts.length) });
    } else {
      rows.push({ name: r.name.replaceAll("{sorte}", sausageType.trim()), grams: scale(r.grams) });
    }
  }
  return rows;
};

/**
 * Tatsächliche Mengen einer Charge → Rezept je 1 kg (Summe der Zeilen mit Menge = Referenzmasse).
 * Zeilen der Wurstsorte(n) werden wieder zu einer {sorte}-Zeile zusammengefasst (bei Mischsorten summiert),
 * damit das Rezept für jede Sorte passt.
 */
export const recipeFromRows = (rows: AmountRow[], sausageType: string): RecipeRow[] => {
  const named = rows.filter((r) => r.name.trim());
  const total = totalGrams(named);
  const sorts = sortsOf(sausageType);
  const perKg = (g: number) => Math.round((g / total) * REFERENCE_GRAMS * 10) / 10;
  const result: RecipeRow[] = [];
  let sortRow: { name: string; grams: number | null } | null = null;
  for (const r of named) {
    const grams = r.grams && r.grams > 0 && total > 0 ? r.grams : null;
    if (sorts.includes(r.name.trim())) {
      if (!sortRow) {
        sortRow = { name: "{sorte}", grams: null };
        result.push(sortRow);
      }
      if (grams !== null) sortRow.grams = (sortRow.grams ?? 0) + grams;
    } else {
      result.push({ name: r.name.trim(), grams });
    }
  }
  return result.map((r) => ({ name: r.name, grams: r.grams === null ? null : perKg(r.grams) }));
};

/** Zutatenliste direkt aus dem Rezept (ohne Charge) */
export const ingredientsFromRecipe = (recipe: RecipeRow[] | null | undefined, sausageType: string): string =>
  ingredientsFromAmounts(expandRecipe(recipe, sausageType));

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
