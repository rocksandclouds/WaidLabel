import type { PrintPage } from "$/types";
import type {
  AnimalInput, MeatPackData, Placement, PlacementInput, SausagePackData, Sex, StockItem, StockKind, StorageLocation,
} from "./types";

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

/** steht in Vorschauen auf dem Label, wird vom Server nie vergeben */
export const SAMPLE_CODE = "MUSTER";

let publicUrl = "";
/** Adresse für QR-Codes aus den Einstellungen übernehmen */
export const setPublicUrl = (url: string) => (publicUrl = url);

/** Link zur Packung; der eingebaute Scanner wertet nur den Code am Ende aus */
export const packUrl = (code: string): string =>
  `${publicUrl || (typeof location === "undefined" ? "" : location.origin)}/#/s/${code}`;

export const packVariables = (code: string): Record<string, string> => ({ code, qr: packUrl(code) });

/** Seiten mit echten Codes: Fleisch bekommt je Packung eine eigene Seite, Wurst einen Code für alle */
export const withCodes = (pages: PrintPage[], codes: string[], kind: StockKind): PrintPage[] => {
  if (kind === "sausage") return pages.map((p, i) => ({ ...p, variables: { ...p.variables, ...packVariables(codes[i]) } }));
  let next = 0;
  return pages.flatMap((p) =>
    Array.from({ length: p.quantity }, () => ({
      quantity: 1,
      variables: { ...p.variables, ...packVariables(codes[next++]) },
    })),
  );
};

/** Ganze Tage zwischen zwei Daten (YYYY-MM-DD) */
export const daysBetween = (from: string, to: string): number =>
  Math.round((Date.parse(`${to}T00:00:00Z`) - Date.parse(`${from}T00:00:00Z`)) / 86_400_000);

/** Liegt die Menge länger als am Ort erlaubt? */
export const isOverdue = (p: Placement, loc: StorageLocation | undefined, today: string): boolean =>
  !!loc && !loc.external && loc.max_age_days !== null && daysBetween(p.since, today) > loc.max_age_days;

/** "heute", "3 Tage", "5 Monate" */
export const ageText = (days: number): string => {
  if (days <= 0) return "heute";
  if (days < 60) return `${days} Tag${days === 1 ? "" : "e"}`;
  return `${Math.floor(days / 30.44)} Monate`;
};

/** Mengen je Ort → Buchung; der Rest bleibt „nicht eingelagert“. null = mehr verteilt als vorhanden */
export const splitPlacements = (total: number, byLocation: Record<number, number | null>): PlacementInput[] | null => {
  const placed = Object.entries(byLocation)
    .map(([id, n]) => ({ location_id: Number(id), quantity: Math.round(n ?? 0) }))
    .filter((p) => p.quantity > 0);
  const rest = total - placed.reduce((n, p) => n + p.quantity, 0);
  if (rest < 0) return null;
  return rest > 0 ? [...placed, { location_id: null, quantity: rest }] : placed;
};

/** Ist es dasselbe Produkt? Dann teilen sich beide in einer Charge den Code. */
export const sameProduct = (a: SausagePackData, b: SausagePackData): boolean =>
  (["sausage_type", "sausage_style", "title", "weight"] as const).every((k) => (a[k] ?? "") === (b[k] ?? ""));

/** "9 × Gefriertruhe, 11 × Freund"; leer → "alles entnommen" */
export const placementText = (placements: Placement[], locations: StorageLocation[]): string =>
  placements
    .map((p) => {
      const name = p.location_id === null ? "nicht eingelagert" : (locations.find((l) => l.id === p.location_id)?.name ?? "?");
      return `${p.quantity} × ${name}`;
    })
    .join(", ") || "alles entnommen";

/** Gewicht bzw. Inhalt einer Packung, wie auf dem Etikett */
export const packWeight = (item: Pick<StockItem, "kind" | "data">, format: (g: number | null) => string): string =>
  item.kind === "meat" ? format((item.data as MeatPackData).weight_g) : (item.data as SausagePackData).weight;

/** zuletzt gewählter Lagerort je Art (nur dieses Gerät) */
export const lastLocation = {
  get: (kind: StockKind): number | null => {
    try {
      return Number(localStorage.getItem(`waidlabel.lastLocation.${kind}`)) || null;
    } catch {
      return null;
    }
  },
  set: (kind: StockKind, id: number | null) => {
    try {
      localStorage.setItem(`waidlabel.lastLocation.${kind}`, String(id ?? ""));
    } catch {
      /* ignorieren */
    }
  },
};
