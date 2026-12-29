<script lang="ts">
  /** Altbestand ohne Etikett-Code von Hand erfassen, danach optional Etiketten drucken. */
  import { onMount } from "svelte";
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import { Toasts } from "$/utils/toasts";
  import { store } from "../core/datastore";
  import { formatDate, formatWeight, parseWeight, sausageTitle, todayIso } from "../core/placeholders";
  import { ingredientsFromRecipe } from "../core/recipe";
  import { animalTitle, lastLocation, sameProduct } from "../core/stock";
  import type { Animal, Batch, MasterItem, SausagePackData, StockItemInput, StockKind, StorageLocation } from "../core/types";
  import LocationSelect from "./LocationSelect.svelte";

  let kind = $state<StockKind>("meat");
  let locations = $state<StorageLocation[]>([]);
  let species = $state<string[]>([]);
  let cuts = $state<string[]>([]);
  let types = $state<string[]>([]);
  let styles = $state<MasterItem[]>([]);
  let animals = $state<Animal[]>([]);
  let batches = $state<Batch[]>([]);

  let producedOn = $state(todayIso());
  let locationId = $state<number | null>(null);
  let quantity = $state(1);
  let weight = $state("");
  let animalId = $state<number | null>(null);
  let meatSpecies = $state("");
  let cut = $state("");
  let batchId = $state<number | null>(null);
  let sausageType = $state("");
  let sausageStyle = $state("");
  let saving = $state(false);
  let done = $state<{ codes: string[]; title: string; count: number } | null>(null);

  const weightInvalid = $derived(kind === "meat" && weight.trim() !== "" && parseWeight(weight) === null);

  onMount(async () => {
    try {
      const [l, s, c, t, st, a, b] = await Promise.all([
        store.listLocations(), store.listMaster("species"), store.listMaster("cut"), store.listMaster("sausage_type"),
        store.listMaster("sausage_style"), store.listAnimals(), store.listBatches(),
      ]);
      [locations, styles, animals, batches] = [l, st, a, b];
      species = s.map((x) => x.name);
      cuts = c.map((x) => x.name);
      types = t.map((x) => x.name);
      setKind("meat");
    } catch (e) {
      Toasts.error(e);
    }
  });

  const setKind = (k: StockKind) => {
    kind = k;
    weight = "";
    const last = lastLocation.get(k);
    locationId = locations.some((l) => l.id === last && l.active) ? last : null;
  };

  const pickAnimal = (id: number | null) => {
    animalId = id;
    const a = animals.find((x) => x.id === id);
    if (a) meatSpecies = a.species;
  };

  const pickBatch = (id: number | null) => {
    batchId = id;
    const b = batches.find((x) => x.id === id);
    if (b) producedOn = b.produced_on;
  };

  const buildItems = async (count: number): Promise<StockItemInput[]> => {
    if (kind === "meat") {
      const title = `${meatSpecies.trim()} – ${cut.trim()}`;
      const data = { species: meatSpecies.trim(), cut: cut.trim(), weight_g: parseWeight(weight) };
      return (await store.newCodes(count)).map((code) => ({
        code, kind, title, data, produced_on: producedOn, animal_id: animalId,
        placements: [{ location_id: locationId, quantity: 1 }],
      }));
    }
    const type = sausageType.trim();
    const style = sausageStyle.trim();
    const data: SausagePackData = {
      sausage_type: type,
      sausage_style: style,
      title: sausageTitle(type),
      ingredients: ingredientsFromRecipe(styles.find((s) => s.name === style)?.recipe, type),
      weight: weight.trim(),
    };
    const existing =
      batchId === null
        ? undefined
        : (await store.listStock({ batchId, includeEmpty: true })).find((i) => sameProduct(i.data as SausagePackData, data));
    const code = existing?.code ?? (await store.newCodes(1))[0];
    return [{
      code, kind, title: [data.title, style].filter(Boolean).join(" – "), data, produced_on: producedOn, batch_id: batchId,
      placements: [{ location_id: locationId, quantity: count }],
    }];
  };

  const save = async (e: Event) => {
    e.preventDefault();
    if (saving || weightInvalid) return;
    saving = true;
    try {
      const count = Math.max(1, Math.round(quantity || 1));
      const items = await buildItems(count);
      await store.bookStock(items);
      lastLocation.set(kind, locationId);
      done = { codes: items.map((i) => i.code), title: items[0].title, count };
      cut = "";
      weight = "";
      quantity = 1;
      window.scrollTo({ top: 0 });
    } catch (err) {
      Toasts.error(err);
    } finally {
      saving = false;
    }
  };
</script>

<h3 class="h5 mb-3">Packungen von Hand erfassen</h3>

