import type { PrintPage } from "$/types";
import { matchPictograms, pictogramsFor, pictogramVariable, type Pictogram } from "./pictograms";
import { packVariables, SAMPLE_CODE } from "./stock";
import type { Animal, Batch, BusinessField, HouseholdJobData, LabelKind, MeatJobData, SausageJobData } from "./types";

export interface PlaceholderInfo {
  key: string;
  label: string;
  kinds: LabelKind[];
  example: string;
}

/** Platzhalter, die der Wizard belegt. Im Template als {key} verwenden. */
export const PLACEHOLDERS: PlaceholderInfo[] = [
  { key: "bezeichnung", label: "Bezeichnung", kinds: ["meat", "sausage", "household"], example: "Reh – Keule (mit Knochen)" },
  { key: "tier", label: "Tierart / Sorte", kinds: ["meat", "sausage"], example: "Reh" },
  { key: "datum", label: "Produktionsdatum", kinds: ["meat", "sausage"], example: "12.12.2026" },
  { key: "gewicht", label: "Gewicht (automatisch g/kg)", kinds: ["meat", "sausage"], example: "1,24 kg" },
  { key: "teilstueck", label: "Teilstück / Zuschnitt", kinds: ["meat"], example: "Keule (mit Knochen)" },
  { key: "gewicht_g", label: "Gewicht in g", kinds: ["meat"], example: "1240 g" },
  { key: "gewicht_kg", label: "Gewicht in kg", kinds: ["meat"], example: "1,240 kg" },
  { key: "nr", label: "Laufende Nummer im Auftrag", kinds: ["meat"], example: "2" },
  { key: "code", label: "Lager-Code", kinds: ["meat", "sausage"], example: "MUSTER" },
  { key: "qr", label: "Link zur Packung (für QR-Code)", kinds: ["meat", "sausage"], example: "https://…/#/s/MUSTER" },
  { key: "wildtyp", label: "Typ des erlegten Stücks", kinds: ["meat"], example: "Schmalreh" },
  { key: "erlegedatum", label: "Erlegedatum", kinds: ["meat"], example: "10.12.2026" },
  { key: "erleger", label: "Erleger", kinds: ["meat"], example: "Max Muster" },
  { key: "erlegeort", label: "Erlegeort", kinds: ["meat"], example: "Eichberg" },
  { key: "charge", label: "Charge", kinds: ["sausage"], example: "Charge #5" },
  { key: "chargennr", label: "Chargennummer", kinds: ["sausage"], example: "5" },
  { key: "sorte", label: "Wurstsorte", kinds: ["sausage"], example: "Reh" },
  { key: "zubereitung", label: "Zubereitung", kinds: ["sausage"], example: "Feuerwurst" },
  { key: "zutaten", label: "Zutaten", kinds: ["sausage"], example: "50% Reh, 25% Schweinerückenspeck, …" },
  { key: "anzahl", label: "Anzahl Labels", kinds: ["sausage"], example: "10" },
  { key: "inhalt", label: "Inhalt (Haushalt)", kinds: ["household"], example: "Mehl" },
  { key: "zusatz", label: "Zusatz (Haushalt)", kinds: ["household"], example: "Type 405" },
  { key: "abfuellung", label: "Abgefüllt (Monat/Jahr)", kinds: ["household"], example: "12/2026" },
  { key: "mhd", label: "MHD (Monat/Jahr)", kinds: ["household"], example: "06/2027" },
  {
    key: "datumszeile",
    label: "„Abgefüllt: … · MHD: …“ (nur befüllte Angaben)",
    kinds: ["household"],
    example: "Abgefüllt: 12/2026 · MHD: 06/2027",
  },
  {
    key: "piktogramme|9mm",
    label: "Piktogramme (Größe in mm oder px)",
    kinds: ["meat", "sausage", "household"],
    example: "Bilder passend zu Tierart, Zutaten bzw. Inhalt",
  },
];

const nf = (digits: number) =>
  new Intl.NumberFormat("de-DE", { minimumFractionDigits: 0, maximumFractionDigits: digits });

/** 2026-12-12 → 12.12.2026 */
export const formatDate = (iso: string | null | undefined): string => {
  if (!iso) return "";
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso);
  return m ? `${m[3]}.${m[2]}.${m[1]}` : iso;
};

/** Lokales Datum als YYYY-MM-DD */
export const todayIso = (offsetDays = 0): string => {
  const d = new Date();
  d.setDate(d.getDate() + offsetDays);
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
};

