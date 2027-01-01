<script lang="ts">
  import { onMount } from "svelte";
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import { Toasts } from "$/utils/toasts";
  import { store } from "../core/datastore";
  import { KINDS } from "../core/kinds";
  import { formatDate, formatWeight, todayIso } from "../core/placeholders";
  import { ageRange, ageText, canTake, daysBetween, groupStock, isOverdue, packWeight, placeName, stockTotals, type StockRow, type StockTile } from "../core/stock";
  import { matchPictograms, pictogramsFor, type Pictogram } from "../core/pictograms";
  import FoodIcon from "./FoodIcon.svelte";
  import GivenNotice from "./GivenNotice.svelte";
  import type { StockItem, StockKind, StorageLocation } from "../core/types";

  const KIND_FILTER: [StockKind | "", string][] = [["", "Alle"], ["meat", "Fleisch"], ["sausage", "Wurst"]];

  type View = "species" | "location" | "list";
  const VIEWS: [View, string][] = [["species", "Wildart"], ["location", "Lagerort"], ["list", "Liste"]];
  const VIEW_KEY = "waidlabel.stockView";
  const savedView = (): View => {
    try {
      const v = localStorage.getItem(VIEW_KEY);
      return VIEWS.find(([key]) => key === v)?.[0] ?? "species";
    } catch {
      return "species";
    }
  };

  const MAIN = "main";
  const ALL = "all";
  const STORE_KEY = "waidlabel.stockStore";
  const savedStore = (): string => {
    try {
      return localStorage.getItem(STORE_KEY) ?? MAIN;
    } catch {
      return MAIN;
    }
  };

  let view = $state<View>(savedView());
  /** gewähltes Lager: eigenes Hauptlager, alle oder die ID */
  let pickedStore = $state(savedStore());
  /** aufgeklappte Box */
  let open = $state("");
  let pictograms = $state<Pictogram[]>([]);
  let items = $state<StockItem[]>([]);
  let locations = $state<StorageLocation[]>([]);
  let loading = $state(true);
  let kind = $state<StockKind | "">("");
  /** "" = alle Orte, "none" = nicht eingelagert, sonst ID */
  let place = $state("");
  let onlyOverdue = $state(false);
  let q = $state("");
  let taken = $state<{ moveId: number; title: string } | null>(null);
  let busy = $state(false);

  const today = todayIso();

  const load = async () => {
    try {
      [items, locations] = await Promise.all([store.listStock(), store.listLocations()]);
    } catch (e) {
      Toasts.error(e);
    } finally {
      loading = false;
    }
  };
  onMount(() => {
    void load();
    // ohne Bilder geht es auch, dann steht das allgemeine Symbol in der Box
    store.getAssets<Pictogram>("pictograms").then((p) => (pictograms = p)).catch(() => {});
  });

  const setView = (v: View) => {
    view = v;
    open = "";
    try {
      localStorage.setItem(VIEW_KEY, v);
    } catch {
      /* ignorieren */
    }
  };

  const storeOf = (l: StorageLocation | undefined) => (l?.store_name ? String(l.store_id) : MAIN);
  /** einsehbare Lager außer dem eigenen Hauptlager */
  const others = $derived([...new Map(locations.filter((l) => l.store_name && l.level !== "give").map((l) => [String(l.store_id), l.store_name]))]);
  // Freigabe kann inzwischen weg sein
  const current = $derived(pickedStore === ALL || others.some(([id]) => id === pickedStore) ? (others.length ? pickedStore : MAIN) : MAIN);
  const setStore = (id: string) => {
    pickedStore = id;
    place = open = "";
    try {
      localStorage.setItem(STORE_KEY, id);
    } catch {
      /* ignorieren */
    }
  };
  /** innerhalb eines Lagers genügt der Ort */
  const nameOf = (l: StorageLocation | undefined): string =>
    !l ? "nicht eingelagert" : current === ALL ? placeName(l.id, locations) : l.name;

  /** eine Zeile je Artikel und Ort, am längsten gelagert zuerst; Externes zählt nicht zum Bestand */
  const rows = $derived.by<StockRow[]>(() =>
    items
      .flatMap((item) =>
        item.placements.map((p) => {
          const loc = locations.find((l) => l.id === p.location_id);
          return { item, p, loc, days: daysBetween(p.since, today), overdue: isOverdue(p, loc, today) };
        }),
      )
      .filter((r) => !r.loc?.external && (current === ALL || storeOf(r.loc) === current))
      .sort((a, b) => Number(b.overdue) - Number(a.overdue) || a.p.since.localeCompare(b.p.since)),
  );
  const overdueCount = $derived(rows.filter((r) => r.overdue).reduce((n, r) => n + r.p.quantity, 0));
  /** ohne festen Ort: null im Hauptlager, negativ in den anderen */
  const placeKey = (id: number | null) => (id === null || id < 0 ? "none" : String(id));
  const unplaced = $derived(rows.some((r) => placeKey(r.p.location_id) === "none"));
  const places = $derived(locations.filter((l) => l.id > 0 && !l.external && (current === ALL || storeOf(l) === current)));

  const visible = $derived.by(() => {
    const needle = q.trim().toLowerCase();
    return rows.filter(({ item, p, overdue }) => {
      if (kind && item.kind !== kind) return false;
      if (place && placeKey(p.location_id) !== place) return false;
      if (onlyOverdue && !overdue) return false;
      const text = [item.title, item.code, item.batch ? `#${item.batch.number}` : "", item.animal?.animal_type, item.animal?.place].join(" ");
      return !needle || text.toLowerCase().includes(needle);
    });
  });
  const totals = $derived(stockTotals(visible));
  const sections = $derived(view === "list" ? [] : groupStock(visible, view, locations, nameOf));

  const packs = (n: number) => `${n} Packung${n === 1 ? "" : "en"}`;
  const picsOf = (kind: StockKind, species: string) => matchPictograms(species, pictogramsFor(pictograms, kind));
  /** Produktionsdatum; Alter nur, wenn es von der Lagerdauer abweicht (z. B. nach dem Umlagern) */
  const producedText = (r: StockRow): string => {
    const age = ageText(daysBetween(r.item.produced_on, today));
    return `${formatDate(r.item.produced_on)}${age === ageText(r.days) ? "" : ` (Alter: ${age})`}`;
  };
  /** "2 × Gefriertruhe · 1 × Kühlschrank" */
  const placesOf = (t: StockTile): string => {
    const n = new Map<string, number>();
    for (const r of t.rows) {
      const name = nameOf(r.loc);
      n.set(name, (n.get(name) ?? 0) + r.p.quantity);
    }
    return n.size === 1 ? [...n.keys()][0] : [...n].map(([name, q]) => `${q}\u00a0×\u00a0${name}`).join(" · ");
  };

  const take = async (r: StockRow) => {
    if (busy) return;
    busy = true;
    try {
      const res = await store.takeStock(r.item.code, { location_id: r.p.location_id, quantity: 1 });
      taken = { moveId: res.moves[0].id, title: r.item.title };
      await load();
    } catch (e) {
      Toasts.error(e);
    } finally {
      busy = false;
    }
  };

  const undo = async () => {
    if (!taken || busy) return;
    busy = true;
    try {
      await store.undoStockMove(taken.moveId);
      taken = null;
      await load();
    } catch (e) {
      Toasts.error(e);
    } finally {
      busy = false;
    }
  };
