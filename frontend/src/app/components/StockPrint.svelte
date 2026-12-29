<script lang="ts">
  /** Etiketten für vorhandene Packungen drucken: gleiche Codes, es wird nichts gebucht. */
  import { onMount } from "svelte";
  import { Toasts } from "$/utils/toasts";
  import { store } from "../core/datastore";
  import { meatPages, sausagePages } from "../core/placeholders";
  import type { Pictogram } from "../core/pictograms";
  import { lastTemplate, router } from "../core/router.svelte";
  import { withCodes } from "../core/stock";
  import type { BusinessField, MeatPackData, SausagePackData, StockItem, TemplateFull, TemplateSummary } from "../core/types";
  import PrintStep from "./PrintStep.svelte";
  import TemplatePicker from "./TemplatePicker.svelte";

  let items = $state<StockItem[]>([]);
  let templates = $state<TemplateSummary[]>([]);
  let template = $state<TemplateFull | null>(null);
  let fields = $state<BusinessField[]>([]);
  let pictograms = $state<Pictogram[]>([]);
  let quantity = $state(1);
  let loading = $state(true);

  const kind = $derived(items[0]?.kind ?? "meat");
  const pages = $derived(
    items.flatMap((i) => {
      if (i.kind === "meat") {
        const { species, cut, weight_g } = i.data as MeatPackData;
        const base = meatPages({ species, items: [{ cut, weight_g, quantity: 1 }] }, i.produced_on, fields, pictograms, i.animal);
        return withCodes(base, [i.code], "meat");
      }
      const data = { ...(i.data as SausagePackData), quantity: Math.max(1, Math.round(quantity || 1)) };
      return withCodes(sausagePages(data, i.produced_on, fields, pictograms, i.batch), [i.code], "sausage");
    }),
  );

  const pick = async (id: number) => {
    try {
      template = await store.getTemplate(id);
      lastTemplate.set(kind, id);
    } catch (e) {
      Toasts.error(e);
    }
  };

  onMount(async () => {
    try {
      const codes = (router.query.get("codes") ?? "").split(",").filter(Boolean);
      items = await Promise.all(codes.map((c) => store.getStockItem(c)));
      if (!items.length) return;
      fields = (await store.getSettings()).business_fields;
      pictograms = await store.getAssets<Pictogram>("pictograms");
      templates = await store.listTemplates(items[0].kind);
      const locations = await store.listLocations();
      if (items[0].kind === "sausage") {
        const own = items[0].placements.filter((p) => !locations.find((l) => l.id === p.location_id)?.external);
        // einzelnes Ersatz-Etikett, außer direkt nach dem Erfassen (alle=1)
        quantity = router.query.has("alle") ? Math.max(1, own.reduce((n, p) => n + p.quantity, 0)) : 1;
      }
      const last = lastTemplate.get(items[0].kind);
      if (last && templates.some((t) => t.id === last)) await pick(last);
    } catch (e) {
      Toasts.error(e);
    } finally {
      loading = false;
    }
  });
</script>

{#if loading}
  <div class="spinner-border"></div>
{:else if !items.length}
  <div class="alert alert-warning">Keine Packung gefunden. <a href="#/lager">Zum Lager</a></div>
{:else if !template}
  <p class="text-secondary">Welches Label-Template soll verwendet werden?</p>
  <TemplatePicker {templates} selected={null} onPick={pick} />
{:else}
  <PrintStep {template} {pages}>
    <div class="d-flex flex-wrap gap-2 align-items-center mb-3">
      <button class="btn btn-outline-secondary" onclick={() => (template = null)}>Anderes Template</button>
      {#if kind === "sausage"}
        <div class="input-group" style="width: 12rem">
          <span class="input-group-text">Anzahl</span>
          <input class="form-control text-center" type="number" min="1" aria-label="Anzahl Labels" bind:value={quantity} />
        </div>
      {/if}
      <span class="small text-secondary">Gleiche Codes wie bisher, am Bestand ändert sich nichts.</span>
    </div>
  </PrintStep>
{/if}