/** 520 → "520 g", 1240 → "1,24 kg" */
export const formatWeight = (grams: number | null | undefined): string => {
  if (grams === null || grams === undefined || !isFinite(grams) || grams <= 0) return "";
  if (grams < 1000) return `${nf(0).format(grams)} g`;
  return `${nf(3).format(grams / 1000)} kg`;
};

export const formatWeightG = (grams: number | null | undefined): string =>
  grams && grams > 0 ? `${Math.round(grams)} g` : "";

export const formatWeightKg = (grams: number | null | undefined): string =>
  grams && grams > 0
    ? `${new Intl.NumberFormat("de-DE", { minimumFractionDigits: 3, maximumFractionDigits: 3 }).format(grams / 1000)} kg`
    : "";

/** Eingabe wie "1,24 kg", "1.240", "885g", "0,9kg" → Gramm */
export const parseWeight = (input: string): number | null => {
  const s = input.trim().toLowerCase().replace(/\s+/g, "");
  if (!s) return null;
  const m = /^(\d+(?:[.,]\d+)?)(kg|g)?$/.exec(s);
  if (!m) return null;
  let num = m[1];
  const unit = m[2];
  if (unit === "kg") return Math.round(parseFloat(num.replace(",", ".")) * 1000);
  // "1.240" ohne Einheit = Tausenderpunkt → 1240 g; "1,24" ohne Einheit = kg
  if (/^\d{1,3}\.\d{3}$/.test(num)) return parseInt(num.replace(".", ""), 10);
  if (num.includes(",") || num.includes(".")) {
    num = num.replace(",", ".");
    const v = parseFloat(num);
    return unit === "g" ? Math.round(v) : Math.round(v * 1000);
  }
  return parseInt(num, 10);
};

export const businessVariables = (fields: BusinessField[]): Record<string, string> =>
  Object.fromEntries(fields.map((f) => [f.key, f.value ?? ""]));

export const meatTitle = (data: MeatJobData): string =>
  `${data.species}: ${data.items.map((i) => i.cut).join(", ")}`;

/** Angaben zum erlegten Stück (ohne Zuordnung leer) */
const animalVariables = (a?: Animal | null): Record<string, string> => ({
  wildtyp: a?.animal_type ?? "",
  erlegedatum: formatDate(a?.harvested_on),
  erleger: a?.hunter ?? "",
  erlegeort: a?.place ?? "",
});

/** Ein Druck-Label je Zeile; Anzahl = quantity der Zeile. Codes kommen erst mit `withCodes` dazu. */
export const meatPages = (
  data: MeatJobData,
  productionDate: string,
  fields: BusinessField[],
  pictograms: Pictogram[] = [],
  animal: Animal | null = null,
): PrintPage[] => {
  const pics = pictogramVariable(matchPictograms(data.species, pictogramsFor(pictograms, "meat")));
  return data.items
    .filter((i) => i.cut.trim() !== "" && i.quantity > 0)
    .map((item, idx) => ({
      quantity: item.quantity,
      variables: {
        ...businessVariables(fields),
        tier: data.species,
        teilstueck: item.cut,
        bezeichnung: [data.species, item.cut].filter(Boolean).join(" – "),
        gewicht: formatWeight(item.weight_g),
        gewicht_g: formatWeightG(item.weight_g),
        gewicht_kg: formatWeightKg(item.weight_g),
        datum: formatDate(productionDate),
        nr: String(idx + 1),
        ...animalVariables(animal),
        ...packVariables(SAMPLE_CODE),
        ...pics,
      },
    }));
};

/** Vorschlag für die Bezeichnung, z. B. "Reh-Bratwurst" oder "Bratwurst (Reh/Wildschwein gemischt)" */
export const sausageTitle = (sausageType: string): string => {
  const t = sausageType.trim();
  if (!t) return "Wildbratwurst";
  return /^[\p{L}-]+$/u.test(t) ? `${t}-Bratwurst` : `Bratwurst (${t})`;
};

/** Piktogramme der Bratwurst: aus den Zutaten, sonst aus der Sorte */
export const sausagePictograms = (data: SausageJobData, allPictograms: Pictogram[]): Pictogram[] => {
  const pictograms = pictogramsFor(allPictograms, "sausage");
  const fromIngredients = matchPictograms(data.ingredients, pictograms);
  return fromIngredients.length ? fromIngredients : matchPictograms(data.sausage_type, pictograms);
};