</script>

<div class="d-flex flex-wrap gap-2 mb-2">
  <input class="form-control flex-grow-1" style="flex-basis: 12rem; width: auto" placeholder="Suchen oder Code …" aria-label="Suchen" bind:value={q} />
  <a class="btn btn-success" href="#/scan"><MdIcon icon="qr_code_scanner" /> Scannen</a>
  <a class="btn btn-outline-secondary" href="#/inventur"><MdIcon icon="fact_check" /> Inventur</a>
  <a class="btn btn-outline-secondary" href="#/lager/neu"><MdIcon icon="add" /> Von Hand erfassen</a>
</div>
<div class="d-flex flex-wrap gap-2 mb-3">
  <div class="btn-group">
    {#each KIND_FILTER as [value, label] (value)}
      <button class="btn {kind === value ? 'btn-secondary' : 'btn-outline-secondary'}" aria-pressed={kind === value} onclick={() => (kind = value)}>{label}</button>
    {/each}
  </div>
  <div class="btn-group ms-md-auto order-md-last" role="group" aria-label="Ansicht">
    {#each VIEWS as [value, label] (value)}
      <button class="btn {view === value ? 'btn-secondary' : 'btn-outline-secondary'}" aria-pressed={view === value} onclick={() => setView(value)}>{label}</button>
    {/each}
  </div>
  {#if others.length}
    <select class="form-select w-auto" aria-label="Lager" bind:value={() => current, setStore}>
      <option value={MAIN}>Mein Lager</option>
      {#each others as [id, name] (id)}<option value={id}>{name}</option>{/each}
      <option value={ALL}>Alle Lager</option>
    </select>
  {/if}
  <select class="form-select w-auto" aria-label="Lagerort" bind:value={place}>
    <option value="">Alle Orte</option>
    {#if unplaced}<option value="none">nicht eingelagert</option>{/if}
    {#each places as l (l.id)}<option value={String(l.id)}>{nameOf(l)}</option>{/each}
  </select>
</div>

<GivenNotice {items} onShow={() => { setStore(MAIN); place = "none"; setView("list"); }} />

{#if overdueCount}
  <button class="alert alert-warning py-2 w-100 text-start" aria-pressed={onlyOverdue} onclick={() => (onlyOverdue = !onlyOverdue)}>
    <MdIcon icon="warning" /> {overdueCount} Packung{overdueCount === 1 ? " liegt" : "en liegen"} zu lange.
    <span class="text-decoration-underline">{onlyOverdue ? "Alles anzeigen" : "Nur diese anzeigen"}</span>
  </button>
{/if}

{#if loading}
  <div class="spinner-border"></div>
{:else if !rows.length}
  <div class="text-secondary fst-italic">{current === MAIN ? "Das Lager ist leer. Gedruckte Wildfleisch- und Wurst-Etiketten werden hier automatisch eingebucht." : "Hier liegt gerade nichts."}</div>
{:else}
  <div class="small text-secondary mb-2">
    {packs(totals.count)}{totals.grams ? ` · ${formatWeight(totals.grams)} Wildfleisch` : ""}
  </div>
  {#if view !== "list"}
    {#each sections as s (s.key)}
      {@const headPics = s.kind === "species" ? picsOf("meat", s.title) : []}
      <section class="mb-4">
        <h3 class="wl-stock-head">
          <span class="wl-icon-box">
            {#if s.kind === "location"}
              <MdIcon icon={s.key === "none" || s.key.startsWith("-") ? "help_outline" : "kitchen"} />
            {:else}
              {#each headPics as p (p.name)}<img class="wl-pic" src={p.data} alt="" />{:else}<FoodIcon kind={s.kind === "sausage" ? "sausage" : "meat"} />{/each}
            {/if}
          </span>
          <span class="me-auto">{s.title}</span>
          <span class="small text-secondary fw-normal text-end">{packs(s.count)}{s.grams ? ` · ${formatWeight(s.grams)}` : ""}</span>
        </h3>
        <div class="wl-stock-grid">
          {#each s.tiles as t (t.key)}
            {@const isOpen = open === t.key}
            {@const pics = s.kind === "species" ? [] : picsOf(t.kind, t.species)}
            <button class="wl-stock-tile" class:open={isOpen} class:overdue={t.overdue} aria-expanded={isOpen} onclick={() => (open = isOpen ? "" : t.key)}>
              <span class="d-flex align-items-center gap-1 w-100">
                {#if s.kind !== "species"}
                  {#each pics as p (p.name)}<img class="wl-pic" src={p.data} alt="" />{:else}<FoodIcon kind={t.kind} />{/each}
                {/if}
                <span class="wl-stock-count" class:ms-auto={s.kind !== "species"}>{t.count}<small>×</small></span>
                {#if t.overdue}<span class="ms-auto text-danger" title="Liegt zu lange"><MdIcon icon="warning" /></span>{/if}
              </span>
              <span class="fw-semibold wl-stock-name">{s.kind === "location" && t.kind === "meat" ? `${t.species} – ${t.name}` : t.name}</span>
              <span class="small text-secondary mt-auto">
                {t.grams ? formatWeight(t.grams) : packWeight(t.rows[0].item, formatWeight)}
                {#if s.kind !== "location"}<br />{placesOf(t)}{/if}
                <br /><span class:text-danger={t.overdue} title="Lagerdauer"><MdIcon icon="schedule" /> {ageRange(t.rows.map((r) => r.days))}</span>
              </span>
            </button>
            {#if isOpen}
              <div class="list-group wl-stock-detail">
                {#each t.rows as r (`${r.item.id}-${r.p.location_id}`)}
                  <div class="list-group-item d-flex align-items-center gap-2">
                    <a class="flex-grow-1 text-body text-decoration-none" style="min-width: 0" href="#/s/{r.item.code}">
                      <div class="fw-semibold">
                        {[r.p.quantity > 1 ? `${r.p.quantity} ×` : "", packWeight(r.item, formatWeight)].filter(Boolean).join(" ") || r.item.title}
                        <span class="font-monospace small text-secondary fw-normal ms-1">{r.item.code}</span>
                      </div>
                      <div class="small {r.overdue ? 'text-danger' : 'text-secondary'}">
                        {[s.kind === "location" ? "" : nameOf(r.loc), `Lagerdauer: ${ageText(r.days)}`, r.item.batch ? `Charge #${r.item.batch.number}` : "", producedText(r)].filter(Boolean).join(" · ")}
                      </div>
                    </a>
                    {#if canTake(r.p.location_id, locations)}
                    <button class="btn btn-sm btn-outline-secondary flex-shrink-0" disabled={busy} title="Eine Packung entnehmen" onclick={() => take(r)}>
                      <MdIcon icon="remove" /> Entnehmen
                    </button>
                    {/if}
                  </div>
                {/each}
              </div>
            {/if}
          {/each}
        </div>
      </section>
    {:else}
      <div class="text-secondary fst-italic">Nichts gefunden.</div>
    {/each}
  {:else}
  <div class="list-group">
    {#each visible as r (`${r.item.id}-${r.p.location_id}`)}
      <div class="list-group-item d-flex align-items-center gap-2">
        <a class="flex-grow-1 text-body text-decoration-none" style="min-width: 0" href="#/s/{r.item.code}">
          <div class="fw-semibold">
            {r.p.quantity > 1 ? `${r.p.quantity} × ` : ""}{r.item.title}
          </div>
          <div class="small text-secondary">
            <span class="badge wl-badge-{r.item.kind}">{KINDS[r.item.kind].short}</span>
            {[packWeight(r.item, formatWeight), r.item.batch ? `Charge #${r.item.batch.number}` : "", formatDate(r.item.produced_on)].filter(Boolean).join(" · ")}
          </div>
          <div class="small {r.overdue ? 'text-danger' : 'text-secondary'}">
            {#if r.overdue}<MdIcon icon="warning" />{/if}
            {nameOf(r.loc)}{r.p.given_by ? `, von ${r.p.given_by}` : ""} · {ageText(r.days)}
          </div>
        </a>
        {#if canTake(r.p.location_id, locations)}
        <button class="btn btn-sm btn-outline-secondary flex-shrink-0" disabled={busy} title="Eine Packung entnehmen" onclick={() => take(r)}>
          <MdIcon icon="remove" /> Entnehmen
        </button>
        {/if}
      </div>
    {:else}
      <div class="list-group-item text-secondary fst-italic">Nichts gefunden.</div>
    {/each}
  </div>
  {/if}
{/if}

{#if taken}
  <div class="alert alert-success d-flex align-items-center gap-2 py-2 mb-0 wl-stock-taken">
    <span class="me-auto">Entnommen: {taken.title}</span>
    <button class="btn btn-sm btn-outline-success" disabled={busy} onclick={undo}><MdIcon icon="undo" /> Rückgängig</button>
  </div>
{/if}

<style>
  .wl-stock-head {
    display: flex;
    align-items: center;
    gap: 0.6rem;
    font-size: 1.1rem;
    font-weight: 600;
    margin-bottom: 0.6rem;
  }
  /* dense: Boxen rücken neben der geöffneten auf, die Packungen stehen darunter über die ganze Breite */
  .wl-stock-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(9.5rem, 1fr));
    grid-auto-flow: dense;
    gap: 0.6rem;
  }
  .wl-stock-tile {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: 0.2rem;
    min-width: 0;
    padding: 0.7rem 0.8rem;
    text-align: start;
    color: inherit;
    background: var(--wl-surface);
    border: 1px solid var(--bs-border-color);
    border-radius: 0.75rem;
    box-shadow: var(--wl-shadow);
  }
  .wl-stock-tile:hover,
  .wl-stock-tile.open {
    border-color: var(--wl-green);
  }
  .wl-stock-tile.open {
    background: var(--wl-green-soft);
  }
  .wl-stock-tile.overdue:not(.open) {
    border-color: var(--bs-danger);
  }
  .wl-stock-tile img {
    width: 2rem;
    height: 2rem;
    object-fit: contain;
  }
  .wl-stock-count {
    font-size: 1.5rem;
    font-weight: 700;
    line-height: 1.2;
    color: var(--wl-green);
  }
  .wl-stock-count small {
    font-size: 0.65em;
    margin-left: 0.1em;
  }
  .wl-stock-name {
    max-width: 100%;
    line-height: 1.25;
    overflow-wrap: break-word;
    hyphens: auto;
  }
  .wl-stock-detail {
    grid-column: 1 / -1;
  }
  .wl-stock-taken {
    position: sticky;
    bottom: 0.75rem;
    z-index: 5;
    margin-top: 1rem;
  }
</style>
