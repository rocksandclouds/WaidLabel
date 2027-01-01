<script lang="ts">
  import { onMount, untrack } from "svelte";
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import { Toasts } from "$/utils/toasts";
  import PhotoButton from "./PhotoButton.svelte";
  import PositionPicker from "./PositionPicker.svelte";
  import { auth } from "../core/auth.svelte";
  import { store } from "../core/datastore";
  import { positionOf, type Position } from "../core/map";
  import type { PreparedPhoto } from "../core/photo";
  import { todayIso } from "../core/placeholders";
  import { animalInput, kgText, parseKg, SEX_LABEL, sexOfType, suggestions } from "../core/stock";
  import type { Animal, AnimalInput, MasterItem, Sex } from "../core/types";

  interface Props {
    /** bisherige Einträge (Vorschläge für Erleger und Ort) */
    animals: Animal[];
    /** null = neu anlegen */
    animal?: Animal | null;
    onSaved: (animal: Animal) => void;
    onCancel: () => void;
  }
  let { animals, animal = null, onSaved, onCancel }: Props = $props();

  const SEXES: [Sex | null, string][] = [["m", SEX_LABEL.m], ["w", SEX_LABEL.w], [null, "unbekannt"]];

  const initial = (): AnimalInput => {
    if (animal) return animalInput(animal);
    return {
      species: "", sex: null, animal_type: "", harvested_on: todayIso(),
      hunter: animals.find((a) => a.mine)?.hunter ?? auth.user?.display_name ?? "", place: "", dressed_weight_g: null, lat: null, lon: null,
      private: false, place_private: false,
    };
  };
  let form = $state(untrack(initial));
  let weightText = $state(untrack(() => kgText(animal?.dressed_weight_g)));
  let speciesList = $state<string[]>([]);
  let types = $state<MasterItem[]>([]);
  let saving = $state(false);
  /** neue Fotos, werden mit dem Speichern hochgeladen */
  let newPhotos = $state<PreparedPhoto[]>([]);
  /** Karte erst auf Wunsch öffnen (lädt Kacheln aus dem Internet) */
  let showMap = $state(untrack(() => !!animal && positionOf(animal) !== null));
  /** Aufnahmeort eines Fotos, wenn schon ein anderer Pin gesetzt ist */
  let photoPos = $state<Position | null>(null);
  /** ein fremder privater Ort: nicht sichtbar, der Server lässt ihn beim Speichern unverändert */
  const hiddenPlace = $derived(!!animal && !animal.mine && animal.place_private);
  const position = $derived(positionOf(form));
  const near = $derived(animals.map(positionOf).find((p) => p !== null) ?? null);

  const setPosition = (p: Position | null) => {
    form.lat = p?.lat ?? null;
    form.lon = p?.lon ?? null;
  };

  const addPhoto = (p: PreparedPhoto) => {
    newPhotos = [...newPhotos, p];
    if (!p.position) return;
    if (position) photoPos = p.position;
    else {
      setPosition(p.position);
      showMap = true;
      Toasts.message("Erlegeort aus dem Foto übernommen – bitte auf der Karte prüfen");
    }
  };

  const hunters = $derived(suggestions(animals.map((a) => a.hunter)));
  const places = $derived(suggestions(animals.map((a) => a.place)));
  const speciesOptions = $derived(
    form.species && !speciesList.includes(form.species) ? [form.species, ...speciesList] : speciesList,
  );
  const typeOptions = $derived(types.filter((t) => t.group === form.species).map((t) => t.name));
  const weightInvalid = $derived(weightText.trim() !== "" && parseKg(weightText) === null);

  onMount(async () => {
    try {
      const [species, typeItems] = await Promise.all([store.listMaster("species"), store.listMaster("animal_type")]);
      speciesList = species.map((s) => s.name);
      types = typeItems;
      form.species ||= speciesList[0] ?? "";
    } catch (e) {
      Toasts.error(e);
    }
  });

  const pickType = (type: string) => {
    form.animal_type = form.animal_type === type ? "" : type;
    form.sex = sexOfType(form.animal_type) ?? form.sex;
  };

  const save = async (e: Event) => {
    e.preventDefault();
    if (weightInvalid || saving) return;
    saving = true;
    try {
      const body = { ...form, dressed_weight_g: parseKg(weightText) };
      const saved = animal ? await store.updateAnimal(animal.id, body) : await store.createAnimal(body);
      // Das Stück ist gespeichert: ein fehlgeschlagenes Foto darf kein zweites Anlegen auslösen
      for (const photo of newPhotos) {
        try {
          saved.photos.push(await store.addAnimalPhoto(saved.id, photo));
        } catch (err) {
          Toasts.error(err);
        }
      }
      onSaved(saved);
    } catch (err) {
      Toasts.error(err);
    } finally {
      saving = false;
    }
  };
</script>

