import type { ExportedLabelTemplate } from "$/types";
import type {
  Animal, AnimalInput, AppSettings, Batch, BatchInput, LabelKind, MasterItem, MasterItemInput, MasterKind, PrintJob, PrintJobInput, StorageLocation,
  StorageLocationInput, TemplateFull, TemplateKind, TemplateSummary,
} from "./types";

/**
 * Zugriff auf alle gespeicherten Daten. Die Oberfläche spricht nur über dieses Interface,
 * damit später z. B. eine eigenständige App (Capacitor/iOS) eine lokale Variante einsetzen kann.
 */
export interface DataStore {
  listMaster(kind: MasterKind, includeInactive?: boolean): Promise<MasterItem[]>;
  createMaster(kind: MasterKind, item: MasterItemInput): Promise<MasterItem>;
  updateMaster(kind: MasterKind, id: number, item: MasterItemInput): Promise<MasterItem>;
  deleteMaster(kind: MasterKind, id: number): Promise<void>;
  deleteMasterMany(kind: MasterKind, ids: number[]): Promise<void>;
  reorderMaster(kind: MasterKind, ids: number[]): Promise<void>;
  /** alle Einträge des Bereichs durch die Startwerte ersetzen */
  restoreMaster(kind: MasterKind): Promise<MasterItem[]>;

  listTemplates(kind?: LabelKind): Promise<TemplateSummary[]>;
  getTemplate(id: number): Promise<TemplateFull>;
  createTemplate(name: string, kind: TemplateKind, label: ExportedLabelTemplate): Promise<TemplateFull>;
  updateTemplate(
    id: number,
    patch: { name?: string; kind?: TemplateKind; label?: ExportedLabelTemplate },
  ): Promise<TemplateFull>;
  duplicateTemplate(id: number): Promise<TemplateFull>;
  deleteTemplate(id: number): Promise<void>;
  restoreDefaultTemplates(): Promise<{ restored: number }>;
  /** Vorschaubild setzen, ohne das Template als bearbeitet zu markieren */
  setTemplateThumbnail(id: number, thumbnail: string): Promise<void>;

  listHistory(opts?: { kind?: LabelKind; q?: string; limit?: number; offset?: number }): Promise<{
    items: PrintJob[];
    total: number;
  }>;
  getHistory(id: number): Promise<PrintJob>;
  addHistory(job: PrintJobInput): Promise<PrintJob>;
  deleteHistory(id: number): Promise<void>;

  getSettings(): Promise<AppSettings>;
  saveSettings(s: Partial<AppSettings>): Promise<AppSettings>;

  getAssets<T>(kind: AssetKind): Promise<T[]>;
  saveAssets<T>(kind: AssetKind, items: T[]): Promise<T[]>;
  restorePictograms<T>(): Promise<T[]>;

  /** erlegte Stücke, neueste zuerst */
  listAnimals(): Promise<Animal[]>;
  createAnimal(animal: AnimalInput): Promise<Animal>;
  updateAnimal(id: number, animal: AnimalInput): Promise<Animal>;
  deleteAnimal(id: number): Promise<void>;

  /** Wurst-Chargen, höchste Nummer zuerst */
  listBatches(): Promise<Batch[]>;
  nextBatchNumber(): Promise<number>;
  createBatch(batch: BatchInput): Promise<Batch>;
  updateBatch(id: number, batch: BatchInput): Promise<Batch>;
  deleteBatch(id: number): Promise<void>;

  /** Lagerorte, danach externe Empfänger */
  listLocations(): Promise<StorageLocation[]>;
  createLocation(location: StorageLocationInput): Promise<StorageLocation>;
  updateLocation(id: number, location: StorageLocationInput): Promise<StorageLocation>;
  deleteLocation(id: number): Promise<void>;
  reorderLocations(ids: number[]): Promise<void>;
}

export type AssetKind = "fonts" | "icons" | "pictograms";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

/** DataStore über die REST-API des WaidLabel-Servers */
export class HttpDataStore implements DataStore {
  constructor(private base = "/api") {}

