<script lang="ts">
  import { onMount } from "svelte";
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import { Toasts } from "$/utils/toasts";
  import ChoiceGrid from "../components/ChoiceGrid.svelte";
  import FoodIcon from "../components/FoodIcon.svelte";
  import LabelImage from "../components/LabelImage.svelte";
  import PrintStep from "../components/PrintStep.svelte";
  import Stepper from "../components/Stepper.svelte";
  import TemplatePicker from "../components/TemplatePicker.svelte";
  import { store } from "../core/datastore";
  import {
    fillIngredients, sausagePages, sausagePictograms, sausageTitle, todayIso, toIngredientTemplate,
  } from "../core/placeholders";
  import { matchPictograms, type Pictogram } from "../core/pictograms";
  import { lastTemplate, router } from "../core/router.svelte";
  import type { BusinessField, MasterItem, PrintJob, SausageJobData, TemplateFull, TemplateSummary } from "../core/types";

  const STEPS = ["Template", "Sorte", "Zubereitung", "Angaben", "Drucken"];

  let step = $state(0);
  let reachable = $state(0);
  let loading = $state(true);
  let templates = $state<TemplateSummary[]>([]);
  let templateId = $state<number | null>(null);
  let template = $state<TemplateFull | null>(null);
  let types = $state<MasterItem[]>([]);
  let styles = $state<MasterItem[]>([]);
  let fields = $state<BusinessField[]>([]);
  let pictograms = $state<Pictogram[]>([]);
  let reprintOf = $state<number | null>(null);

  let sausageType = $state("");
  let sausageStyle = $state("");
  let title = $state("");
  let titleTouched = $state(false);
  let ingredients = $state("");
  let weight = $state("");
  let productionDate = $state(todayIso());
  let quantity = $state(10);

  const data = (): SausageJobData => ({
    sausage_type: sausageType,
    sausage_style: sausageStyle,
    title: title.trim() || sausageTitle(sausageType),
    ingredients: ingredients.trim(),
    weight: weight.trim(),
    quantity: Math.max(1, Math.round(quantity || 1)),
  });
  const pages = $derived(sausagePages(data(), productionDate, fields, pictograms));
  const matchedPics = $derived(sausagePictograms(data(), pictograms));
  const typeIcon = (name: string) => matchPictograms(name, pictograms)[0]?.data;

  const currentStyle = $derived(styles.find((st) => st.name === sausageStyle) ?? null);

  const goto = (idx: number) => {
    step = idx;
    reachable = Math.max(reachable, idx);
    window.scrollTo({ top: 0 });
  };

  const pickTemplate = async (id: number) => {
    try {
      template = await store.getTemplate(id);
      templateId = id;
      lastTemplate.set("sausage", id);
      goto(sausageType ? 3 : 1);
    } catch (e) {
      Toasts.error(e);
    }
  };

  /** Zutaten aus der Zubereitung übernehmen ({sorte} → gewählte Sorte) */
  const applyStyleIngredients = () => {
    ingredients = fillIngredients(currentStyle?.ingredients, sausageType);
  };

  const pickType = (t: string) => {
    sausageType = t;
    if (!titleTouched) title = sausageTitle(t);
    if (currentStyle) applyStyleIngredients();
    goto(2);
  };

  const pickStyle = (s: string) => {
    sausageStyle = s;
    applyStyleIngredients();
    goto(3);
  };

  /** geänderte Zutaten als Vorlage der Zubereitung speichern */
  const saveToStyle = async () => {
    const st = currentStyle;
    if (!st) return;
    try {
      const updated = await store.updateMaster("sausage_style", st.id, {
        name: st.name,
        active: st.active,
        group: st.group,
        ingredients: toIngredientTemplate(ingredients.trim(), sausageType),
      });
      styles = styles.map((x) => (x.id === updated.id ? updated : x));
      Toasts.message(`Zutaten für „${st.name}“ gespeichert`);
    } catch (e) {
      Toasts.error(e);
    }
  };

  const toPrint = () => {
    if (!sausageType.trim()) {
      Toasts.error("Bitte eine Sorte wählen");
      return;
    }
    goto(4);
  };

  const buildJob = () => {
    const d = data();
    return {
      kind: "sausage" as const,
      title: [d.title, d.sausage_style].filter(Boolean).join(" – "),
      template_id: templateId,
      production_date: productionDate,
      data: d,
      label_count: d.quantity,
      reprint_of: reprintOf,
    };
  };

  const onSaved = (job: PrintJob) => {
    reprintOf = job.id;
  };

  const loadFromHistory = async (id: number) => {
    const job = (await store.getHistory(id)) as PrintJob<SausageJobData>;
    if (job.kind !== "sausage") throw new Error("Eintrag ist kein Bratwurst-Auftrag");
    const d = job.data;
    sausageType = d.sausage_type;
    sausageStyle = d.sausage_style;
    title = d.title;
    titleTouched = true;
    ingredients = d.ingredients;
    weight = d.weight;
    quantity = d.quantity;
    productionDate = todayIso();
    reprintOf = job.id;
    if (job.template_id && templates.some((t) => t.id === job.template_id)) {
      template = await store.getTemplate(job.template_id);
      templateId = job.template_id;
      reachable = 4;
      step = 3;
    } else {
      Toasts.message("Template des Auftrags existiert nicht mehr – bitte neu wählen");
    }
  };

  onMount(async () => {
    try {
      [templates, types, styles] = await Promise.all([
        store.listTemplates("sausage"),
        store.listMaster("sausage_type"),
        store.listMaster("sausage_style"),
      ]);
      fields = (await store.getSettings()).business_fields;
      pictograms = await store.getAssets<Pictogram>("pictograms");
      const from = Number(router.query.get("from"));
      if (from) {
        await loadFromHistory(from);
      } else {
        const last = lastTemplate.get("sausage");
        if (last && templates.some((t) => t.id === last)) templateId = last;
      }
    } catch (e) {
      Toasts.error(e);
    } finally {
      loading = false;
    }
  });
