import type { PrintPage } from "$/types";
import type {
  Animal, AnimalInput, MeatPackData, Placement, PlacementInput, SausagePackData, Sex, StockItem, StockKind, StorageLocation,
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

/** nur die Eingaben eines Stücks, ohne Fotos und Rechte */
export const animalInput = (a: Animal): AnimalInput => {
  const { species, sex, animal_type, harvested_on, hunter, place, dressed_weight_g, lat, lon, private: priv, place_private } = a;
  return { species, sex, animal_type, harvested_on, hunter, place, dressed_weight_g, lat, lon, private: priv, place_private };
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

/** volle Monate; 30,4 statt 30,44, damit ein Jahr 12 Monate ergibt */
const fullMonths = (days: number): number => Math.max(0, Math.floor(days / 30.4));
const monthsText = (n: number): string => (n === 0 ? "< 1 Monat" : `${n} Monat${n === 1 ? "" : "e"}`);

/** Lagerdauer/Alter in vollen Monaten: "< 1 Monat", "1 Monat", "7 Monate" */
export const ageText = (days: number): string => monthsText(fullMonths(days));

/** Spanne der Lagerdauer: "2 Monate", "< 1 – 7 Monate", "2 – 7 Monate" */
export const ageRange = (days: number[]): string => {
  const from = fullMonths(Math.min(...days));
  const to = fullMonths(Math.max(...days));
  return from === to ? monthsText(to) : `${from === 0 ? "< 1" : from} – ${monthsText(to)}`;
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

const findPlace = (id: number | null, locations: StorageLocation[]) => locations.find((l) => l.id === id);

/** "Gefriertruhe", in anderen Lagern "Lager Anna: Gefriertruhe", beim Übergeben nur die Person: "Anna" */
export const placeName = (id: number | null, locations: StorageLocation[]): string => {
  if (id === null) return "nicht eingelagert";
  const loc = findPlace(id, locations);
  if (!loc) return "?";
  if (!loc.store_name) return loc.name;
  return loc.level === "give" ? loc.owner : `${loc.store_name}: ${loc.name}`;
};

/** Darf ich dort entnehmen, umlagern und zählen? */
export const canTake = (id: number | null, locations: StorageLocation[]): boolean =>
  id === null || ["own", "take"].includes(findPlace(id, locations)?.level ?? "");

export interface PlaceGroup {
  kind: "main" | "store" | "external" | "give";
  label: string;
  places: { id: number; name: string }[];
}

/** Mögliche Ziele, gegliedert: eigenes Lager, weitere Lager, Externe, andere Benutzer. `value` bleibt auch deaktiviert wählbar. */
export const placeGroups = (locations: StorageLocation[], value: number | null = null): PlaceGroup[] => {
  const usable = locations.filter((l) => l.can_put && (l.active || l.id === value));
  const names = (list: StorageLocation[]) => list.map(({ id, name }) => ({ id, name }));
  const main = usable.filter((l) => !l.store_name);
  const stores = groupBy(usable.filter((l) => l.store_name && canTake(l.id, locations)), (l) => String(l.store_id));
  const groups: PlaceGroup[] = [
    { kind: "main", label: "", places: names(main.filter((l) => !l.external)) },
    ...[...stores.values()].map((list): PlaceGroup => ({ kind: "store", label: list[0].store_name, places: names(list) })),
    { kind: "external", label: "Extern", places: names(main.filter((l) => l.external)) },
    {
      kind: "give", label: "An andere übergeben",
      places: usable.filter((l) => !canTake(l.id, locations)).map((l) => ({ id: l.id, name: l.owner })),
    },
  ];
  return groups.filter((g) => g.places.length);
};

/** Von anderen erhalten und noch nicht eingelagert: Packungen je Person */
export const givenBy = (items: Pick<StockItem, "placements">[]): [string, number][] => {
  const n = new Map<string, number>();
  for (const p of items.flatMap((i) => i.placements)) if (p.given_by) n.set(p.given_by, (n.get(p.given_by) ?? 0) + p.quantity);
  return [...n];
};

/** "9 × Gefriertruhe, 11 × Freund"; leer → "alles entnommen" */
export const placementText = (item: Pick<StockItem, "placements" | "elsewhere">, locations: StorageLocation[]): string =>
  [
    ...item.placements.map((p) => `${p.quantity} × ${placeName(p.location_id, locations)}`),
    item.elsewhere ? `${item.elsewhere} × bei anderen` : "",
  ]
    .filter(Boolean)
    .join(", ") || "alles entnommen";

/** Nichts mehr in den einsehbaren Lagern: alles entnommen, an Externe oder andere gegeben */
export const isGone = (placements: Placement[], locations: StorageLocation[]): boolean =>
  placements.every((p) => p.location_id !== null && !!locations.find((l) => l.id === p.location_id)?.external);

/** Gewicht bzw. Inhalt einer Packung, wie auf dem Etikett */
export const packWeight = (item: Pick<StockItem, "kind" | "data">, format: (g: number | null) => string): string =>
  item.kind === "meat" ? format((item.data as MeatPackData).weight_g) : (item.data as SausagePackData).weight;

/** Menge eines Artikels an einem Ort */
export interface StockRow {
  item: StockItem;
  p: Placement;
  loc: StorageLocation | undefined;
  days: number;
  overdue: boolean;
}

/** Box im Bestand: gleiches Teilstück bzw. gleiches Produkt, am längsten gelagert zuerst */
export interface StockTile {
  key: string;
  kind: StockKind;
  /** Wildart bzw. Wurstsorte (für das Piktogramm) */
  species: string;
  name: string;
  count: number;
  /** nur Fleisch, sonst 0 */
  grams: number;
  overdue: boolean;
  rows: StockRow[];
}

export interface StockSection {
  key: string;
  kind: "species" | "sausage" | "location";
  title: string;
  count: number;
  grams: number;
  tiles: StockTile[];
}

const packGrams = (r: StockRow): number =>
  r.item.kind === "meat" ? ((r.item.data as MeatPackData).weight_g ?? 0) * r.p.quantity : 0;

/** Packungen und Fleischgewicht zusammenzählen */
export const stockTotals = (rows: StockRow[]): { count: number; grams: number } => ({
  count: rows.reduce((n, r) => n + r.p.quantity, 0),
  grams: rows.reduce((n, r) => n + packGrams(r), 0),
});

const groupBy = <T>(list: T[], key: (v: T) => string): Map<string, T[]> => {
  const map = new Map<string, T[]>();
  for (const v of list) {
    const k = key(v);
    const group = map.get(k);
    if (group) group.push(v);
    else map.set(k, [v]);
  }
  return map;
};

const toTiles = (rows: StockRow[], section: string): StockTile[] =>
  [
    ...groupBy(rows, ({ item }) => {
      if (item.kind === "meat") {
        const d = item.data as MeatPackData;
        return JSON.stringify(["meat", d.species, d.cut]);
      }
      return JSON.stringify(["sausage", item.title, (item.data as SausagePackData).weight]);
    }),
  ]
    .map(([key, group]): StockTile => {
      const { item } = group[0];
      const meat = item.kind === "meat" ? (item.data as MeatPackData) : null;
      return {
        key: `${section}|${key}`,
        kind: item.kind,
        species: meat ? meat.species : (item.data as SausagePackData).sausage_type,
        name: meat ? meat.cut : item.title,
        ...stockTotals(group),
        overdue: group.some((r) => r.overdue),
        rows: [...group].sort((a, b) => a.p.since.localeCompare(b.p.since)),
      };
    })
    .sort((a, b) => a.kind.localeCompare(b.kind) || a.species.localeCompare(b.species, "de") || a.name.localeCompare(b.name, "de"));

/**
 * Bestand für die Boxen-Ansicht gliedern: nach Wildart (alphabetisch, Wurst als eigener Abschnitt am Ende)
 * oder nach Lagerort (Reihenfolge wie unter „Orte“, nicht Eingelagertes am Ende).
 */
export const groupStock = (
  rows: StockRow[], by: "species" | "location", locations: StorageLocation[],
  nameOf: (l: StorageLocation) => string = (l) => l.name,
): StockSection[] => {
  const section = (kind: StockSection["kind"], key: string, title: string, group: StockRow[]): StockSection => ({
    key, kind, title, ...stockTotals(group), tiles: toTiles(group, key),
  });
  if (by === "location") {
    const groups = groupBy(rows, (r) => String(r.p.location_id ?? "none"));
    return [...locations.map((l) => [String(l.id), nameOf(l)]), ["none", "Nicht eingelagert"]]
      .filter(([key]) => groups.has(key))
      .map(([key, title]) => section("location", key, title, groups.get(key)!));
  }
  const meat = groupBy(rows.filter((r) => r.item.kind === "meat"), (r) => (r.item.data as MeatPackData).species);
  const sausage = rows.filter((r) => r.item.kind === "sausage");
  return [
    ...[...meat].sort(([a], [b]) => a.localeCompare(b, "de")).map(([name, group]) => section("species", name, name, group)),
    ...(sausage.length ? [section("sausage", "wurst", "Wildbratwurst", sausage)] : []),
  ];
};

/** zuletzt gewählter Lagerort je Art (nur dieses Gerät); vorgeschlagen werden nur eigene, nichts geht aus Versehen an andere */
export const lastLocation = {
  get: (kind: StockKind, locations: StorageLocation[]): number | null => {
    try {
      const id = Number(localStorage.getItem(`waidlabel.lastLocation.${kind}`));
      return locations.find((l) => l.id === id && l.id > 0 && l.active && l.level === "own")?.id ?? null;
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