{#if done}
  <div class="alert alert-success d-flex flex-wrap gap-2 align-items-center">
    <span class="me-auto"><MdIcon icon="check_circle" /> {done.count} × {done.title} eingebucht.</span>
    <a class="btn btn-sm btn-success" href="#/lager/druck?codes={done.codes.join(',')}&alle=1"><MdIcon icon="print" /> Etiketten drucken</a>
  </div>
{/if}

<form class="card" onsubmit={save}>
  <div class="card-body">
    <div class="btn-group mb-3" role="group" aria-label="Art">
      <button type="button" class="btn {kind === 'meat' ? 'btn-success' : 'btn-outline-secondary'}" onclick={() => setKind("meat")}>Wildfleisch</button>
      <button type="button" class="btn {kind === 'sausage' ? 'btn-success' : 'btn-outline-secondary'}" onclick={() => setKind("sausage")}>Wurst</button>
    </div>
    <div class="row g-3">
      {#if kind === "meat"}
        <div class="col-12">
          <label class="form-label" for="sa-animal">Erlegtes Stück</label>
          <select id="sa-animal" class="form-select" bind:value={() => animalId, pickAnimal}>
            <option value={null}>keine Zuordnung</option>
            {#each animals as a (a.id)}<option value={a.id}>{formatDate(a.harvested_on)} · {animalTitle(a)}{a.place ? ` · ${a.place}` : ""}</option>{/each}
          </select>
        </div>
        <div class="col-sm-4">
          <label class="form-label" for="sa-species">Tierart</label>
          <input id="sa-species" class="form-control" list="sa-species-list" maxlength="100" autocomplete="off" disabled={animalId !== null} bind:value={meatSpecies} required />
          <datalist id="sa-species-list">{#each species as s (s)}<option value={s}></option>{/each}</datalist>
        </div>
        <div class="col-sm-8">
          <label class="form-label" for="sa-cut">Teilstück</label>
          <input id="sa-cut" class="form-control" list="sa-cut-list" maxlength="150" autocomplete="off" bind:value={cut} required />
          <datalist id="sa-cut-list">{#each cuts as c (c)}<option value={c}></option>{/each}</datalist>
        </div>
      {:else}
        <div class="col-12">
          <label class="form-label" for="sa-batch">Charge</label>
          <select id="sa-batch" class="form-select" bind:value={() => batchId, pickBatch}>
            <option value={null}>ohne Charge</option>
            {#each batches as b (b.id)}<option value={b.id}>#{b.number} · {formatDate(b.produced_on)}</option>{/each}
          </select>
        </div>
        <div class="col-sm-6">
          <label class="form-label" for="sa-type">Sorte</label>
          <input id="sa-type" class="form-control" list="sa-type-list" maxlength="100" autocomplete="off" bind:value={sausageType} required />
          <datalist id="sa-type-list">{#each types as t (t)}<option value={t}></option>{/each}</datalist>
        </div>
        <div class="col-sm-6">
          <label class="form-label" for="sa-style">Zubereitung</label>
          <input id="sa-style" class="form-control" list="sa-style-list" maxlength="150" autocomplete="off" bind:value={sausageStyle} />
          <datalist id="sa-style-list">{#each styles as s (s.id)}<option value={s.name}></option>{/each}</datalist>
        </div>
      {/if}
      <div class="col-6 col-sm-4">
        <label class="form-label" for="sa-weight">{kind === "meat" ? "Gewicht" : "Inhalt / Gewicht"}</label>
        <input id="sa-weight" class="form-control {weightInvalid ? 'is-invalid' : ''}" maxlength="100" placeholder={kind === "meat" ? "z. B. 885 g" : "z. B. 6 Stück"} bind:value={weight} />
        {#if kind === "meat" && parseWeight(weight)}<div class="form-text">{formatWeight(parseWeight(weight))} je Packung</div>{/if}
      </div>
      <div class="col-6 col-sm-4">
        <label class="form-label" for="sa-qty">Packungen</label>
        <input id="sa-qty" class="form-control" type="number" min="1" max="500" step="1" bind:value={quantity} required />
      </div>
      <div class="col-6 col-sm-4">
        <label class="form-label" for="sa-date">Produktion</label>
        <input id="sa-date" class="form-control" type="date" bind:value={producedOn} required />
      </div>
      <div class="col-6 col-sm-4">
        <div class="form-label">Lagerort</div>
        <LocationSelect {locations} value={locationId} onPick={(id) => (locationId = id)} />
      </div>
    </div>
    <div class="d-flex gap-2 mt-3">
      <button class="btn btn-success" disabled={saving || weightInvalid}><MdIcon icon="save" /> Einbuchen</button>
      <a class="btn btn-outline-secondary" href="#/lager">Zum Lager</a>
    </div>
  </div>
</form>
