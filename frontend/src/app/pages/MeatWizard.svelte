<script lang="ts">
  import { onMount, tick } from "svelte";
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import { Toasts } from "$/utils/toasts";
  import ChoiceGrid from "../components/ChoiceGrid.svelte";
  import FoodIcon from "../components/FoodIcon.svelte";
  import LabelImage from "../components/LabelImage.svelte";
  import AnimalForm from "../components/AnimalForm.svelte";
  import BookStep, { type BookSession } from "../components/BookStep.svelte";
  import Stepper from "../components/Stepper.svelte";
  import TemplatePicker from "../components/TemplatePicker.svelte";
  import { store } from "../core/datastore";
  import { formatDate, formatWeight, meatPages, meatTitle, parseWeight, todayIso } from "../core/placeholders";
  import { lastTemplate, router } from "../core/router.svelte";
  import { matchPictograms, pictogramsFor, type Pictogram } from "../core/pictograms";
  import { animalTitle, kgText } from "../core/stock";
  import type { Animal, BusinessField, MasterItem, MeatJobData, PrintJob, TemplateFull, TemplateSummary } from "../core/types";

  interface Row {
    cut: string;
    weightText: string;
    quantity: number;
  }

  const STEPS = ["Template", "Herkunft", "Datum", "Labels", "Drucken"];

  let step = $state(0);
  let reachable = $state(0);
  let templates = $state<TemplateSummary[]>([]);
  let templateId = $state<number | null>(null);
  let template = $state<TemplateFull | null>(null);
  let speciesList = $state<MasterItem[]>([]);
  let cuts = $state<MasterItem[]>([]);
  let fields = $state<BusinessField[]>([]);
  let pictograms = $state<Pictogram[]>([]);
  let species = $state("");
  let productionDate = $state(todayIso());
  let rows = $state<Row[]>([]);
  let selectedRow = $state(0);
  let freeCut = $state("");
  let reprintOf = $state<number | null>(null);
  let loading = $state(true);

  let animals = $state<Animal[]>([]);
  let animalId = $state<number | null>(null);
  let allAnimals = $state(false);
  let newAnimal = $state(false);
  let session = $state<BookSession | null>(null);
  const animal = $derived(animals.find((a) => a.id === animalId) ?? null);
  const shownAnimals = $derived(allAnimals ? animals : animals.slice(0, 6));

  const cutGroups = $derived.by(() => {
    const groups = new Map<string, MasterItem[]>();
    for (const c of cuts) {
      const g = c.group || "Weitere";
      if (!groups.has(g)) groups.set(g, []);
      groups.get(g)!.push(c);
    }
    return [...groups.entries()];
  });

  const weightOf = (r: Row) => parseWeight(r.weightText);
  const invalidWeight = (r: Row) => r.weightText.trim() !== "" && weightOf(r) === null;

  const jobData = (): MeatJobData => ({
    species,
    animal_id: animal?.id ?? null,
    items: rows
      .filter((r) => r.cut.trim())
      .map((r) => ({ cut: r.cut.trim(), weight_g: weightOf(r), quantity: Math.max(1, Math.round(r.quantity || 1)) })),
  });

  const pages = $derived(meatPages(jobData(), productionDate, fields, pictograms, animal));
  const speciesIcon = (name: string) => matchPictograms(name, pictograms)[0]?.data;
  const previewVars = $derived(
    pages[Math.min(selectedRow, pages.length - 1)]?.variables ??
      meatPages({ species, items: [{ cut: "Teilstück", weight_g: null, quantity: 1 }] }, productionDate, fields, pictograms, animal)[0]
        .variables,
  );

  const goto = (idx: number) => {
    step = idx;
    reachable = Math.max(reachable, idx);
    window.scrollTo({ top: 0 });
  };

  const pickTemplate = async (id: number) => {
    try {
      template = await store.getTemplate(id);
      templateId = id;
      lastTemplate.set("meat", id);
      goto(species ? (rows.length ? 3 : 2) : 1);
    } catch (e) {
      Toasts.error(e);
    }
  };

  /** Tierart ohne erlegtes Stück (z. B. zugekauft) */
  const pickSpecies = (s: string) => {
    animalId = null;
    species = s;
    goto(2);
  };

  const pickAnimal = (a: Animal) => {
    animalId = a.id;
    species = a.species;
    goto(2);
  };

  const addRow = async (cut: string) => {
    rows.push({ cut, weightText: "", quantity: 1 });
    selectedRow = rows.length - 1;
    await tick();
    document.getElementById(`w-${selectedRow}`)?.focus();
  };

  const addFree = (e: Event) => {
    e.preventDefault();
    if (freeCut.trim()) {
      addRow(freeCut.trim());
      freeCut = "";
    }
  };

  const removeRow = (idx: number) => {
    rows.splice(idx, 1);
    selectedRow = Math.max(0, Math.min(selectedRow, rows.length - 1));
  };

  const moveRow = (idx: number, dir: -1 | 1) => {
    const j = idx + dir;
    if (j < 0 || j >= rows.length) return;
    [rows[idx], rows[j]] = [rows[j], rows[idx]];
    selectedRow = j;
  };

  const toPrint = () => {
    if (!productionDate || !species) {
      Toasts.error(species ? "Bitte das Produktionsdatum angeben" : "Bitte die Herkunft wählen");
      return;
    }
    if (!rows.some((r) => r.cut.trim())) {
      Toasts.error("Mindestens ein Label hinzufügen");
      return;
    }
    if (rows.some(invalidWeight)) {
      Toasts.error("Gewicht nicht erkannt – z. B. 885, 885 g oder 1,24 kg");
      return;
    }
    goto(4);
  };

  const buildJob = (codes: string[]) => {
    const data = { ...jobData(), codes };
    return {
      kind: "meat" as const,
      title: meatTitle(data),
      template_id: templateId,
      production_date: productionDate,
      data,
      label_count: pages.reduce((n, p) => n + p.quantity, 0),
      reprint_of: reprintOf,
    };
  };

  /** eine Packung je Label, in derselben Reihenfolge wie die Codes */
  const makeItems = (codes: string[]) => {
    const packs = jobData().items.flatMap((i) => Array.from({ length: i.quantity }, () => i));
    return packs.map(({ cut, weight_g }, idx) => ({
      code: codes[idx],
      kind: "meat" as const,
      title: `${species} – ${cut}`,
      data: { species, cut, weight_g },
      produced_on: productionDate,
      animal_id: animal?.id ?? null,
    }));
  };

  const onSaved = (job: PrintJob) => {
    // weiterer Druck desselben Auftrags zählt als Nachdruck
    reprintOf = job.id;
  };

  const loadFromHistory = async (id: number) => {
    const job = (await store.getHistory(id)) as PrintJob<MeatJobData>;
    if (job.kind !== "meat") throw new Error("Eintrag ist kein Wildfleisch-Auftrag");
    species = job.data.species;
    animalId = job.data.animal_id ?? null;
    rows = job.data.items.map((i) => ({
      cut: i.cut,
      weightText: i.weight_g ? String(i.weight_g) : "",
      quantity: i.quantity,
    }));
    reprintOf = job.id;
    productionDate = todayIso();
    if (job.template_id && templates.some((t) => t.id === job.template_id)) {
      template = await store.getTemplate(job.template_id);
      templateId = job.template_id;
      reachable = 4;
      step = 2; // Datum ist meist das, was sich beim Nachdruck ändert
    } else {
      reachable = 0;
      Toasts.message("Template des Auftrags existiert nicht mehr – bitte neu wählen");
    }
  };

  onMount(async () => {
    try {
      [templates, speciesList, cuts, animals] = await Promise.all([
        store.listTemplates("meat"),
        store.listMaster("species"),
        store.listMaster("cut"),
        store.listAnimals(),
      ]);
      fields = (await store.getSettings()).business_fields;
      pictograms = pictogramsFor(await store.getAssets<Pictogram>("pictograms"), "meat");
      const from = Number(router.query.get("from"));
      if (from) {
        await loadFromHistory(from);
      } else {
        const last = lastTemplate.get("meat");
        if (last && templates.some((t) => t.id === last)) templateId = last;
        else if (templates.length === 1) templateId = templates[0].id;
      }
    } catch (e) {
      Toasts.error(e);
    } finally {
      loading = false;
    }
  });
