<script lang="ts">
  import { onMount } from "svelte";
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import { Toasts } from "$/utils/toasts";
  import LocationSelect from "../components/LocationSelect.svelte";
  import Scanner from "../components/Scanner.svelte";
  import { store } from "../core/datastore";
  import { formatDate, formatWeight, todayIso } from "../core/placeholders";
  import { beep } from "../core/scanner";
  import { ageText, animalTitle, canTake, daysBetween, isOverdue, packWeight, placementText, placeName } from "../core/stock";
  import type { Placement, StockItemDetail, StorageLocation } from "../core/types";

  /** Serie: jeder Scan bucht sofort eine Packung */
  type Series = { action: "take"; from: number | null } | { action: "move"; from: number | null; to: number | null };
  interface LogEntry {
    key: number;
    ok: boolean;
    text: string;
    /** zum Rückgängigmachen */
    moveId?: number;
  }

  /** Serie endet von selbst, damit später nichts versehentlich gebucht wird */
  const SERIES_TIMEOUT_MS = 120_000;

  let locations = $state<StorageLocation[]>([]);
  let item = $state<StockItemDetail | null>(null);
  let from = $state<number | null>(null);
  let quantity = $state(1);
  let moving = $state(false);
  let target = $state<number | null>(null);
  let remember = $state(false);
  let series = $state<Series | null>(null);
  let log = $state<LogEntry[]>([]);
  let busy = $state(false);

  const today = todayIso();
  let nextKey = 0;
  let seriesTimer: ReturnType<typeof setTimeout> | undefined;

  const locOf = (id: number | null) => locations.find((l) => l.id === id);
  const nameOf = (id: number | null) => placeName(id, locations);
  const takable = (i: StockItemDetail) => i.placements.filter((p) => canTake(p.location_id, locations));
  const own = (i: StockItemDetail) => takable(i).filter((p) => !locOf(p.location_id)?.external);
  const source = $derived(item?.placements.find((p) => p.location_id === from) ?? null);
  const amount = $derived(Math.min(source?.quantity ?? 1, Math.max(1, Math.round(quantity || 1))));

  onMount(() => {
    store.listLocations().then((l) => (locations = l)).catch(Toasts.error);
    return () => clearTimeout(seriesTimer);
  });

  const note = (ok: boolean, text: string, moveId?: number) => {
    beep(ok);
    log = [{ key: nextKey++, ok, text, moveId }, ...log].slice(0, 30);
  };

  const endSeries = () => {
    clearTimeout(seriesTimer);
    series = null;
  };
  const keepSeries = () => {
    clearTimeout(seriesTimer);
    seriesTimer = setTimeout(() => {
      endSeries();
      Toasts.message("Serie beendet (2 Minuten ohne Scan)");
    }, SERIES_TIMEOUT_MS);
  };

  const show = (i: StockItemDetail) => {
    item = i;
    // am längsten gelagerte Packung zuerst; nur extern Vorhandenes lässt sich noch zurückholen
    const candidates = [own(i), takable(i), i.placements].find((l) => l.length) ?? [];
    from = [...candidates].sort((a, b) => a.since.localeCompare(b.since))[0]?.location_id ?? null;
    quantity = 1;
    moving = false;
    target = from;
  };

  /** Ausgangsort in der Serie: wie beim ersten Mal, sonst der einzige mögliche; mehrdeutig → undefined */
  const seriesSource = (i: StockItemDetail, s: Series): Placement | undefined => {
    const list = own(i).filter((p) => s.action === "take" || p.location_id !== s.to);
    return list.find((p) => p.location_id === s.from) ?? (list.length === 1 ? list[0] : undefined);
  };

  const book = async (i: StockItemDetail, s: Series, fromId: number | null, n: number) => {
    const res =
      s.action === "take"
        ? await store.takeStock(i.code, { location_id: fromId, quantity: n })
        : await store.moveStock(i.code, fromId, s.to, n);
    const what = s.action === "take" ? "entnommen" : `→ ${nameOf(s.to)}`;
    note(true, `${n} × ${i.title} ${what}`, res.moves[0].id);
    return res;
  };

  const handle = async (code: string) => {
    const s = series;
    try {
      const found = await store.getStockItem(code);
      if (!s) {
        beep(true);
        show(found);
        return;
      }
      keepSeries();
      const src = seriesSource(found, s);
      if (src) {
        item = null;
        await book(found, s, src.location_id, 1);
      } else if (!own(found).length) {
        note(false, `${found.title}: nichts zu entnehmen (${placementText(found, locations)})`);
      } else if (s.action === "move" && own(found).every((p) => p.location_id === s.to)) {
        note(false, `${found.title} liegt schon in ${nameOf(s.to)}`);
      } else {
        // liegt an mehreren Orten: nachfragen, Serie bleibt an
        note(false, `${found.title} liegt an mehreren Orten – bitte wählen`);
        show(found);
      }
    } catch (e) {
      note(false, e instanceof Error ? e.message : String(e));
    }
  };

  // Scans nacheinander abarbeiten, damit bei schneller Folge keiner verloren geht
  let queue: Promise<void> = Promise.resolve();
  const onCode = (code: string) => (queue = queue.then(() => handle(code)));

  const act = async (action: "take" | "move") => {
    if (!item || !source || busy) return;
    busy = true;
    const s: Series = action === "take" ? { action, from } : { action, from, to: target };
    try {
      await book(item, s, from, amount);
      item = null;
      if (remember) {
        series = s;
        remember = false;
      }
      if (series) keepSeries();
    } catch (e) {
      Toasts.error(e);
    } finally {
      busy = false;
    }
  };

  const undo = async (entry: LogEntry) => {
    if (entry.moveId === undefined || busy) return;
    busy = true;
    try {
      await store.undoStockMove(entry.moveId);
      log = log.map((l) => (l.key === entry.key ? { ...l, ok: false, moveId: undefined, text: `Rückgängig: ${l.text}` } : l));
      if (series) keepSeries();
    } catch (e) {
      Toasts.error(e);
    } finally {
      busy = false;
    }
  };
