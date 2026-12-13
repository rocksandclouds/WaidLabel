<script lang="ts">
  import { onMount, tick } from "svelte";
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import { Toasts } from "$/utils/toasts";
  import FoodIcon from "../components/FoodIcon.svelte";
  import LabelImage from "../components/LabelImage.svelte";
  import PrintStep from "../components/PrintStep.svelte";
  import Stepper from "../components/Stepper.svelte";
  import TemplatePicker from "../components/TemplatePicker.svelte";
  import { store } from "../core/datastore";
  import {
    addMonths, currentMonth, householdPages, householdPictograms, householdTitle,
  } from "../core/placeholders";
  import { lastTemplate, router } from "../core/router.svelte";
  import { pictogramsFor, type Pictogram } from "../core/pictograms";
  import type { BusinessField, HouseholdJobData, MasterItem, PrintJob, TemplateFull, TemplateSummary } from "../core/types";

  interface Row {
    name: string;
    extra: string;
    quantity: number;
    /** YYYY-MM oder leer */
    filled: string;
    bestBefore: string;
  }

  /** Schnellwahl MHD: Monate ab Abfüllung (sonst ab heute) */
  const MHD_QUICK: [number, string][] = [[3, "+3 M"], [6, "+6 M"], [12, "+1 J"], [24, "+2 J"]];

  const STEPS = ["Template", "Labels", "Drucken"];

  let step = $state(0);
  let reachable = $state(0);
  let templates = $state<TemplateSummary[]>([]);
  let templateId = $state<number | null>(null);
  let template = $state<TemplateFull | null>(null);
  let items = $state<MasterItem[]>([]);
  let fields = $state<BusinessField[]>([]);
  let pictograms = $state<Pictogram[]>([]);
  let rows = $state<Row[]>([]);
  let selectedRow = $state(0);
  let freeName = $state("");
  let reprintOf = $state<number | null>(null);
  let loading = $state(true);

  const itemGroups = $derived.by(() => {
    const groups = new Map<string, MasterItem[]>();
    for (const c of items) {
      const g = c.group || "Weitere";
      if (!groups.has(g)) groups.set(g, []);
      groups.get(g)!.push(c);
    }
    return [...groups.entries()];
  });

  const jobData = (): HouseholdJobData => ({
    items: rows
      .filter((r) => r.name.trim())
      .map((r) => ({
        name: r.name.trim(),
        extra: r.extra.trim(),
        quantity: Math.max(1, Math.round(r.quantity || 1)),
        ...(r.filled ? { filled: r.filled } : {}),
        ...(r.bestBefore ? { best_before: r.bestBefore } : {}),
      })),
  });

  const pages = $derived(householdPages(jobData(), fields, pictograms));
  const iconFor = (name: string) => householdPictograms(name, "", pictograms)[0]?.data;
  const previewVars = $derived(
    pages[Math.min(selectedRow, pages.length - 1)]?.variables ??
      householdPages({ items: [{ name: "Inhalt", extra: "", quantity: 1 }] }, fields, pictograms)[0].variables,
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
      lastTemplate.set("household", id);
      goto(1);
    } catch (e) {
      Toasts.error(e);
    }
  };

  const addRow = async (name: string) => {
    // Abfüllung von der vorigen Zeile übernehmen (meist dieselbe Abfüll-Aktion)
    rows.push({ name, extra: "", quantity: 1, filled: rows.at(-1)?.filled ?? "", bestBefore: "" });
    selectedRow = rows.length - 1;
    await tick();
    document.getElementById(`x-${selectedRow}`)?.focus();
  };

  const addFree = (e: Event) => {
    e.preventDefault();
    if (freeName.trim()) {
      addRow(freeName.trim());
      freeName = "";
    }
  };

  const setBestBefore = (row: Row, months: number) => {
    row.bestBefore = addMonths(row.filled || currentMonth(), months);
  };

  const fillAll = () => {
    const month = currentMonth();
    for (const r of rows) r.filled = month;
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
    if (!rows.some((r) => r.name.trim())) {
      Toasts.error("Mindestens ein Label hinzufügen");
      return;
    }
    goto(2);
  };

  const buildJob = () => {
    const data = jobData();
    return {
      kind: "household" as const,
      title: householdTitle(data),
      template_id: templateId,
      production_date: null,
      data,
      label_count: pages.reduce((n, p) => n + p.quantity, 0),
      reprint_of: reprintOf,
    };
  };

  const onSaved = (job: PrintJob) => {
    // weiterer Druck desselben Auftrags zählt als Nachdruck
    reprintOf = job.id;
  };

  const loadFromHistory = async (id: number) => {
    const job = (await store.getHistory(id)) as PrintJob<HouseholdJobData>;
    if (job.kind !== "household") throw new Error("Eintrag ist kein Haushalt-Auftrag");
    // Daten werden übernommen; bei neuer Abfüllung im Labels-Schritt anpassen
    rows = job.data.items.map((i) => ({
      name: i.name,
      extra: i.extra,
      quantity: i.quantity,
      filled: i.filled ?? "",
      bestBefore: i.best_before ?? "",
    }));
    reprintOf = job.id;
    if (job.template_id && templates.some((t) => t.id === job.template_id)) {
      template = await store.getTemplate(job.template_id);
      templateId = job.template_id;
      reachable = 2;
      step = 1;
    } else {
      reachable = 0;
      Toasts.message("Template des Auftrags existiert nicht mehr – bitte neu wählen");
    }
  };

  onMount(async () => {
    try {
      [templates, items] = await Promise.all([store.listTemplates("household"), store.listMaster("household_item")]);
      fields = (await store.getSettings()).business_fields;
      pictograms = pictogramsFor(await store.getAssets<Pictogram>("pictograms"), "household");
      const from = Number(router.query.get("from"));
      if (from) {
        await loadFromHistory(from);
      } else {
        const last = lastTemplate.get("household");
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

<h2 class="h4 mb-3"><FoodIcon kind="household" /> Haushalts-Labels {#if reprintOf}<span class="badge text-bg-secondary fs-6">Nachdruck</span>{/if}</h2>

<Stepper steps={STEPS} current={step} {reachable} onSelect={goto} />

{#if loading}
  <div class="spinner-border"></div>
{:else if step === 0}
  <p class="text-secondary">Welches Label-Template soll verwendet werden?</p>
  <TemplatePicker {templates} selected={templateId} onPick={pickTemplate} />
{:else if step === 1}
  <div class="row g-3">
    <div class="col-lg-5 order-lg-2">
      <div class="card sticky-lg-top" style="top: 4.5rem">
        <div class="card-body text-center">
          <LabelImage template={template?.label ?? null} variables={previewVars} />
          <div class="small text-secondary mt-2">{template?.name}</div>
        </div>
      </div>
    </div>
    <div class="col-lg-7 order-lg-1">
      <h3 class="h6">Schnellauswahl</h3>
      {#each itemGroups as [group, list] (group)}
        <div class="mb-2">
          <div class="small text-secondary">{group}</div>
          <div class="d-flex flex-wrap gap-1">
            {#each list as c (c.id)}
              <button class="btn btn-outline-success" onclick={() => addRow(c.name)}>
                {#if iconFor(c.name)}<img class="pic wl-pic" src={iconFor(c.name)} alt="" />{:else}<MdIcon icon="add" />{/if}{c.name}
              </button>
            {/each}
          </div>
        </div>
      {/each}
      <form class="input-group my-3" onsubmit={addFree}>
        <input class="form-control" placeholder="Anderer Inhalt (Freitext)" bind:value={freeName} />
        <button class="btn btn-success" disabled={!freeName.trim()}><MdIcon icon="add" /> Hinzufügen</button>
      </form>

      <div class="d-flex align-items-center gap-2 mb-2">
        <h3 class="h6 mb-0 me-auto">Labels ({rows.length})</h3>
        {#if rows.length}
          <button class="btn btn-sm btn-outline-secondary" onclick={fillAll} title="Abfüllung aller Labels auf den aktuellen Monat setzen">
            <MdIcon icon="event" /> Abgefüllt: alle diesen Monat
          </button>
        {/if}
      </div>
      {#if rows.length === 0}
        <div class="text-secondary fst-italic mb-3">Noch keine Labels – Inhalt aus der Schnellauswahl antippen.</div>
      {/if}
      <ul class="list-group mb-3">
        {#each rows as row, idx (idx)}
          <li class="list-group-item {idx === selectedRow ? 'list-group-item-success' : ''}">
            <div class="d-flex flex-wrap gap-2 align-items-center" role="presentation" onfocusin={() => (selectedRow = idx)} onclick={() => (selectedRow = idx)}>
              <input class="form-control flex-grow-1" style="min-width: 9rem; flex-basis: 10rem" bind:value={row.name} aria-label="Inhalt" />
              <input
                id="x-{idx}"
                class="form-control flex-grow-1"
                style="min-width: 8rem; flex-basis: 9rem"
                placeholder="Zusatz (optional)"
                bind:value={row.extra}
                aria-label="Zusatz" />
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
              <div class="d-flex flex-wrap gap-2 align-items-center w-100">
                <div class="input-group input-group-sm" style="width: 13.5rem" title="Abfüllung (leer = nicht drucken)">
                  <span class="input-group-text">Abgefüllt</span>
                  <input class="form-control" type="month" bind:value={row.filled} aria-label="Abgefüllt" />
                </div>
                <div class="input-group input-group-sm" style="width: auto" title="Mindesthaltbarkeit (leer = nicht drucken)">
                  <span class="input-group-text">MHD</span>
                  <input class="form-control" style="width: 9.5rem" type="month" bind:value={row.bestBefore} aria-label="MHD" />
                  {#each MHD_QUICK as [months, label] (months)}
                    <button class="btn btn-outline-secondary" title="MHD {label} ab Abfüllung" onclick={() => setBestBefore(row, months)}>{label}</button>
                  {/each}
                </div>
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
{:else if step === 2 && template}
  <PrintStep {template} {pages} {buildJob} {onSaved} />
{/if}

<style>
  .pic {
    height: 1.3em;
    width: 1.3em;
    object-fit: contain;
    margin-right: 0.3rem;
    vertical-align: -0.25em;
  }
</style>
