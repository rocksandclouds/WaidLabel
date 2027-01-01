<script lang="ts">
  import { onMount } from "svelte";
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import { appConfirm } from "$/stores/confirm";
  import { Toasts } from "$/utils/toasts";
  import LocationSelect from "../components/LocationSelect.svelte";
  import { ApiError, store } from "../core/datastore";
  import { formatDate, formatWeight, todayIso } from "../core/placeholders";
  import { router } from "../core/router.svelte";
  import { ageText, animalTitle, canTake, daysBetween, isOverdue, packWeight, placeName } from "../core/stock";
  import type { Placement, SausagePackData, StockItemDetail, StockMove, StorageLocation } from "../core/types";

  let { code }: { code: string } = $props();

  let item = $state<StockItemDetail | null>(null);
  let locations = $state<StorageLocation[]>([]);
  let error = $state("");
  let busy = $state(false);
  /** offene Umlagerung: Ausgangsort + Ziel */
  let moving = $state<{ from: number | null; to: number | null } | null>(null);
  let amounts = $state<Record<string, number>>({});

  const today = todayIso();
  const locOf = (id: number | null) => locations.find((l) => l.id === id);
  const key = (p: Placement) => String(p.location_id);
  const amountOf = (p: Placement) => Math.min(p.quantity, Math.max(1, Math.round(amounts[key(p)] || 1)));

  onMount(async () => {
    try {
      [item, locations] = await Promise.all([store.getStockItem(code), store.listLocations()]);
    } catch (e) {
      error = e instanceof ApiError && [403, 404].includes(e.status) ? e.message : `Lager nicht erreichbar: ${e}`;
    }
  });

  const run = async (action: () => Promise<StockItemDetail>, message: string) => {
    if (busy) return;
    busy = true;
    try {
      item = await action();
      moving = null;
      amounts = {};
      Toasts.message(message);
    } catch (e) {
      Toasts.error(e);
    } finally {
      busy = false;
    }
  };

  const take = (p: Placement) => {
    const quantity = amountOf(p);
    return run(() => store.takeStock(code, { location_id: p.location_id, quantity }), `${quantity} × entnommen`);
  };
  const move = (p: Placement) => {
    const to = moving?.to ?? null;
    const quantity = amountOf(p);
    return run(() => store.moveStock(code, p.location_id, to, quantity), `${quantity} × ${locOf(to)?.level === "give" ? "übergeben an" : "nach"} ${placeName(to, locations)}`);
  };

  const moveText = (m: StockMove): string => {
    if (m.action === "add" && m.from_name) return `${m.quantity} × bei ${m.from_name} gefunden: ${m.to_name}`;
    if (m.action === "take" && m.to_name) return `${m.quantity} × fehlt bei ${m.to_name}: ${m.from_name}`;
    if (m.action === "add") return `${m.quantity} × eingebucht: ${m.to_name || "nicht eingelagert"}`;
    if (m.action === "take") return `${m.quantity} × entnommen: ${m.from_name || "nicht eingelagert"}`;
    return `${m.quantity} × ${m.from_name || "nicht eingelagert"} → ${m.to_name || "nicht eingelagert"}`;
  };

  const remove = async () => {
    const res = await appConfirm({
      title: "Aus dem Lager löschen?",
      message: "Nur für falsch eingebuchte Einträge. Der Code auf dem Etikett ist danach unbekannt. Verbrauchte Packungen bitte entnehmen.",
      buttons: ["yes", "no"],
    });
    if (res !== "yes") return;
    try {
      await store.deleteStockItem(code);
      router.go("/lager");
    } catch (e) {
      Toasts.error(e);
    }
  };
</script>

