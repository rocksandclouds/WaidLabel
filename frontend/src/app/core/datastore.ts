import { ApiError, request } from "./api";
import type { PreparedPhoto } from "./photo";
import type { ExportedLabelTemplate } from "$/types";
import { setPublicUrl } from "./stock";
import type {
  Animal, AnimalInput, AppSettings, BackupFile, Batch, BatchInput, InventoryResult, LabelKind, Member, MasterItem, MasterItemInput, MasterKind, MovementArea, Photo, PrintJob, PlacementInput, PrintJobInput, StockItem,
  StockItemDetail, StockItemInput, StorageLocation,
  StorageLocationInput, Store, StoreInput, TemplateFull, TemplateKind, TemplateSummary,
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
  addAnimalPhoto(animalId: number, photo: PreparedPhoto): Promise<Photo>;
  updateAnimalPhoto(photoId: number, patch: { private: boolean }): Promise<Photo>;
  deleteAnimalPhoto(photoId: number): Promise<void>;
  photoUrl(photo: Photo, thumb?: boolean): string;

  /** Wurst-Chargen, höchste Nummer zuerst */
  listBatches(): Promise<Batch[]>;
  nextBatchNumber(): Promise<number>;
  createBatch(batch: BatchInput): Promise<Batch>;
  updateBatch(id: number, batch: BatchInput): Promise<Batch>;
  deleteBatch(id: number): Promise<void>;

  /** eigene, freigegebene und solche, an deren Besitzer man etwas übergeben kann */
  listStores(): Promise<Store[]>;
  createStore(data: StoreInput): Promise<Store>;
  updateStore(id: number, data: StoreInput): Promise<Store>;
  deleteStore(id: number): Promise<void>;
  /** alle Benutzer, zum Freigeben */
  listMembers(): Promise<Member[]>;

  /** Lagerorte, danach externe Empfänger, danach „nicht eingelagert“ weiterer Lager (negative id) */
  listLocations(): Promise<StorageLocation[]>;
  createLocation(location: StorageLocationInput & { store_id: number }): Promise<StorageLocation>;
  updateLocation(id: number, location: StorageLocationInput): Promise<StorageLocation>;
  deleteLocation(id: number): Promise<void>;
  reorderLocations(ids: number[]): Promise<void>;

  /** freie Lager-Codes für den nächsten Druck */
  newCodes(count: number): Promise<string[]>;
  /** einbuchen und (mit job) im selben Schritt in der Historie speichern */
  bookStock(items: StockItemInput[], job?: PrintJobInput): Promise<{ items: StockItem[]; job: PrintJob | null }>;
  /** Ältestes zuerst; ohne includeEmpty nur, was noch da (nicht extern) ist */
  listStock(opts?: { batchId?: number; includeEmpty?: boolean }): Promise<StockItem[]>;
  getStockItem(code: string): Promise<StockItemDetail>;
  takeStock(code: string, from: PlacementInput): Promise<StockItemDetail>;
  moveStock(code: string, from: number | null, to: number | null, quantity: number): Promise<StockItemDetail>;
  undoStockMove(moveId: number): Promise<StockItemDetail>;
  deleteStockItem(code: string): Promise<void>;
  /** Bestand eines Orts auf die gezählten Mengen (je Code) setzen */
  saveInventory(locationId: number, counts: Record<string, number>): Promise<InventoryResult>;

  /** Vollsicherung (Datenbank + Fotos) zum Herunterladen */
  backupUrl(): string;
  listBackups(): Promise<BackupFile[]>;
  /** Sicherung vom Server (Name) oder als Datei einspielen; liefert die Sicherung des bisherigen Stands */
  restoreBackup(source: string | File): Promise<{ previous: string }>;
  movementCounts(): Promise<Record<MovementArea, number>>;
  clearMovements(areas: MovementArea[]): Promise<{ previous: string }>;
}

export type AssetKind = "fonts" | "icons" | "pictograms";

export { ApiError };

/** DataStore über die REST-API des WaidLabel-Servers */
export class HttpDataStore implements DataStore {
  constructor(private base = "/api") {}

  private req = <T>(method: string, path: string, body?: unknown) => request<T>(method, this.base + path, body);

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

  // Adresse für QR-Codes gleich übernehmen: wer druckt, lädt vorher die Einstellungen
  private applySettings = (s: AppSettings) => {
    setPublicUrl(s.public_url);
    return s;
  };
  getSettings = async () => this.applySettings(await this.req<AppSettings>("GET", "/settings"));
  saveSettings = async (s: Partial<AppSettings>) =>
    this.applySettings(await this.req<AppSettings>("PUT", "/settings", s));

  getAssets = <T>(kind: AssetKind) => this.req<T[]>("GET", `/assets/${kind}`);
  saveAssets = <T>(kind: AssetKind, items: T[]) => this.req<T[]>("PUT", `/assets/${kind}`, items);
  restorePictograms = <T>() => this.req<T[]>("POST", "/assets/pictograms/restore-defaults");