</script>

<h2 class="h4 mb-3"><FoodIcon kind="sausage" /> Wildbratwurst-Labels {#if reprintOf}<span class="badge text-bg-secondary fs-6">Nachdruck</span>{/if}</h2>

<Stepper steps={STEPS} current={step} {reachable} onSelect={goto} />

{#if loading}
  <div class="spinner-border"></div>
{:else if step === 0}
  <p class="text-secondary">Welches Label-Template soll verwendet werden?</p>
  <TemplatePicker {templates} selected={templateId} onPick={pickTemplate} />
{:else if step === 1}
  <p class="text-secondary">Um welche Bratwurst handelt es sich?</p>
  <ChoiceGrid options={types.map((t) => t.name)} value={sausageType} onPick={pickType} freeTextLabel="Andere Sorte" iconFor={typeIcon} />
{:else if step === 2}
  <p class="text-secondary">Welche Zubereitungsart?</p>
  <ChoiceGrid
    options={styles.map((s) => s.name)}
    value={sausageStyle}
    onPick={pickStyle}
    freeTextLabel="Andere Zubereitung"
    allowEmpty="ohne Angabe" />
{:else if step === 3}
  <div class="row g-3">
    <div class="col-lg-5 order-lg-2">
      <div class="card sticky-lg-top" style="top: 4.5rem">
        <div class="card-body text-center">
          <LabelImage template={template?.label ?? null} variables={pages[0].variables} />
          <div class="small text-secondary mt-2">{template?.name}</div>
        </div>
      </div>
    </div>
    <div class="col-lg-7 order-lg-1">
      <div class="mb-3">
        <label class="form-label" for="title">Bezeichnung</label>
        <input id="title" class="form-control form-control-lg" bind:value={title} oninput={() => (titleTouched = true)} />
        <div class="form-text">Sorte: {sausageType}{sausageStyle ? ` · Zubereitung: ${sausageStyle}` : ""}</div>
      </div>

      <div class="mb-3">
        <div class="d-flex align-items-end gap-2 mb-1">
          <label class="form-label mb-0 me-auto" for="ingredients">Zutaten</label>
          {#if currentStyle}
            <button class="btn btn-sm btn-outline-secondary" title="Zutaten der Zubereitung erneut übernehmen" onclick={applyStyleIngredients}>
              <MdIcon icon="restart_alt" /> Vorlage
            </button>
            <button class="btn btn-sm btn-outline-success" disabled={!ingredients.trim()} onclick={saveToStyle}>
              <MdIcon icon="save" /> In Zubereitung speichern
            </button>
          {/if}
        </div>
        <textarea
          id="ingredients"
          class="form-control"
          rows="4"
          placeholder="z. B. 50% Reh, 25% Schweinerückenspeck, 10% Gouda, 5% Milch, Speisesalz, Gewürze, Phosphat"
          bind:value={ingredients}></textarea>
        <div class="form-text d-flex flex-wrap align-items-center gap-2 mt-2">
          Piktogramme:
          {#each matchedPics as p (p.name)}
            <span class="badge wl-badge-sausage d-inline-flex align-items-center gap-1">
              <img src={p.data} alt="" style="height: 1.3em" class="wl-pic" />{p.name}
            </span>
          {:else}
            <span class="fst-italic">keine erkannt (Suchbegriffe unter Stammdaten → Piktogramme)</span>
          {/each}
        </div>
      </div>

      <div class="row g-2 mb-3">
        <div class="col-sm-4">
          <label class="form-label" for="date">Produktionsdatum</label>
          <input id="date" type="date" class="form-control" bind:value={productionDate} />
        </div>
        <div class="col-sm-4">
          <label class="form-label" for="weight">Inhalt / Gewicht <span class="text-secondary">(optional)</span></label>
          <input id="weight" class="form-control" placeholder="z. B. 4 Stück · 400 g" bind:value={weight} />
        </div>
        <div class="col-sm-4">
          <label class="form-label" for="qty">Anzahl Labels</label>
          <div class="input-group">
            <button class="btn btn-outline-secondary" onclick={() => (quantity = Math.max(1, quantity - 1))}>−</button>
            <input id="qty" type="number" min="1" class="form-control text-center" bind:value={quantity} />
            <button class="btn btn-outline-secondary" onclick={() => quantity++}>+</button>
          </div>
        </div>
      </div>

      <button class="btn btn-primary btn-lg" onclick={toPrint}>Weiter zum Druck <MdIcon icon="arrow_forward" /></button>
    </div>
  </div>
{:else if step === 4 && template}
  <PrintStep {template} {pages} {buildJob} {onSaved} />
{/if}