{#if error}
  <div class="alert alert-warning"><MdIcon icon="warning" /> {error}</div>
  <a class="btn btn-outline-secondary" href="#/lager">Zum Lager</a>
{:else if !item}
  <div class="spinner-border"></div>
{:else}
  <div class="d-flex align-items-start gap-2 mb-3">
    <div class="me-auto">
      <h2 class="h4 mb-1 d-block">{item.title}</h2>
      <div class="text-secondary">
        {[packWeight(item, formatWeight), formatDate(item.produced_on), item.batch ? `Charge #${item.batch.number}` : ""].filter(Boolean).join(" · ")}
      </div>
    </div>
    <span class="badge wl-badge-{item.kind} fs-6 font-monospace">{item.code}</span>
  </div>

  {#each item.placements as p (key(p))}
    {@const loc = locOf(p.location_id)}
    {@const overdue = isOverdue(p, loc, today)}
    <div class="card mb-3">
      <div class="card-body">
        <div class="d-flex align-items-center gap-2 mb-2">
          <div class="me-auto">
            <div class="fw-semibold">{p.quantity} × {placeName(p.location_id, locations)}{p.given_by ? `, erhalten von ${p.given_by}` : ""}</div>
            <div class="small {overdue ? 'text-danger' : 'text-secondary'}">
              {#if overdue}<MdIcon icon="warning" /> liegt zu lange: {/if}{loc?.external ? "abgegeben" : ageText(daysBetween(p.since, today))}
            </div>
          </div>
          {#if p.quantity > 1 && canTake(p.location_id, locations)}
            <div class="input-group" style="width: 9rem">
              <button class="btn btn-outline-secondary" aria-label="weniger" onclick={() => (amounts[key(p)] = Math.max(1, amountOf(p) - 1))}>−</button>
              <input class="form-control text-center" type="number" min="1" max={p.quantity} aria-label="Menge" value={amountOf(p)} onchange={(e) => (amounts[key(p)] = e.currentTarget.valueAsNumber)} />
              <button class="btn btn-outline-secondary" aria-label="mehr" onclick={() => (amounts[key(p)] = Math.min(p.quantity, amountOf(p) + 1))}>+</button>
            </div>
          {/if}
        </div>
        {#if canTake(p.location_id, locations)}
        <div class="d-flex flex-wrap gap-2">
          {#if !loc?.external}
            <button class="btn btn-success btn-lg flex-grow-1" disabled={busy} onclick={() => take(p)}><MdIcon icon="remove" /> Entnehmen</button>
          {/if}
          <button class="btn btn-outline-secondary btn-lg flex-grow-1" disabled={busy} onclick={() => (moving = moving?.from === p.location_id && moving ? null : { from: p.location_id, to: p.location_id })}>
            <MdIcon icon="swap_horiz" /> {(p.location_id ?? -1) < 0 ? "Einlagern" : "Umlagern"}
          </button>
        </div>
        {:else}
          <div class="small text-secondary"><MdIcon icon="visibility" /> Dieses Lager kannst du nur ansehen.</div>
        {/if}
        {#if moving && moving.from === p.location_id}
          <div class="d-flex align-items-start gap-2 mt-2">
            <LocationSelect {locations} value={moving.to} label="Ziel" onPick={(id) => { if (moving) moving.to = id; }} />
            <button class="btn btn-success" disabled={busy || moving.to === moving.from} onclick={() => move(p)}>OK</button>
          </div>
        {/if}
      </div>
    </div>
  {:else}
    {#if !item.elsewhere}<div class="alert alert-info">Alle Packungen sind entnommen.</div>{/if}
  {/each}
  {#if item.elsewhere}
    <div class="alert alert-info">{item.elsewhere} Packung{item.elsewhere === 1 ? " liegt" : "en liegen"} in einem Lager, das nicht für dich freigegeben ist.</div>
  {/if}

  <div class="card mb-3">
    <div class="card-body">
      {#if item.animal}
        <a class="stretched-link d-flex align-items-center gap-2 text-body text-decoration-none" href="#/lager/strecke?id={item.animal.id}" title="In der Strecke zeigen">
          <span class="flex-grow-1">
            <span class="d-block fw-semibold">{animalTitle(item.animal)}</span>
            <span class="d-block text-secondary">
              {[`erlegt am ${formatDate(item.animal.harvested_on)}`, item.animal.place, item.animal.hunter].filter(Boolean).join(" · ")}
            </span>
          </span>
          <MdIcon icon="chevron_right" />
        </a>
      {:else if item.kind === "meat"}
        <div class="text-secondary">Keinem erlegten Stück zugeordnet.</div>
      {:else}
        <div class="small text-secondary">Zutaten</div>
        <div>{(item.data as SausagePackData).ingredients || "–"}</div>
      {/if}
    </div>
  </div>

  <h3 class="h6">Buchungen</h3>
  <ul class="list-group mb-3">
    {#each item.moves as m (m.id)}
      <li class="list-group-item d-flex align-items-center gap-2 small">
        <span class="me-auto">{moveText(m)}<br /><span class="text-secondary">{new Date(m.created_at).toLocaleString("de-DE", { dateStyle: "medium", timeStyle: "short" })}{m.by_name ? ` · ${m.by_name}` : ""}</span></span>
        {#if m.can_undo && m.id === item.moves[0].id}
          <button class="btn btn-sm btn-outline-secondary" disabled={busy} onclick={() => run(() => store.undoStockMove(m.id), "Rückgängig gemacht")}><MdIcon icon="undo" /> Rückgängig</button>
        {/if}
      </li>
    {/each}
  </ul>

  <div class="d-flex flex-wrap gap-2">
    <a class="btn btn-outline-secondary" href="#/lager/druck?codes={item.code}"><MdIcon icon="print" /> Etikett nachdrucken</a>
    <a class="btn btn-outline-secondary" href="#/lager">Zum Lager</a>
    {#if item.can_delete}<button class="btn btn-outline-danger ms-auto" onclick={remove}><MdIcon icon="delete" /> Löschen</button>{/if}
  </div>
{/if}