</script>

<div class="d-flex align-items-center mb-3">
  <h2 class="h4 mb-0 me-auto"><MdIcon icon="qr_code_scanner" /> Scannen</h2>
  <a class="btn btn-sm btn-outline-secondary" href="#/inventur"><MdIcon icon="fact_check" /> Inventur</a>
</div>

{#if series}
  <div class="alert alert-success d-flex align-items-center gap-2 py-2">
    <span class="me-auto fw-semibold"><MdIcon icon="repeat" /> Serie: {series.action === "take" ? "Entnehmen" : `Umlagern nach ${nameOf(series.to)}`}</span>
    <button class="btn btn-sm btn-outline-success" onclick={endSeries}>Beenden</button>
  </div>
{/if}

<Scanner {onCode} paused={!!item || busy} />

{#if item}
  <div class="card mb-3">
    <div class="card-body">
      <div class="d-flex gap-2 align-items-start">
        <div class="me-auto">
          <div class="fw-semibold fs-5">{item.title}</div>
          <div class="text-secondary">
            {[packWeight(item, formatWeight), formatDate(item.produced_on), item.batch ? `Charge #${item.batch.number}` : ""].filter(Boolean).join(" · ")}
          </div>
          {#if item.animal}
            <div class="small text-secondary">{[animalTitle(item.animal), `erlegt am ${formatDate(item.animal.harvested_on)}`, item.animal.place].filter(Boolean).join(" · ")}</div>
          {/if}
        </div>
        <button class="btn-close" aria-label="Schließen" onclick={() => (item = null)}></button>
      </div>

      {#if source}
        {@const overdue = isOverdue(source, locOf(from), today)}
        {#if item.placements.length > 1}
          <div class="d-flex flex-wrap gap-2 mt-3" role="group" aria-label="Von welchem Ort?">
            {#each item.placements as p (p.location_id)}
              <button class="btn btn-sm {p.location_id === from ? 'btn-secondary' : 'btn-outline-secondary'}" aria-pressed={p.location_id === from} onclick={() => { from = p.location_id; target = from; quantity = 1; }}>{p.quantity} × {nameOf(p.location_id)}</button>
            {/each}
          </div>
        {/if}
        <div class="my-2 {overdue ? 'text-danger' : ''}">
          {#if overdue}<MdIcon icon="warning" />{/if}
          {source.quantity > 1 ? `${source.quantity} × ` : ""}{nameOf(from)} · {ageText(daysBetween(source.since, today))}
        </div>
        {#if !canTake(from, locations)}
          <div class="small text-secondary"><MdIcon icon="visibility" /> Dieses Lager kannst du nur ansehen.</div>
        {:else}
        {#if source.quantity > 1}
          <div class="input-group mb-2" style="width: 10rem">
            <button class="btn btn-outline-secondary" aria-label="weniger" onclick={() => (quantity = Math.max(1, amount - 1))}>−</button>
            <input class="form-control text-center" type="number" min="1" max={source.quantity} aria-label="Menge" bind:value={quantity} />
            <button class="btn btn-outline-secondary" aria-label="mehr" onclick={() => (quantity = amount + 1)}>+</button>
          </div>
        {/if}
        <div class="d-flex gap-2">
          {#if !locOf(from)?.external}
            <button class="btn btn-success btn-lg flex-fill" disabled={busy} onclick={() => act("take")}><MdIcon icon="remove" /> Entnehmen</button>
          {/if}
          <button class="btn btn-outline-secondary btn-lg flex-fill" disabled={busy} aria-expanded={moving} onclick={() => (moving = !moving)}><MdIcon icon="swap_horiz" /> {(from ?? -1) < 0 ? "Einlagern" : "Umlagern"}</button>
        </div>
        {#if moving}
          <div class="d-flex align-items-start gap-2 mt-2">
            <LocationSelect {locations} value={target} label="Ziel" onPick={(id) => (target = id)} />
            <button class="btn btn-success" disabled={busy || target === from} onclick={() => act("move")}>OK</button>
          </div>
        {/if}
        {#if !series}
          <div class="form-check form-switch mt-3">
            <input class="form-check-input" type="checkbox" id="scan-remember" bind:checked={remember} />
            <label class="form-check-label" for="scan-remember">Für weitere Scans merken (je Scan 1 Packung)</label>
          </div>
        {/if}
        {/if}
      {:else}
        <div class="alert alert-info mt-3 mb-0">{item.elsewhere ? "Liegt in einem Lager, das nicht für dich freigegeben ist." : "Alle Packungen sind entnommen."}</div>
      {/if}
      <a class="d-inline-block mt-2" href="#/s/{item.code}">Alle Angaben und Buchungen</a>
    </div>
  </div>
{/if}

{#if log.length}
  <ul class="list-group">
    {#each log as l (l.key)}
      <li class="list-group-item d-flex align-items-center gap-2 {l.ok ? '' : 'text-secondary'}">
        <MdIcon icon={l.ok ? "check_circle" : "info"} />
        <span class="me-auto">{l.text}</span>
        {#if l.moveId !== undefined}
          <button class="btn btn-sm btn-outline-secondary" disabled={busy} onclick={() => undo(l)}><MdIcon icon="undo" /> Rückgängig</button>
        {/if}
      </li>
    {/each}
  </ul>
{:else if !item}
  <p class="text-secondary text-center">QR-Code ins Bild halten oder den Code vom Etikett eintippen.</p>
{/if}