  listAnimals = () => this.req<Animal[]>("GET", "/animals");
  createAnimal = (animal: AnimalInput) => this.req<Animal>("POST", "/animals", animal);
  updateAnimal = (id: number, animal: AnimalInput) => this.req<Animal>("PUT", `/animals/${id}`, animal);
  deleteAnimal = (id: number) => this.req<void>("DELETE", `/animals/${id}`);
  addAnimalPhoto = (animalId: number, { image, thumb }: PreparedPhoto) =>
    this.req<Photo>("POST", `/animals/${animalId}/photos`, { image, thumb });
  updateAnimalPhoto = (photoId: number, patch: { private: boolean }) =>
    this.req<Photo>("PATCH", `/photos/${photoId}`, patch);
  deleteAnimalPhoto = (photoId: number) => this.req<void>("DELETE", `/photos/${photoId}`);
  photoUrl = (photo: Photo, thumb = false) => `${this.base}/photos/${photo.name}.jpg${thumb ? "?thumb=true" : ""}`;

  listBatches = () => this.req<Batch[]>("GET", "/batches");
  nextBatchNumber = async () => (await this.req<{ number: number }>("GET", "/batches/next-number")).number;
  createBatch = (batch: BatchInput) => this.req<Batch>("POST", "/batches", batch);
  updateBatch = (id: number, batch: BatchInput) => this.req<Batch>("PUT", `/batches/${id}`, batch);
  deleteBatch = (id: number) => this.req<void>("DELETE", `/batches/${id}`);

  listStores = () => this.req<Store[]>("GET", "/stores");
  createStore = (data: StoreInput) => this.req<Store>("POST", "/stores", data);
  updateStore = (id: number, data: StoreInput) => this.req<Store>("PUT", `/stores/${id}`, data);
  deleteStore = (id: number) => this.req<void>("DELETE", `/stores/${id}`);
  listMembers = () => this.req<Member[]>("GET", "/members");

  listLocations = () => this.req<StorageLocation[]>("GET", "/locations");
  createLocation = (location: StorageLocationInput & { store_id: number }) => this.req<StorageLocation>("POST", "/locations", location);
  updateLocation = (id: number, location: StorageLocationInput) =>
    this.req<StorageLocation>("PUT", `/locations/${id}`, location);
  deleteLocation = (id: number) => this.req<void>("DELETE", `/locations/${id}`);
  reorderLocations = (ids: number[]) => this.req<void>("POST", "/locations/reorder", { ids });

  newCodes = async (count: number) =>
    (await this.req<{ codes: string[] }>("POST", "/stock/codes", { count })).codes;
  bookStock = (items: StockItemInput[], job?: PrintJobInput) =>
    this.req<{ items: StockItem[]; job: PrintJob | null }>("POST", "/stock/book", { items, job: job ?? null });
  listStock = (opts: { batchId?: number; includeEmpty?: boolean } = {}) => {
    const p = new URLSearchParams();
    if (opts.batchId !== undefined) p.set("batch_id", String(opts.batchId));
    if (opts.includeEmpty) p.set("include_empty", "true");
    return this.req<StockItem[]>("GET", `/stock?${p}`);
  };
  getStockItem = (code: string) => this.req<StockItemDetail>("GET", `/stock/${encodeURIComponent(code)}`);
  takeStock = (code: string, from: PlacementInput) =>
    this.req<StockItemDetail>("POST", `/stock/${encodeURIComponent(code)}/take`, from);
  moveStock = (code: string, from: number | null, to: number | null, quantity: number) =>
    this.req<StockItemDetail>("POST", `/stock/${encodeURIComponent(code)}/move`, { from_id: from, to_id: to, quantity });
  undoStockMove = (moveId: number) => this.req<StockItemDetail>("POST", `/stock/moves/${moveId}/undo`);
  saveInventory = (locationId: number, counts: Record<string, number>) =>
    this.req<InventoryResult>("POST", "/stock/inventory", { location_id: locationId, counts });
  deleteStockItem = (code: string) => this.req<void>("DELETE", `/stock/${encodeURIComponent(code)}`);

  backupUrl = () => `${this.base}/backup/download`;
  listBackups = () => this.req<BackupFile[]>("GET", "/backup");
  restoreBackup = (source: string | File) =>
    typeof source === "string"
      ? this.req<{ previous: string }>("POST", "/backup/restore", { name: source })
      : this.req<{ previous: string }>("POST", "/backup/upload", source);
  movementCounts = () => this.req<Record<MovementArea, number>>("GET", "/backup/movements");
  clearMovements = (areas: MovementArea[]) => this.req<{ previous: string }>("POST", "/backup/movements/clear", { areas });
}

export const store: DataStore = new HttpDataStore();