export const sausagePages = (
  data: SausageJobData,
  productionDate: string,
  fields: BusinessField[],
  pictograms: Pictogram[] = [],
  batch: Pick<Batch, "number"> | null = null,
): PrintPage[] => [
  {
    quantity: Math.max(1, data.quantity),
    variables: {
      ...businessVariables(fields),
      tier: data.sausage_type,
      sorte: data.sausage_type,
      zubereitung: data.sausage_style,
      bezeichnung: data.title,
      zutaten: data.ingredients,
      gewicht: data.weight,
      datum: formatDate(productionDate),
      anzahl: String(data.quantity),
      charge: batch ? `Charge #${batch.number}` : "",
      chargennr: batch ? String(batch.number) : "",
      ...packVariables(SAMPLE_CODE),
      ...pictogramVariable(sausagePictograms(data, pictograms)),
    },
  },
];

/** 2026-12 → 12/2026 */
export const formatMonth = (ym: string | null | undefined): string => {
  const m = /^(\d{4})-(\d{2})$/.exec(ym ?? "");
  return m ? `${m[2]}/${m[1]}` : "";
};

/** Aktueller Monat als YYYY-MM */
export const currentMonth = (): string => todayIso().slice(0, 7);

/** 2026-12 + 6 → 2027-06 */
export const addMonths = (ym: string, months: number): string => {
  const m = /^(\d{4})-(\d{2})$/.exec(ym);
  if (!m) return "";
  const idx = Number(m[1]) * 12 + Number(m[2]) - 1 + months;
  return `${Math.floor(idx / 12)}-${String((idx % 12) + 1).padStart(2, "0")}`;
};

/** "Abgefüllt: 12/2026 · MHD: 06/2027" – nur die befüllten Angaben */
export const householdDateLine = (filled?: string, bestBefore?: string): string =>
  [filled && `Abgefüllt: ${formatMonth(filled)}`, bestBefore && `MHD: ${formatMonth(bestBefore)}`]
    .filter(Boolean)
    .join(" · ");

/** Piktogramme eines Haushalt-Labels: aus dem Inhalt, sonst aus dem Zusatz */
export const householdPictograms = (name: string, extra: string, allPictograms: Pictogram[]): Pictogram[] => {
  const pictograms = pictogramsFor(allPictograms, "household");
  const fromName = matchPictograms(name, pictograms);
  return fromName.length ? fromName : matchPictograms(extra, pictograms);
};

export const householdTitle = (data: HouseholdJobData): string => data.items.map((i) => i.name).join(", ");

/** Ein Druck-Label je Zeile; Anzahl = quantity der Zeile */
export const householdPages = (
  data: HouseholdJobData,
  fields: BusinessField[],
  pictograms: Pictogram[] = [],
): PrintPage[] =>
  data.items
    .filter((i) => i.name.trim() !== "" && i.quantity > 0)
    .map((item) => ({
      quantity: item.quantity,
      variables: {
        ...businessVariables(fields),
        inhalt: item.name,
        zusatz: item.extra,
        bezeichnung: [item.name, item.extra].filter(Boolean).join(" "),
        abfuellung: formatMonth(item.filled),
        mhd: formatMonth(item.best_before),
        datumszeile: householdDateLine(item.filled, item.best_before),
        ...pictogramVariable(householdPictograms(item.name, item.extra, pictograms)),
      },
    }));

/** Beispielwerte für Vorschau im Designer und Vorschaubilder */
export const sampleVariables = (
  fields: BusinessField[],
  pictograms: Pictogram[] = [],
  kind: LabelKind | "any" = "any",
): Record<string, string> => {
  if (kind === "household") {
    return {
      ...householdPages({ items: [{ name: "Mehl", extra: "Type 405", quantity: 1, filled: "2026-12", best_before: "2027-06" }] }, [], pictograms)[0].variables,
      ...Object.fromEntries(fields.map((f) => [f.key, f.value || f.label || f.key])),
    };
  }
  const pic = (names: string[]) => pictograms.filter((p) => names.includes(p.name));
  const vars: Record<string, string> = {
    ...Object.fromEntries(PLACEHOLDERS.filter((p) => !p.key.includes("|")).map((p) => [p.key, p.example])),
    ...Object.fromEntries(fields.map((f) => [f.key, f.value || f.label || f.key])),
    ...packVariables(SAMPLE_CODE),
  };
  if (kind === "sausage") {
    return {
      ...vars,
      bezeichnung: "Reh-Bratwurst",
      gewicht: "4 Stück · 400 g",
      ...pictogramVariable(pic(["Reh", "Hausschwein"])),
    };
  }
  // Fleisch (und universell): ein Piktogramm zur Tierart
  return { ...vars, ...pictogramVariable(pic(["Reh"])) };
};

export const countLabels = (pages: PrintPage[]): number => pages.reduce((n, p) => n + p.quantity, 0);
