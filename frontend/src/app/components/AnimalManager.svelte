<script lang="ts">
  import { onMount, tick } from "svelte";
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import { appConfirm } from "$/stores/confirm";
  import { Toasts } from "$/utils/toasts";
  import AnimalForm from "./AnimalForm.svelte";
  import AnimalMap from "./AnimalMap.svelte";
  import PackList from "./PackList.svelte";
  import PhotoButton from "./PhotoButton.svelte";
  import PhotoViewer from "./PhotoViewer.svelte";
  import SpeciesIcon from "./SpeciesIcon.svelte";
  import { store } from "../core/datastore";
  import { router } from "../core/router.svelte";
  import { formatDate } from "../core/placeholders";
  import { positionOf } from "../core/map";
  import type { PreparedPhoto } from "../core/photo";
  import type { Pictogram } from "../core/pictograms";
  import { animalInput, animalTitle, huntingYear, kgText } from "../core/stock";
  import type { Animal, Photo, StockItem, StorageLocation } from "../core/types";

  let animals = $state<Animal[]>([]);
  let packs = $state<StockItem[]>([]);
  let locations = $state<StorageLocation[]>([]);
  let pictograms = $state<Pictogram[]>([]);
  /** Fotos bildschirmfüllend: Stück und Position */
  let viewId = $state<number | null>(null);
  let viewIndex = $state(0);
  const viewed = $derived(animals.find((a) => a.id === viewId));
  let openId = $state<number | null>(null);
  /** von einer Packung verlinkt (?id=…): hervorgehoben und aufgeklappt */
  let linkedId = $state(Number(router.query.get("id")) || null);
  let view = $state<"list" | "map">("list");
  /** auf der Karte zuerst gezeigtes Stück */
  let focusId = $state<number | null>(null);
  let q = $state("");
  let loading = $state(true);
  /** null = Liste, {} = neu, sonst bearbeiten */
  let editing = $state<Partial<Animal> | null>(null);

  const packsOf = $derived((id: number) => packs.filter((p) => p.animal?.id === id));

  /** gefiltert und nach Jagdjahr gruppiert (Liste ist schon nach Datum sortiert) */
  const found = $derived.by(() => {
    const needle = q.trim().toLowerCase();
    return animals.filter((a) => `${animalTitle(a)} ${a.hunter} ${a.place} ${formatDate(a.harvested_on)}`.toLowerCase().includes(needle));
  });
  const years = $derived.by(() => {
    const groups = new Map<string, Animal[]>();
    for (const a of found) {
      const year = huntingYear(a.harvested_on);
      groups.set(year, [...(groups.get(year) ?? []), a]);
    }
    return [...groups.entries()];
  });

  onMount(async () => {
    // ohne Bilder geht es auch, dann steht dort das allgemeine Symbol
    store.getAssets<Pictogram>("pictograms").then((p) => (pictograms = p)).catch(() => {});
    try {
      [animals, packs, locations] = await Promise.all([
        store.listAnimals(), store.listStock({ includeEmpty: true }), store.listLocations(),
      ]);
    } catch (e) {
      Toasts.error(e);
    } finally {
      loading = false;
    }
    if (linkedId) await reveal(linkedId);
  });

  /** Eintrag in der Liste hervorheben und ins Bild holen */
  const reveal = async (id: number) => {
    view = "list";
    linkedId = openId = id;
    await tick();
    document.getElementById(`animal-${id}`)?.scrollIntoView({ block: "center" });
  };

  const showOnMap = (id: number | null) => {
    focusId = id;
    view = "map";
  };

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

  const addPhoto = async (id: number, photo: PreparedPhoto) => {
    const added = await store.addAnimalPhoto(id, photo);
    animals = animals.map((a) => (a.id === id ? { ...a, photos: [...a.photos, added] } : a));
    const animal = animals.find((a) => a.id === id);
    // einen privaten Ort sieht hier nur der Erfasser
    if (!photo.position || !animal || positionOf(animal) || (animal.place_private && !animal.mine)) return;
    const updated = await store.updateAnimal(id, { ...animalInput(animal), ...photo.position });
    animals = animals.map((a) => (a.id === id ? updated : a));
    Toasts.message("Erlegeort aus dem Foto übernommen – bitte auf der Karte prüfen");
  };

  const togglePhoto = async (photo: Photo) => {
    try {
      const updated = await store.updateAnimalPhoto(photo.id, { private: !photo.private });
      animals = animals.map((a) => ({ ...a, photos: a.photos.map((p) => (p.id === updated.id ? updated : p)) }));
    } catch (e) {
      Toasts.error(e);
    }
  };

  const removePhoto = async (photo: Photo) => {
    const res = await appConfirm({ title: "Foto löschen?", message: "Das Foto wird aus der Strecke entfernt.", buttons: ["yes", "no"] });
    if (res !== "yes") return;
    try {
      await store.deleteAnimalPhoto(photo.id);
      animals = animals.map((a) => ({ ...a, photos: a.photos.filter((p) => p.id !== photo.id) }));
      if (!viewed?.photos.length) viewId = null;
    } catch (e) {
      Toasts.error(e);
    }
  };

  const remove = async (a: Animal) => {
    const res = await appConfirm({
      title: "Erlegtes Stück löschen?",
      message: `${animalTitle(a)}, ${formatDate(a.harvested_on)}${a.photos.length ? ` – mit ${a.photos.length} Foto${a.photos.length === 1 ? "" : "s"}` : ""}`,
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
    <div class="btn-group" role="group" aria-label="Ansicht">
      <button class="btn {view === 'list' ? 'btn-secondary' : 'btn-outline-secondary'}" aria-pressed={view === "list"} onclick={() => (view = "list")}><MdIcon icon="list" /> Liste</button>
      <button class="btn {view === 'map' ? 'btn-secondary' : 'btn-outline-secondary'}" aria-pressed={view === "map"} onclick={() => showOnMap(null)}><MdIcon icon="map" /> Karte</button>
    </div>
  </div>
{/if}

{#if !loading && !animals.length && !editing}
  <div class="text-secondary fst-italic">Noch kein erlegtes Stück eingetragen.</div>
{:else if !loading && animals.length && !years.length}
  <div class="text-secondary fst-italic">Nichts gefunden.</div>
{/if}

{#if view === "map" && !editing}
  {#if !loading}<AnimalMap animals={found} {pictograms} {focusId} onOpen={reveal} />{/if}
{:else}
{#each years as [year, list] (year)}
  <h3 class="h6 text-secondary mt-3">Jagdjahr {year} · {list.length} Stück</h3>
  <div class="list-group">
    {#each list as a (a.id)}
      <div id="animal-{a.id}" class:wl-linked={a.id === linkedId} class="list-group-item d-flex flex-wrap flex-sm-nowrap align-items-start column-gap-3 row-gap-1">
        <SpeciesIcon species={a.species} {pictograms} />
        <div class="wl-animal-text">
          <div class="fw-semibold">
            {animalTitle(a)}
            {#if a.private}<span class="badge text-bg-secondary ms-1" title="Nur du siehst dieses Stück"><MdIcon icon="lock" /> privat</span>
            {:else if a.place_private}<span class="badge text-bg-secondary ms-1" title={a.mine ? "Nur du siehst den Erlegeort" : "Der Erlegeort ist privat"}><MdIcon icon="lock" /> Ort privat</span>{/if}
          </div>
          <div class="small text-secondary">
            {[formatDate(a.harvested_on), a.place, a.hunter, a.dressed_weight_g ? `${kgText(a.dressed_weight_g)} kg aufgebrochen` : "", a.mine || !a.creator || a.creator === a.hunter ? "" : `eingetragen von ${a.creator}`].filter(Boolean).join(" · ")}
          </div>
          {#if a.photos.length}
            <div class="d-flex flex-wrap gap-2 my-2">
              {#each a.photos as p, i (p.id)}
                <button class="btn p-0 border-0 position-relative" aria-label="Erlegerfoto {i + 1} öffnen" onclick={() => { viewIndex = i; viewId = a.id; }}>
                  <img class="wl-photo-thumb" src={store.photoUrl(p, true)} alt="" loading="lazy" />
                  {#if p.private}<span class="badge text-bg-dark position-absolute top-0 end-0 m-1" title="privat"><MdIcon icon="lock" /></span>{/if}
                </button>
              {/each}
            </div>
          {/if}
          {#if packsOf(a.id).length}
            <button class="btn btn-link btn-sm p-0" aria-expanded={openId === a.id} onclick={() => (openId = openId === a.id ? null : a.id)}>
              {packsOf(a.id).length} Packung{packsOf(a.id).length === 1 ? "" : "en"} <MdIcon icon={openId === a.id ? "expand_less" : "expand_more"} />
            </button>
            {#if openId === a.id}<PackList items={packsOf(a.id)} {locations} />{/if}
          {/if}
        </div>
        <div class="btn-group btn-group-sm flex-shrink-0 ms-auto">
          {#if positionOf(a)}
            <button class="btn btn-outline-secondary" title="auf der Karte zeigen" aria-label="auf der Karte zeigen" onclick={() => showOnMap(a.id)}><MdIcon icon="place" /></button>
          {/if}
          {#if a.can_edit}
          <PhotoButton class="btn btn-outline-secondary" label="" onPhoto={(p) => addPhoto(a.id, p)} />
          <button class="btn btn-outline-secondary" title="bearbeiten" aria-label="bearbeiten" onclick={() => openEdit(a)}><MdIcon icon="edit" /></button>
          <button class="btn btn-outline-danger" title="löschen" aria-label="löschen" onclick={() => remove(a)}><MdIcon icon="delete" /></button>
          {/if}
        </div>
      </div>
    {/each}
  </div>
{/each}
{/if}

{#if viewed}
  <PhotoViewer photos={viewed.photos} bind:index={viewIndex} title="{animalTitle(viewed)}, {formatDate(viewed.harvested_on)}" onDelete={viewed.can_edit ? removePhoto : undefined} onPrivate={viewed.mine ? togglePhoto : undefined} onClose={() => (viewId = null)} />
{/if}

<style>
  .wl-linked {
    background: var(--wl-green-soft);
  }
  .wl-animal-text {
    flex: 1 1 0;
    min-width: 0;
  }
  /* Handy: Knöpfe unter dem Text statt daneben */
  @media (max-width: 575.98px) {
    .wl-animal-text {
      min-width: 70%;
    }
  }
</style>
