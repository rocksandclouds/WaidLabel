<script lang="ts">
  import { onMount } from "svelte";
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import { appConfirm } from "$/stores/confirm";
  import { Toasts } from "$/utils/toasts";
  import { store } from "../core/datastore";
  import { formatDate, todayIso } from "../core/placeholders";
  import PackList from "./PackList.svelte";
  import type { Batch, BatchInput, StockItem, StorageLocation } from "../core/types";

  let batches = $state<Batch[]>([]);
  let packs = $state<StockItem[]>([]);
  let locations = $state<StorageLocation[]>([]);
  let loading = $state(true);
  let saving = $state(false);
  let form = $state<BatchInput | null>(null);
  let editId = $state<number | null>(null);

  onMount(async () => {
    try {
      [batches, packs, locations] = await Promise.all([
        store.listBatches(), store.listStock({ includeEmpty: true }), store.listLocations(),
      ]);
    } catch (e) {
      Toasts.error(e);
    } finally {
      loading = false;
    }
  });

  const openNew = async () => {
    try {
      const number = await store.nextBatchNumber();
      editId = null;
      form = { number, produced_on: todayIso(), note: "" };
    } catch (e) {
      Toasts.error(e);
    }
  };

  const openEdit = ({ id, number, produced_on, note }: Batch) => {
    editId = id;
    form = { number, produced_on, note };
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const save = async (e: Event) => {
    e.preventDefault();
    if (!form || saving) return;
    saving = true;
    try {
      if (editId === null) await store.createBatch(form);
      else await store.updateBatch(editId, form);
      form = null;
      batches = await store.listBatches();
    } catch (err) {
      Toasts.error(err);
    } finally {
      saving = false;
    }
  };

  const remove = async (b: Batch) => {
    const res = await appConfirm({ title: `Charge #${b.number} löschen?`, message: formatDate(b.produced_on), buttons: ["yes", "no"] });
    if (res !== "yes") return;
    try {
      await store.deleteBatch(b.id);
      batches = batches.filter((x) => x.id !== b.id);
      if (editId === b.id) form = null;
    } catch (e) {
      Toasts.error(e);
    }
  };
</script>

{#if form}
  <form class="card mb-4" onsubmit={save}>
    <div class="card-header fw-semibold">{editId === null ? "Neue Charge" : "Charge bearbeiten"}</div>
    <div class="card-body">
      <div class="row g-3">
        <div class="col-5 col-sm-3">
          <label class="form-label" for="ba-number">Nummer</label>
          <div class="input-group">
            <span class="input-group-text">#</span>
            <input id="ba-number" type="number" min="1" step="1" class="form-control" bind:value={form.number} required />
          </div>
        </div>
        <div class="col-7 col-sm-4">
          <label class="form-label" for="ba-date">Wursttag</label>
          <input id="ba-date" type="date" class="form-control" bind:value={form.produced_on} required />
        </div>
        <div class="col-12">
          <label class="form-label" for="ba-note">Notiz</label>
          <textarea id="ba-note" class="form-control" rows="2" maxlength="2000" placeholder="optional" bind:value={form.note}></textarea>
        </div>
      </div>
      <div class="d-flex gap-2 mt-3">
        <button class="btn btn-success" disabled={saving}><MdIcon icon="save" /> Speichern</button>
        <button type="button" class="btn btn-outline-secondary" onclick={() => (form = null)}>Abbrechen</button>
      </div>
    </div>
  </form>
{:else}
  <button class="btn btn-success mb-3" disabled={loading} onclick={openNew}><MdIcon icon="add" /> Charge</button>
{/if}

{#if !loading && !batches.length && !form}
  <div class="text-secondary fst-italic">Noch keine Charge angelegt.</div>
{/if}

<div class="list-group">
  {#each batches as b (b.id)}
    <div class="list-group-item d-flex align-items-center gap-3">
      <span class="badge wl-badge-sausage fs-6">#{b.number}</span>
      <div class="flex-grow-1" style="min-width: 0">
        <div class="fw-semibold">{formatDate(b.produced_on)}</div>
        {#if b.note}<div class="small text-secondary" style="white-space: pre-line; overflow-wrap: anywhere">{b.note}</div>{/if}
        <PackList items={packs.filter((p) => p.batch?.id === b.id)} {locations} />
      </div>
      {#if b.can_edit}
      <div class="btn-group btn-group-sm flex-shrink-0">
        <button class="btn btn-outline-secondary" title="bearbeiten" aria-label="bearbeiten" onclick={() => openEdit(b)}><MdIcon icon="edit" /></button>
        <button class="btn btn-outline-danger" title="löschen" aria-label="löschen" onclick={() => remove(b)}><MdIcon icon="delete" /></button>
      </div>
      {/if}
    </div>
  {/each}
</div>
