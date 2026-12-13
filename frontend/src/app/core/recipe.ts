import { parseWeight } from "./placeholders";
import type { RecipeRow } from "./types";

/** Eine Zutat im Mengen-Schritt; grams = null → ohne Mengenangabe (z. B. Gewürze) */
export interface AmountRow {
  name: string;
  grams: number | null;
  /** Anteil auf dem Label angeben (fehlt = ja) */
  show_percent?: boolean;
  /** auf dem Label unter diesem Namen zusammengefasst */
  label_group?: string | null;
  /** Fettanteil in % (nur Fettberechnung) */
  fat_percent?: number | null;
}

type RowFlags = Pick<AmountRow, "show_percent" | "label_group" | "fat_percent">;

/** Zusatzangaben einer Zeile (normalisiert, ohne leere Werte) */
const flagsOf = (r: RowFlags): RowFlags => {
  const f: RowFlags = {};
  if (r.show_percent === false) f.show_percent = false;
  if (r.label_group?.trim()) f.label_group = r.label_group.trim();
  if (r.fat_percent !== null && r.fat_percent !== undefined && r.fat_percent > 0) f.fat_percent = r.fat_percent;
  return f;
};

/** Rezeptmengen beziehen sich auf diese Referenzmasse (g) */
export const REFERENCE_GRAMS = 1000;

/** Mengen in ganzen Gramm; kleine Mengen (z. B. 0,5 g Muskat) werden nicht zu 0 */
export const roundGrams = (g: number): number => (g > 0 ? Math.max(1, Math.round(g)) : 0);

/**
 * Mengen so skalieren, dass die Summe 1 kg ergibt (ganze Gramm; Rundungsrest auf die größte Zeile).
 * Zeilen ohne Menge bleiben unverändert; ohne Mengen wird nichts geändert.
 */
export const normalizeRecipe = <T extends { grams: number | null }>(rows: T[]): T[] => {
  const total = rows.reduce((sum, r) => sum + (r.grams && r.grams > 0 ? r.grams : 0), 0);
  if (total <= 0) return rows;
  const result = rows.map((r) =>
    r.grams && r.grams > 0 ? { ...r, grams: roundGrams((r.grams / total) * REFERENCE_GRAMS) } : r,
  );
  let largest = -1;
  result.forEach((r, i) => {
    if (r.grams && r.grams > 0 && (largest < 0 || r.grams > result[largest].grams!)) largest = i;
  });
  const diff = REFERENCE_GRAMS - result.reduce((sum, r) => sum + (r.grams && r.grams > 0 ? r.grams : 0), 0);
  result[largest] = { ...result[largest], grams: result[largest].grams! + diff };
  return result;
};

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
  const scale = (g: number | null, parts = 1) => (g === null ? null : roundGrams((g * factor) / parts));
  const rows: AmountRow[] = [];
  for (const r of recipe ?? []) {
    if (r.name.includes("{sorte}") && sorts.length > 1) {
      for (const s of sorts)
        rows.push({ name: r.name.replaceAll("{sorte}", s), grams: scale(r.grams, sorts.length), ...flagsOf(r) });
    } else {
      rows.push({ name: r.name.replaceAll("{sorte}", sausageType.trim()), grams: scale(r.grams), ...flagsOf(r) });
    }
  }
  return rows;
};

/**
 * Tatsächliche Mengen einer Charge → Rezept je 1 kg in ganzen Gramm (Summe der Zeilen mit Menge = Referenzmasse).
 * Zeilen der Wurstsorte(n) werden wieder zu einer {sorte}-Zeile zusammengefasst (bei Mischsorten summiert),
 * damit das Rezept für jede Sorte passt.
 */
export const recipeFromRows = (rows: AmountRow[], sausageType: string): RecipeRow[] => {
  const named = rows.filter((r) => r.name.trim());
  const total = totalGrams(named);
  const sorts = sortsOf(sausageType);
  const result: RecipeRow[] = [];
  let sortRow: RecipeRow | null = null;
  for (const r of named) {
    const grams = r.grams && r.grams > 0 && total > 0 ? r.grams : null;
    if (sorts.includes(r.name.trim())) {
      if (!sortRow) {
        sortRow = { name: "{sorte}", grams: null, ...flagsOf(r) };
        result.push(sortRow);
      }
      if (grams !== null) sortRow.grams = (sortRow.grams ?? 0) + grams;
    } else {
      result.push({ name: r.name.trim(), grams, ...flagsOf(r) });
    }
  }
  return normalizeRecipe(result);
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
 * Zutatenliste für das Etikett: Zutaten mit Menge absteigend nach Gewicht (LMIV), mit Anteil außer bei
 * `show_percent: false`; danach Zutaten ohne Menge in der eingegebenen Reihenfolge ohne Prozentangabe.
 * Zeilen mit gleicher `label_group` erscheinen als ein Eintrag mit dem Gruppennamen (Mengen summiert,
 * Anteil nur, wenn alle Zeilen der Gruppe ihn zeigen).
 */
export const ingredientsFromAmounts = (rows: AmountRow[]): string => {
  const named = rows.filter((r) => r.name.trim());
  const total = totalGrams(named);
  const entries: { name: string; grams: number; showPercent: boolean }[] = [];
  const groups = new Map<string, (typeof entries)[number]>();
  for (const r of named) {
    const grams = r.grams && r.grams > 0 ? r.grams : 0;
    const group = r.label_group?.trim();
    const existing = group ? groups.get(group) : undefined;
    if (existing) {
      existing.grams += grams;
      existing.showPercent &&= r.show_percent !== false;
      continue;
    }
    const entry = { name: group || r.name.trim(), grams, showPercent: r.show_percent !== false };
    entries.push(entry);
    if (group) groups.set(group, entry);
  }
  const withAmount = entries
    .filter((e) => e.grams > 0)
    .sort((a, b) => b.grams - a.grams)
    .map((e) => (e.showPercent ? `${formatPercent(e.grams / total)} ${e.name}` : e.name));
  const without = entries.filter((e) => e.grams <= 0).map((e) => e.name);
  return [...withAmount, ...without].join(", ");
};

/** Fettgehalt aus Zeilen mit `fat_percent` (z. B. Speck); null, wenn keine Zeile einen Fettanteil hat */
export const fatContent = (rows: AmountRow[]): { grams: number; share: number } | null => {
  const named = rows.filter((r) => r.name.trim());
  if (!named.some((r) => r.fat_percent && r.fat_percent > 0)) return null;
  const total = totalGrams(named);
  const grams = named.reduce(
    (sum, r) => sum + (r.grams && r.grams > 0 && r.fat_percent ? (r.grams * r.fat_percent) / 100 : 0),
    0,
  );
  return { grams, share: total > 0 ? grams / total : 0 };
};

/**
 * Gesamtmasse, bei der Zeile `index` der Rezeptzeilen (je 1 kg, siehe expandRecipe) `grams` wiegt
 * ("Ich habe 2 kg Reh" → Gesamtmenge); null, wenn die Zeile keine Menge hat.
 */
export const totalForIngredient = (rowsPerKg: AmountRow[], index: number, grams: number): number | null => {
  const g = rowsPerKg[index]?.grams;
  return g && g > 0 && grams > 0 ? (grams / g) * REFERENCE_GRAMS : null;
};

/** Mengen-Eingabe ("2 kg", "400 g", "60") → Gramm; leer → null */
export const parseAmount = (input: string): number | null => (input.trim() ? parseWeight(input) : null);