  private async req<T>(method: string, path: string, body?: unknown): Promise<T> {
    const res = await fetch(this.base + path, {
      method,
      headers: body !== undefined ? { "Content-Type": "application/json" } : undefined,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
    if (!res.ok) {
      let msg = `${res.status} ${res.statusText}`;
      try {
        const data = await res.json();
        if (typeof data.detail === "string") msg = data.detail;
        else if (Array.isArray(data.detail)) msg = data.detail.map((d: { msg: string }) => d.msg).join("; ");
      } catch {
        /* keine JSON-Antwort */
      }
      throw new ApiError(res.status, msg);
    }
    return res.status === 204 ? (undefined as T) : ((await res.json()) as T);
  }

  listMaster = (kind: MasterKind, includeInactive = false) =>
    this.req<MasterItem[]>("GET", `/master/${kind}${includeInactive ? "?include_inactive=true" : ""}`);
  createMaster = (kind: MasterKind, item: MasterItemInput) => this.req<MasterItem>("POST", `/master/${kind}`, item);
  updateMaster = (kind: MasterKind, id: number, item: MasterItemInput) =>
    this.req<MasterItem>("PUT", `/master/${kind}/${id}`, item);
  deleteMaster = (kind: MasterKind, id: number) => this.req<void>("DELETE", `/master/${kind}/${id}`);
  deleteMasterMany = (kind: MasterKind, ids: number[]) => this.req<void>("POST", `/master/${kind}/delete`, { ids });
  reorderMaster = (kind: MasterKind, ids: number[]) => this.req<void>("POST", `/master/${kind}/reorder`, { ids });
  restoreMaster = (kind: MasterKind) => this.req<MasterItem[]>("POST", `/master/${kind}/restore-defaults`);

  listTemplates = (kind?: LabelKind) => this.req<TemplateSummary[]>("GET", `/templates${kind ? `?kind=${kind}` : ""}`);
  getTemplate = (id: number) => this.req<TemplateFull>("GET", `/templates/${id}`);
  createTemplate = (name: string, kind: TemplateKind, label: ExportedLabelTemplate) =>
    this.req<TemplateFull>("POST", "/templates", { name, kind, label });
  updateTemplate = (id: number, patch: { name?: string; kind?: TemplateKind; label?: ExportedLabelTemplate }) =>
    this.req<TemplateFull>("PATCH", `/templates/${id}`, patch);
  duplicateTemplate = (id: number) => this.req<TemplateFull>("POST", `/templates/${id}/duplicate`);
  deleteTemplate = (id: number) => this.req<void>("DELETE", `/templates/${id}`);
  restoreDefaultTemplates = () => this.req<{ restored: number }>("POST", "/templates/restore-defaults");
  setTemplateThumbnail = (id: number, thumbnail: string) =>
    this.req<void>("PUT", `/templates/${id}/thumbnail`, { thumbnail });

  listHistory = (opts: { kind?: LabelKind; q?: string; limit?: number; offset?: number } = {}) => {
    const p = new URLSearchParams();
    for (const [k, v] of Object.entries(opts)) if (v !== undefined && v !== "") p.set(k, String(v));
    return this.req<{ items: PrintJob[]; total: number }>("GET", `/history?${p}`);
  };
  getHistory = (id: number) => this.req<PrintJob>("GET", `/history/${id}`);
  addHistory = (job: PrintJobInput) => this.req<PrintJob>("POST", "/history", job);
  deleteHistory = (id: number) => this.req<void>("DELETE", `/history/${id}`);

  getSettings = () => this.req<AppSettings>("GET", "/settings");
  saveSettings = (s: Partial<AppSettings>) => this.req<AppSettings>("PUT", "/settings", s);

  getAssets = <T>(kind: AssetKind) => this.req<T[]>("GET", `/assets/${kind}`);
  saveAssets = <T>(kind: AssetKind, items: T[]) => this.req<T[]>("PUT", `/assets/${kind}`, items);
  restorePictograms = <T>() => this.req<T[]>("POST", "/assets/pictograms/restore-defaults");

  listAnimals = () => this.req<Animal[]>("GET", "/animals");
  createAnimal = (animal: AnimalInput) => this.req<Animal>("POST", "/animals", animal);
  updateAnimal = (id: number, animal: AnimalInput) => this.req<Animal>("PUT", `/animals/${id}`, animal);
  deleteAnimal = (id: number) => this.req<void>("DELETE", `/animals/${id}`);

  listBatches = () => this.req<Batch[]>("GET", "/batches");
  nextBatchNumber = async () => (await this.req<{ number: number }>("GET", "/batches/next-number")).number;
  createBatch = (batch: BatchInput) => this.req<Batch>("POST", "/batches", batch);
  updateBatch = (id: number, batch: BatchInput) => this.req<Batch>("PUT", `/batches/${id}`, batch);
  deleteBatch = (id: number) => this.req<void>("DELETE", `/batches/${id}`);

  listLocations = () => this.req<StorageLocation[]>("GET", "/locations");
  createLocation = (location: StorageLocationInput) => this.req<StorageLocation>("POST", "/locations", location);
  updateLocation = (id: number, location: StorageLocationInput) =>
    this.req<StorageLocation>("PUT", `/locations/${id}`, location);
  deleteLocation = (id: number) => this.req<void>("DELETE", `/locations/${id}`);
  reorderLocations = (ids: number[]) => this.req<void>("POST", "/locations/reorder", { ids });
}

export const store: DataStore = new HttpDataStore();
