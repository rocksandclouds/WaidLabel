import type { ExportedLabelTemplate } from "$/types";

export type LabelKind = "meat" | "sausage" | "household";
export type TemplateKind = LabelKind | "any";
export type MasterKind = "species" | "cut" | "sausage_type" | "sausage_style" | "household_item" | "animal_type";

export interface MasterItem {
  id: number;
  kind: MasterKind;
  name: string;
  sort: number;
  active: boolean;
  group: string | null;
  /** nur Zubereitungen: Rezept in g je 1 kg Wurstmasse, {sorte} = Wurstsorte */
  recipe: RecipeRow[] | null;
}

export interface RecipeRow {
  name: string;
  /** g je 1 kg; null = ohne Menge (z. B. Gewürze) */
  grams: number | null;
  /** Anteil (%) auf dem Label angeben (fehlt = ja) */
  show_percent?: boolean;
  /** auf dem Label unter diesem Namen zusammengefasst (z. B. "Gewürze") */
  label_group?: string | null;
  /** Fettanteil in % für die Fettberechnung (z. B. Speck) */
  fat_percent?: number | null;
}

export interface MasterItemInput {
  name: string;
  sort?: number | null;
  active?: boolean;
  group?: string | null;
  recipe?: RecipeRow[] | null;
}

export interface TemplateSummary {
  id: number;
  name: string;
  kind: TemplateKind;
  width_mm: number | null;
  height_mm: number | null;
  dpi: number | null;
  thumbnail: string | null;
  is_default: boolean;
  updated_at: string;
}

export interface TemplateFull extends TemplateSummary {
  label: ExportedLabelTemplate;
}

export interface BusinessField {
  key: string;
  label: string;
  value: string;
}

export interface AppSettings {
  business_fields: BusinessField[];
  print_defaults: Record<string, unknown>;
  /** Adresse für QR-Codes ("" = Adresse, unter der die App gerade geöffnet ist) */
  public_url: string;
  /** Nummer der ersten Wurst-Charge */
  batch_start: number;
  /** angebotene Karten, die erste erscheint zuerst */
  map_layers: MapLayer[];
}

export type MapLayer = "osm" | "topo" | "bayern" | "esri";

export type Sex = "m" | "w";

/** Erlegtes Stück (Strecke) */
export interface AnimalInput {
  species: string;
  sex: Sex | null;
  animal_type: string;
  /** YYYY-MM-DD */
  harvested_on: string;
  hunter: string;
  place: string;
  /** Gewicht aufgebrochen in g */
  dressed_weight_g: number | null;
  /** Position des Erlegeorts in Grad (beide oder keine) */
  lat: number | null;
  lon: number | null;
  /** nur für den Erfasser sichtbar: das ganze Stück bzw. der Erlegeort */
  private: boolean;
  place_private: boolean;
}

/** Erlegerfoto (Bild über `DataStore.photoUrl`) */
export interface Photo {
  id: number;
  name: string;
  /** nur für den Erfasser sichtbar */
  private: boolean;
}

export interface Animal extends AnimalInput {
  id: number;
  photos: Photo[];
  /** Name des Erfassers */
  creator: string;
  /** selbst erfasst: darf Privates festlegen */
  mine: boolean;
  /** Erfasser und Administratoren */
  can_edit: boolean;
}

/** Wurst-Charge (ein Wursttag); number null = nächste freie Nummer */
export interface BatchInput {
  number: number | null;
  produced_on: string;
  note: string;
}

export interface Batch extends BatchInput {
  id: number;
  number: number;
  can_edit: boolean;
}

/** Lagerort oder externer Empfänger (ohne Bestandsführung) */
export interface StorageLocationInput {
  name: string;
  external: boolean;
  /** Alterswarnung nach so vielen Tagen, null = keine */
  max_age_days: number | null;
  active: boolean;
}

/**
 * own = eigenes Lager, take = auch entnehmen und einlagern, view = nur ansehen,
 * give = nicht einsehbar, man kann dem Besitzer aber etwas übergeben
 */
export type StoreLevel = "own" | "take" | "view" | "give";

/** Platz, an dem etwas liegen kann; negative id = im Lager `store_id` nicht eingelagert */
export interface StorageLocation extends StorageLocationInput {
  id: number;
  sort: number;
  store_id: number;
  /** leer = eigenes Hauptlager */
  store_name: string;
  /** Besitzer des Lagers */
  owner: string;
  level: StoreLevel;
  /** hier darf eingelagert bzw. hierhin übergeben werden */
  can_put: boolean;
}

