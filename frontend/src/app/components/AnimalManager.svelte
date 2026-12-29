<script lang="ts">
  import { onMount } from "svelte";
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import { appConfirm } from "$/stores/confirm";
  import { Toasts } from "$/utils/toasts";
  import { store } from "../core/datastore";
  import { formatDate, todayIso } from "../core/placeholders";
  import { animalTitle, huntingYear, kgText, parseKg, SEX_LABEL, sexOfType, suggestions } from "../core/stock";
  import type { Animal, AnimalInput, MasterItem, Sex } from "../core/types";

  const SEXES: [Sex | null, string][] = [["m", SEX_LABEL.m], ["w", SEX_LABEL.w], [null, "unbekannt"]];

  let animals = $state<Animal[]>([]);
  let speciesList = $state<string[]>([]);
  let types = $state<MasterItem[]>([]);
  let q = $state("");
  let loading = $state(true);
  let saving = $state(false);
  let form = $state<AnimalInput | null>(null);
  let editId = $state<number | null>(null);
  let weightText = $state("");

  const hunters = $derived(suggestions(animals.map((a) => a.hunter)));
  const places = $derived(suggestions(animals.map((a) => a.place)));
  const speciesOptions = $derived(
    form?.species && !speciesList.includes(form.species) ? [form.species, ...speciesList] : speciesList,
  );
  const typeOptions = $derived(types.filter((t) => t.group === form?.species).map((t) => t.name));
  const weightInvalid = $derived(weightText.trim() !== "" && parseKg(weightText) === null);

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
      const [list, species, typeItems] = await Promise.all([
        store.listAnimals(), store.listMaster("species"), store.listMaster("animal_type"),
      ]);
      animals = list;
      speciesList = species.map((s) => s.name);
      types = typeItems;
    } catch (e) {
      Toasts.error(e);
    } finally {
      loading = false;
    }
  });

  const openNew = () => {
    editId = null;
    weightText = "";
    form = {
      species: speciesList[0] ?? "", sex: null, animal_type: "", harvested_on: todayIso(),
      hunter: animals[0]?.hunter ?? "", place: "", dressed_weight_g: null,
    };
  };

  const openEdit = ({ id, ...data }: Animal) => {
    editId = id;
    weightText = kgText(data.dressed_weight_g);
    form = data;
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const pickType = (type: string) => {
    if (!form) return;
    form.animal_type = form.animal_type === type ? "" : type;
    form.sex = sexOfType(form.animal_type) ?? form.sex;
  };

  const save = async (e: Event) => {
    e.preventDefault();
    if (!form || weightInvalid || saving) return;
    saving = true;
    try {
      const body = { ...form, dressed_weight_g: parseKg(weightText) };
      if (editId === null) await store.createAnimal(body);
      else await store.updateAnimal(editId, body);
      form = null;
      animals = await store.listAnimals();
    } catch (err) {
      Toasts.error(err);
    } finally {
      saving = false;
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
      if (editId === a.id) form = null;
    } catch (e) {
      Toasts.error(e);
    }
  };
</script>

{#if form}
  <form class="card mb-4" onsubmit={save}>
    <div class="card-header fw-semibold">{editId === null ? "Neues erlegtes Stück" : "Erlegtes Stück bearbeiten"}</div>
    <div class="card-body">
      <div class="row g-3">
        <div class="col-sm-6">
          <label class="form-label" for="an-species">Wildart</label>
          <select id="an-species" class="form-select" bind:value={form.species} onchange={() => { if (form) { form.animal_type = ""; form.sex = null; } }} required>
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
              <button type="button" class="btn {form.sex === value ? 'btn-success' : 'btn-outline-secondary'}" aria-pressed={form.sex === value} onclick={() => { if (form) form.sex = value; }}>{label}</button>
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
          <input id="an-place" class="form-control" maxlength="200" list="an-places" autocomplete="off" bind:value={form.place} />
          <datalist id="an-places">{#each places as p (p)}<option value={p}></option>{/each}</datalist>
        </div>
        <div class="col-sm-4">
          <label class="form-label" for="an-weight">Gewicht aufgebrochen</label>
          <div class="input-group">
            <input id="an-weight" class="form-control {weightInvalid ? 'is-invalid' : ''}" inputmode="decimal" placeholder="z. B. 12,5" bind:value={weightText} />
            <span class="input-group-text">kg</span>
          </div>
        </div>
      </div>
      <div class="d-flex gap-2 mt-3">
        <button class="btn btn-success" disabled={saving || weightInvalid}><MdIcon icon="save" /> Speichern</button>
        <button type="button" class="btn btn-outline-secondary" onclick={() => (form = null)}>Abbrechen</button>
      </div>
    </div>
  </form>
{:else}
  <div class="d-flex flex-wrap gap-2 mb-3">
    <button class="btn btn-success" disabled={loading} onclick={openNew}><MdIcon icon="add" /> Erlegtes Stück</button>
    <input class="form-control w-auto flex-grow-1" placeholder="Suchen …" aria-label="Suchen" bind:value={q} />
  </div>
{/if}

{#if !loading && !animals.length && !form}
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
        </div>
        <div class="btn-group btn-group-sm flex-shrink-0">
          <button class="btn btn-outline-secondary" title="bearbeiten" aria-label="bearbeiten" onclick={() => openEdit(a)}><MdIcon icon="edit" /></button>
          <button class="btn btn-outline-danger" title="löschen" aria-label="löschen" onclick={() => remove(a)}><MdIcon icon="delete" /></button>
        </div>
      </div>
    {/each}
  </div>
{/each}
