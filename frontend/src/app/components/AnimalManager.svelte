<script lang="ts">
  import { onMount } from "svelte";
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import { appConfirm } from "$/stores/confirm";
  import { Toasts } from "$/utils/toasts";
  import AnimalForm from "./AnimalForm.svelte";
  import PackList from "./PackList.svelte";
  import { store } from "../core/datastore";
  import { formatDate } from "../core/placeholders";
  import { animalTitle, huntingYear, kgText } from "../core/stock";
  import type { Animal, StockItem, StorageLocation } from "../core/types";

  let animals = $state<Animal[]>([]);
  let packs = $state<StockItem[]>([]);
  let locations = $state<StorageLocation[]>([]);
  let openId = $state<number | null>(null);
  let q = $state("");
  let loading = $state(true);
  /** null = Liste, {} = neu, sonst bearbeiten */
  let editing = $state<Partial<Animal> | null>(null);

  const packsOf = $derived((id: number) => packs.filter((p) => p.animal?.id === id));

  /** gefiltert und nach Jagdjahr gruppiert (Liste ist schon nach Datum sortiert) */
  const years = $derived.by(() => {
    const needle = q.trim().toLowerCase();
    const groups = new Map<string, Animal[]>();
    for (const a of animals) {
      const text = `${animalTitle(a)} ${a.hunter} ${a.place} ${formatDate(a.harvested_on)}`.toLowerCase();
      if (needle && !text.includes(needle)) continue;
      const year = huntingYear(a.harvested_on);
      groups.set(year, [...(groups.get(year) ?? []), a]);
    }
    return [...groups.entries()];
  });

  onMount(async () => {
    try {
      [animals, packs, locations] = await Promise.all([
        store.listAnimals(), store.listStock({ includeEmpty: true }), store.listLocations(),
      ]);
    } catch (e) {
      Toasts.error(e);
    } finally {
      loading = false;
    }
  });

  const openEdit = (a: Animal) => {
    editing = a;
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const saved = async () => {
    editing = null;
    try {
      animals = await store.listAnimals();
    } catch (e) {
      Toasts.error(e);
    }
  };

  const remove = async (a: Animal) => {
    const res = await appConfirm({
      title: "Erlegtes Stück löschen?",
      message: `${animalTitle(a)}, ${formatDate(a.harvested_on)}`,
      buttons: ["yes", "no"],
    });
    if (res !== "yes") return;
    try {
      await store.deleteAnimal(a.id);
      animals = animals.filter((x) => x.id !== a.id);
      if (editing?.id === a.id) editing = null;
    } catch (e) {
      Toasts.error(e);
    }
  };
</script>

{#if editing}
  {#key editing.id}
    <AnimalForm {animals} animal={editing.id ? (editing as Animal) : null} onCancel={() => (editing = null)} onSaved={saved} />
  {/key}
{:else}
  <div class="d-flex flex-wrap gap-2 mb-3">
    <button class="btn btn-success" disabled={loading} onclick={() => (editing = {})}><MdIcon icon="add" /> Erlegtes Stück</button>
    <input class="form-control w-auto flex-grow-1" placeholder="Suchen …" aria-label="Suchen" bind:value={q} />
  </div>
{/if}

{#if !loading && !animals.length && !editing}
  <div class="text-secondary fst-italic">Noch kein erlegtes Stück eingetragen.</div>
{:else if !loading && animals.length && !years.length}
  <div class="text-secondary fst-italic">Nichts gefunden.</div>
{/if}

{#each years as [year, list] (year)}
  <h3 class="h6 text-secondary mt-3">Jagdjahr {year} · {list.length} Stück</h3>
  <div class="list-group">
    {#each list as a (a.id)}
      <div class="list-group-item d-flex align-items-center gap-2">
        <div class="flex-grow-1" style="min-width: 0">
          <div class="fw-semibold">{animalTitle(a)}</div>
          <div class="small text-secondary">
            {[formatDate(a.harvested_on), a.place, a.hunter, a.dressed_weight_g ? `${kgText(a.dressed_weight_g)} kg aufgebrochen` : ""].filter(Boolean).join(" · ")}
          </div>
          {#if packsOf(a.id).length}
            <button class="btn btn-link btn-sm p-0" aria-expanded={openId === a.id} onclick={() => (openId = openId === a.id ? null : a.id)}>
              {packsOf(a.id).length} Packung{packsOf(a.id).length === 1 ? "" : "en"} <MdIcon icon={openId === a.id ? "expand_less" : "expand_more"} />
            </button>
            {#if openId === a.id}<PackList items={packsOf(a.id)} {locations} />{/if}
          {/if}
        </div>
        <div class="btn-group btn-group-sm flex-shrink-0">
          <button class="btn btn-outline-secondary" title="bearbeiten" aria-label="bearbeiten" onclick={() => openEdit(a)}><MdIcon icon="edit" /></button>
          <button class="btn btn-outline-danger" title="löschen" aria-label="löschen" onclick={() => remove(a)}><MdIcon icon="delete" /></button>
        </div>
      </div>
    {/each}
  </div>
{/each}
