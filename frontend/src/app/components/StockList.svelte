<script lang="ts">
  import { onMount } from "svelte";
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import { Toasts } from "$/utils/toasts";
  import { store } from "../core/datastore";
  import { KINDS } from "../core/kinds";
  import { formatDate, formatWeight, todayIso } from "../core/placeholders";
  import { ageText, daysBetween, isOverdue, packWeight } from "../core/stock";
  import type { MeatPackData, Placement, StockItem, StockKind, StorageLocation } from "../core/types";

  interface Row {
    item: StockItem;
    p: Placement;
    loc: StorageLocation | undefined;
    days: number;
    overdue: boolean;
  }

  const KIND_FILTER: [StockKind | "", string][] = [["", "Alle"], ["meat", "Fleisch"], ["sausage", "Wurst"]];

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
  onMount(load);

  /** eine Zeile je Artikel und Ort, am längsten gelagert zuerst; Externes zählt nicht zum Bestand */
  const rows = $derived.by<Row[]>(() =>
    items
      .flatMap((item) =>
        item.placements.map((p) => {
          const loc = locations.find((l) => l.id === p.location_id);
          return { item, p, loc, days: daysBetween(p.since, today), overdue: isOverdue(p, loc, today) };
        }),
      )
      .filter((r) => !r.loc?.external)
      .sort((a, b) => Number(b.overdue) - Number(a.overdue) || a.p.since.localeCompare(b.p.since)),
  );
  const overdueCount = $derived(rows.filter((r) => r.overdue).reduce((n, r) => n + r.p.quantity, 0));
  const unplaced = $derived(rows.some((r) => r.p.location_id === null));

  const visible = $derived.by(() => {
    const needle = q.trim().toLowerCase();
    return rows.filter(({ item, p, overdue }) => {
      if (kind && item.kind !== kind) return false;
      if (place && String(p.location_id ?? "none") !== place) return false;
      if (onlyOverdue && !overdue) return false;
      const text = [item.title, item.code, item.batch ? `#${item.batch.number}` : "", item.animal?.animal_type, item.animal?.place].join(" ");
      return !needle || text.toLowerCase().includes(needle);
    });
  });
  const count = $derived(visible.reduce((n, r) => n + r.p.quantity, 0));
  const meatGrams = $derived(
    visible.reduce((n, r) => n + (r.item.kind === "meat" ? ((r.item.data as MeatPackData).weight_g ?? 0) * r.p.quantity : 0), 0),
  );

  const take = async (r: Row) => {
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
  <select class="form-select w-auto" aria-label="Lagerort" bind:value={place}>
    <option value="">Alle Orte</option>
    {#if unplaced}<option value="none">nicht eingelagert</option>{/if}
    {#each locations.filter((l) => !l.external) as l (l.id)}<option value={String(l.id)}>{l.name}</option>{/each}
  </select>
</div>

{#if overdueCount}
  <button class="alert alert-warning py-2 w-100 text-start" aria-pressed={onlyOverdue} onclick={() => (onlyOverdue = !onlyOverdue)}>
    <MdIcon icon="warning" /> {overdueCount} Packung{overdueCount === 1 ? " liegt" : "en liegen"} zu lange.
    <span class="text-decoration-underline">{onlyOverdue ? "Alles anzeigen" : "Nur diese anzeigen"}</span>
  </button>
{/if}

{#if taken}
  <div class="alert alert-success d-flex align-items-center gap-2 py-2">
    <span class="me-auto">Entnommen: {taken.title}</span>
    <button class="btn btn-sm btn-outline-success" disabled={busy} onclick={undo}><MdIcon icon="undo" /> Rückgängig</button>
  </div>
{/if}

{#if loading}
  <div class="spinner-border"></div>
{:else if !rows.length}
  <div class="text-secondary fst-italic">Das Lager ist leer. Gedruckte Wildfleisch- und Wurst-Etiketten werden hier automatisch eingebucht.</div>
{:else}
  <div class="small text-secondary mb-2">
    {count} Packung{count === 1 ? "" : "en"}{meatGrams ? ` · ${formatWeight(meatGrams)} Wildfleisch` : ""}
  </div>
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
            {r.loc?.name ?? "nicht eingelagert"} · {ageText(r.days)}
          </div>
        </a>
        <button class="btn btn-sm btn-outline-secondary flex-shrink-0" disabled={busy} title="Eine Packung entnehmen" onclick={() => take(r)}>
          <MdIcon icon="remove" /> Entnehmen
        </button>
      </div>
    {:else}
      <div class="list-group-item text-secondary fst-italic">Nichts gefunden.</div>
    {/each}
  </div>
{/if}
