import type { ExportedLabelTemplate } from "$/types";

export type LabelKind = "meat" | "sausage" | "household";
export type TemplateKind = LabelKind | "any";
export type MasterKind = "species" | "cut" | "sausage_type" | "sausage_style" | "household_item";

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