export type ShareLevel = "view" | "take";

export interface StoreInput {
  name: string;
  /** Freigabe für alle Benutzer */
  share_all: ShareLevel | null;
  shares: { user_id: string; level: ShareLevel }[];
}

/** Lager eines Benutzers; Freigaben sieht nur der Besitzer */
export interface Store extends StoreInput {
  id: number;
  owner: string;
  main: boolean;
  level: StoreLevel;
}

export interface Member {
  id: string;
  display_name: string;
}

/** Eine Zeile im Wildfleisch-Wizard */
export interface MeatItem {
  cut: string;
  weight_g: number | null;
  quantity: number;
}

export interface MeatJobData {
  species: string;
  items: MeatItem[];
  /** erlegtes Stück, aus dem die Packungen stammen */
  animal_id?: number | null;
  /** Lager-Codes in Druckreihenfolge */
  codes?: string[];
}

export interface SausageJobData {
  sausage_type: string;
  sausage_style: string;
  title: string;
  ingredients: string;
  weight: string;
  quantity: number;
  /** Mengen der Charge (Mengen-Schritt), daraus berechnete Anteile in `ingredients` */
  amounts?: RecipeRow[];
  batch_id?: number | null;
  /** Lager-Code des Produkts in seiner Charge */
  code?: string;
}

export type StockKind = "meat" | "sausage";

/** Angaben einer Fleisch-Packung im Lager */
export interface MeatPackData {
  species: string;
  cut: string;
  weight_g: number | null;
}

/** Angaben eines Wurst-Produkts im Lager */
export type SausagePackData = Pick<
  SausageJobData, "sausage_type" | "sausage_style" | "title" | "ingredients" | "weight"
>;

/** Menge an einem Ort; location_id null = im eigenen Lager noch nicht eingelagert, negativ = in einem anderen Lager */
export interface PlacementInput {
  location_id: number | null;
  quantity: number;
}

export interface Placement extends PlacementInput {
  /** liegt dort seit (YYYY-MM-DD) */
  since: string;
  /** übergeben von, bis es eingelagert ist */
  given_by?: string;
}

export interface StockItemInput {
  code: string;
  kind: StockKind;
  title: string;
  data: MeatPackData | SausagePackData;
  produced_on: string;
  animal_id?: number | null;
  batch_id?: number | null;
  placements: PlacementInput[];
}

export interface StockItem {
  id: number;
  code: string;
  kind: StockKind;
  title: string;
  data: MeatPackData | SausagePackData;
  produced_on: string;
  animal: Animal | null;
  batch: Batch | null;
  placements: Placement[];
  /** Packungen in Lagern, die nicht für mich freigegeben sind */
  elsewhere: number;
  can_delete: boolean;
}

export interface StockMove {
  id: number;
  action: "add" | "take" | "move";
  quantity: number;
  from_name: string;
  to_name: string;
  by_name: string;
  can_undo: boolean;
  created_at: string;
}

export interface StockItemDetail extends StockItem {
  moves: StockMove[];
}

/** Ein Label im Haushalt-Wizard (Behälter, Dose …) */
export interface HouseholdItem {
  name: string;
  extra: string;
  quantity: number;
  /** Abfüllung als YYYY-MM (leer = nicht drucken) */
  filled?: string;
  /** Mindesthaltbarkeit als YYYY-MM (leer = nicht drucken) */
  best_before?: string;
}

export interface HouseholdJobData {
  items: HouseholdItem[];
}

export type JobData = MeatJobData | SausageJobData | HouseholdJobData;

export interface PrintJob<D = JobData> {
  id: number;
  kind: LabelKind;
  title: string;
  template_id: number | null;
  template_name: string;
  production_date: string | null;
  data: D;
  label_count: number;
  reprint_of: number | null;
  created_at: string;
}

export interface PrintJobInput {
  kind: LabelKind;
  title: string;
  template_id: number | null;
  production_date: string | null;
  data: JobData;
  label_count: number;
  reprint_of?: number | null;
}

/** Ergebnis einer Inventur in Packungen */
export interface InventoryResult {
  missing: number;
  moved: number;
  added: number;
}

/** Sicherung auf dem Server */
export interface BackupFile {
  name: string;
  size: number;
  created_at: string;
}

/** Bewegungsdaten: Bestand samt Buchungen, Strecke, Chargen, Druck-Historie */
export type MovementArea = "stock" | "animals" | "batches" | "history";