</script>

<h2 class="h4 mb-3"><FoodIcon kind="meat" /> Wildfleisch-Labels {#if reprintOf}<span class="badge text-bg-secondary fs-6">Nachdruck</span>{/if}</h2>

<Stepper steps={STEPS} current={step} {reachable} onSelect={(i) => (i === 4 ? toPrint() : goto(i))} />

{#if loading}
  <div class="spinner-border"></div>
{:else if step === 0}
  <p class="text-secondary">Welches Label-Template soll verwendet werden?</p>
  <TemplatePicker {templates} selected={templateId} onPick={pickTemplate} />
{:else if step === 1}
  {#if newAnimal}
    <AnimalForm {animals} onCancel={() => (newAnimal = false)} onSaved={(a) => { animals = [a, ...animals]; newAnimal = false; pickAnimal(a); }} />
  {:else}
    <h3 class="h6">Von welchem erlegten Stück?</h3>
    <div class="list-group mb-2">
      {#each shownAnimals as a (a.id)}
        <button class="list-group-item list-group-item-action {a.id === animalId ? 'list-group-item-success' : ''}" onclick={() => pickAnimal(a)}>
          <span class="fw-semibold">{animalTitle(a)}</span>
          <span class="d-block small text-secondary">{[formatDate(a.harvested_on), a.place, a.hunter, a.dressed_weight_g ? `${kgText(a.dressed_weight_g)} kg` : ""].filter(Boolean).join(" · ")}</span>
        </button>
      {:else}
        <div class="list-group-item text-secondary fst-italic">Noch kein erlegtes Stück eingetragen.</div>
      {/each}
    </div>
    <div class="d-flex flex-wrap gap-2 mb-4">
      <button class="btn btn-success" onclick={() => (newAnimal = true)}><MdIcon icon="add" /> Erlegtes Stück</button>
      {#if animals.length > shownAnimals.length}
        <button class="btn btn-outline-secondary" onclick={() => (allAnimals = true)}>Alle {animals.length} anzeigen</button>
      {/if}
    </div>
  {/if}
  <h3 class="h6">Ohne Zuordnung – nur Tierart</h3>
  <ChoiceGrid options={speciesList.map((s) => s.name)} value={animal ? "" : species} onPick={pickSpecies} freeTextLabel="Andere Tierart" iconFor={speciesIcon} />
{:else if step === 2}
  <p class="text-secondary">Produktionsdatum</p>
  <div class="d-flex flex-wrap gap-2 align-items-center mb-3">
    <input type="date" class="form-control form-control-lg w-auto" bind:value={productionDate} />
    <button class="btn btn-outline-secondary" onclick={() => (productionDate = todayIso())}>Heute</button>
    <button class="btn btn-outline-secondary" onclick={() => (productionDate = todayIso(-1))}>Gestern</button>
    <button class="btn btn-outline-secondary" onclick={() => (productionDate = todayIso(-2))}>Vorgestern</button>
  </div>
  <button class="btn btn-primary btn-lg" disabled={!productionDate} onclick={() => goto(3)}>
    Weiter <MdIcon icon="arrow_forward" />
  </button>
{:else if step === 3}
  <div class="row g-3">
    <div class="col-lg-5 order-lg-2">
      <div class="card sticky-lg-top" style="top: 4.5rem">
        <div class="card-body text-center">
          <LabelImage template={template?.label ?? null} variables={previewVars} />
          <div class="small text-secondary mt-2">
            {species} · {formatDate(productionDate)} · {template?.name}
          </div>
        </div>
      </div>
    </div>
    <div class="col-lg-7 order-lg-1">
      <h3 class="h6">Schnellauswahl</h3>
      {#each cutGroups as [group, items] (group)}
        <div class="mb-2">
          <div class="small text-secondary">{group}</div>
          <div class="d-flex flex-wrap gap-1">
            {#each items as c (c.id)}
              <button class="btn btn-outline-success" onclick={() => addRow(c.name)}>
                <MdIcon icon="add" />{c.name}
              </button>
            {/each}
          </div>
        </div>
      {/each}
      <form class="input-group my-3" onsubmit={addFree}>
        <input class="form-control" placeholder="Anderes Stück (Freitext)" bind:value={freeCut} />
        <button class="btn btn-success" disabled={!freeCut.trim()}><MdIcon icon="add" /> Hinzufügen</button>
      </form>

      <h3 class="h6">Labels ({rows.length})</h3>
      {#if rows.length === 0}
        <div class="text-secondary fst-italic mb-3">Noch keine Labels – Stück aus der Schnellauswahl antippen.</div>
      {/if}
      <ul class="list-group mb-3">
        {#each rows as row, idx (idx)}
          <li class="list-group-item {idx === selectedRow ? 'list-group-item-success' : ''}">
            <div class="d-flex flex-wrap gap-2 align-items-center" role="presentation" onfocusin={() => (selectedRow = idx)} onclick={() => (selectedRow = idx)}>
              <input class="form-control flex-grow-1" style="min-width: 10rem; flex-basis: 12rem" bind:value={row.cut} aria-label="Teilstück" />
              <div class="input-group" style="width: 11rem">
                <input
                  id="w-{idx}"
                  class="form-control {invalidWeight(row) ? 'is-invalid' : ''}"
                  inputmode="decimal"
                  placeholder="Gewicht"
                  bind:value={row.weightText}
                  aria-label="Gewicht" />
                <span class="input-group-text">{formatWeight(weightOf(row)) || "g"}</span>
              </div>
              <div class="input-group" style="width: 8.5rem" title="Anzahl Labels">
                <button class="btn btn-outline-secondary" onclick={() => (row.quantity = Math.max(1, row.quantity - 1))}>−</button>
                <input class="form-control text-center" type="number" min="1" bind:value={row.quantity} aria-label="Anzahl" />
                <button class="btn btn-outline-secondary" onclick={() => row.quantity++}>+</button>
              </div>
              <div class="btn-group">
                <button class="btn btn-sm btn-outline-secondary" title="nach oben" onclick={() => moveRow(idx, -1)}><MdIcon icon="arrow_upward" /></button>
                <button class="btn btn-sm btn-outline-secondary" title="nach unten" onclick={() => moveRow(idx, 1)}><MdIcon icon="arrow_downward" /></button>
                <button class="btn btn-sm btn-outline-danger" title="entfernen" onclick={() => removeRow(idx)}><MdIcon icon="delete" /></button>
              </div>
            </div>
          </li>
        {/each}
      </ul>
      <button class="btn btn-primary btn-lg" disabled={rows.length === 0} onclick={toPrint}>
        Weiter zum Druck <MdIcon icon="arrow_forward" />
      </button>
    </div>
  </div>
{:else if step === 4 && template}
  <BookStep kind="meat" {template} {pages} {buildJob} {makeItems} {onSaved} bind:session />
{/if}