<form class="card mb-4" onsubmit={save}>
  <div class="card-header fw-semibold">{!animal ? "Neues erlegtes Stück" : "Erlegtes Stück bearbeiten"}</div>
  <div class="card-body">
    <div class="row g-3">
      <div class="col-sm-6">
        <label class="form-label" for="an-species">Wildart</label>
        <select id="an-species" class="form-select" bind:value={form.species} onchange={() => { form.animal_type = ""; form.sex = null; }} required>
          {#each speciesOptions as s (s)}<option value={s}>{s}</option>{/each}
        </select>
      </div>
      <div class="col-sm-6">
        <label class="form-label" for="an-date">Erlegedatum</label>
        <input id="an-date" type="date" class="form-control" max={todayIso()} bind:value={form.harvested_on} required />
      </div>
      <div class="col-12">
        <label class="form-label" for="an-type">Typ</label>
        {#if typeOptions.length}
          <div class="d-flex flex-wrap gap-2 mb-2">
            {#each typeOptions as t (t)}
              <button type="button" class="btn {form.animal_type === t ? 'btn-success' : 'btn-outline-secondary'}" aria-pressed={form.animal_type === t} onclick={() => pickType(t)}>{t}</button>
            {/each}
          </div>
        {/if}
        <input id="an-type" class="form-control" maxlength="100" placeholder="oder eigene Angabe" bind:value={form.animal_type} />
      </div>
      <div class="col-12">
        <div class="form-label">Geschlecht</div>
        <div class="btn-group" role="group" aria-label="Geschlecht">
          {#each SEXES as [value, label] (label)}
            <button type="button" class="btn {form.sex === value ? 'btn-success' : 'btn-outline-secondary'}" aria-pressed={form.sex === value} onclick={() => (form.sex = value)}>{label}</button>
          {/each}
        </div>
      </div>
      <div class="col-sm-4">
        <label class="form-label" for="an-hunter">Erleger</label>
        <input id="an-hunter" class="form-control" maxlength="200" list="an-hunters" autocomplete="off" bind:value={form.hunter} />
        <datalist id="an-hunters">{#each hunters as h (h)}<option value={h}></option>{/each}</datalist>
      </div>
      <div class="col-sm-4">
        <label class="form-label" for="an-place">Erlegeort</label>
        <input id="an-place" class="form-control" maxlength="200" list="an-places" autocomplete="off" disabled={hiddenPlace} placeholder={hiddenPlace ? "privat" : ""} bind:value={form.place} />
        <datalist id="an-places">{#each places as p (p)}<option value={p}></option>{/each}</datalist>
      </div>
      <div class="col-sm-4">
        <label class="form-label" for="an-weight">Gewicht aufgebrochen</label>
        <div class="input-group">
          <input id="an-weight" class="form-control {weightInvalid ? 'is-invalid' : ''}" inputmode="decimal" placeholder="z. B. 12,5" bind:value={weightText} />
          <span class="input-group-text">kg</span>
        </div>
      </div>
      <div class="col-12">
        <div class="form-label">{animal ? "Weitere Erlegerfotos" : "Erlegerfotos"}</div>
        <div class="d-flex flex-wrap align-items-center gap-2">
          {#each newPhotos as p, i (p)}
            <button type="button" class="btn p-0 border-0 position-relative" title="Foto entfernen" aria-label="Foto {i + 1} entfernen" onclick={() => (newPhotos = newPhotos.filter((x) => x !== p))}>
              <img class="wl-photo-thumb" src={p.thumb} alt="" />
              <span class="badge text-bg-dark position-absolute top-0 end-0 m-1"><MdIcon icon="close" /></span>
            </button>
          {/each}
          <PhotoButton label="Foto hinzufügen" onPhoto={addPhoto} />
        </div>
      </div>
      {#if !hiddenPlace}
      <div class="col-12">
        <div class="form-label">Erlegeort auf der Karte</div>
        {#if photoPos}
          <div class="alert alert-info d-flex flex-wrap align-items-center gap-2 py-2">
            <span class="me-auto">Das neue Foto enthält einen Aufnahmeort.</span>
            <button type="button" class="btn btn-sm btn-outline-secondary" onclick={() => { setPosition(photoPos); photoPos = null; showMap = true; }}>Pin dorthin setzen</button>
            <button type="button" class="btn btn-sm btn-outline-secondary" onclick={() => (photoPos = null)}>Pin behalten</button>
          </div>
        {/if}
        {#if showMap}
          <PositionPicker value={position} {near} onChange={setPosition} />
        {:else}
          <button type="button" class="btn btn-outline-secondary" onclick={() => (showMap = true)}><MdIcon icon="add_location_alt" /> Auf der Karte setzen</button>
        {/if}
      </div>
      {/if}
      {#if !animal || animal.mine}
        <div class="col-12">
          <div class="form-label">Wer sieht das?</div>
          <div class="form-check form-switch">
            <input class="form-check-input" type="checkbox" id="an-private" bind:checked={form.private} />
            <label class="form-check-label" for="an-private">Ganzes Stück privat</label>
          </div>
          <div class="form-check form-switch">
            <input class="form-check-input" type="checkbox" id="an-place-private" disabled={form.private} bind:checked={() => form.private || form.place_private, (v) => (form.place_private = v)} />
            <label class="form-check-label" for="an-place-private">Erlegeort privat (Name und Karte)</label>
          </div>
          <div class="form-text">Privates siehst nur du. Alles andere sehen alle Benutzer. Einzelne Fotos stellst du in der Großansicht auf privat.</div>
        </div>
      {/if}
    </div>
    <div class="d-flex gap-2 mt-3">
      <button class="btn btn-success" disabled={saving || weightInvalid}><MdIcon icon="save" /> Speichern</button>
      <button type="button" class="btn btn-outline-secondary" onclick={() => onCancel()}>Abbrechen</button>
    </div>
  </div>
</form>
