<script lang="ts">
  import { onMount } from "svelte";
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import LabelDesigner from "$/components/LabelDesigner.svelte";
  import type { ExportedLabelTemplate } from "$/types";
  import { Toasts } from "$/utils/toasts";
  import { store } from "../core/datastore";
  import { PLACEHOLDERS, sampleVariables } from "../core/placeholders";
  import { renderThumbnail } from "../core/render";
  import type { Pictogram } from "../core/pictograms";
  import { TEMPLATE_KINDS, templateKindLabel } from "../core/kinds";
  import type { BusinessField, LabelKind, TemplateFull, TemplateKind } from "../core/types";

  interface Props {
    id: number;
  }
  let { id }: Props = $props();

  let tpl = $state<TemplateFull | null>(null);
  let fields = $state<BusinessField[]>([]);
  let pictograms = $state<Pictogram[]>([]);
  let name = $state("");
  let kind = $state<TemplateKind>("any");
  let error = $state("");

  const variables = $derived(
    [
      ...PLACEHOLDERS.filter((p) => kind === "any" || p.kinds.includes(kind as LabelKind)),
      ...fields.map((f) => ({ key: f.key, label: f.label || f.key })),
    ].map((p) => ({ key: p.key, label: p.label })),
  );

  const save = async (label: ExportedLabelTemplate) => {
    // eigene Vorschau mit Beispielwerten statt niimblues kleinem Bild mit Platzhaltern
    try {
      label = { ...label, thumbnailBase64: await renderThumbnail(label, sampleVariables(fields, pictograms, kind)) };
    } catch (e) {
      console.warn("Vorschau nicht erzeugt", e);
    }
    tpl = await store.updateTemplate(id, { name: name.trim() || tpl!.name, kind, label });
    Toasts.message("Template gespeichert");
  };

  const saveMeta = async () => {
    try {
      tpl = await store.updateTemplate(id, { name: name.trim() || tpl!.name, kind });
    } catch (e) {
      Toasts.error(e);
    }
  };

  onMount(async () => {
    try {
      tpl = await store.getTemplate(id);
      name = tpl.name;
      kind = tpl.kind;
      fields = (await store.getSettings()).business_fields;
      pictograms = await store.getAssets<Pictogram>("pictograms");
    } catch (e) {
      error = String(e);
    }
  });
</script>

<div class="d-flex flex-wrap align-items-center gap-2 mb-3">
  <a class="btn btn-outline-secondary" href="#/templates"><MdIcon icon="arrow_back" /> Templates</a>
  {#if tpl}
    <input class="form-control w-auto flex-grow-1" bind:value={name} onchange={saveMeta} aria-label="Name" />
    <select class="form-select w-auto" bind:value={kind} onchange={saveMeta} aria-label="Verwendung">
      {#each TEMPLATE_KINDS as k (k)}
        <option value={k}>{templateKindLabel(k)}</option>
      {/each}
    </select>
  {/if}
</div>

{#if error}
  <div class="alert alert-danger">{error}</div>
{:else if tpl}
  <LabelDesigner
    initialLabel={tpl.label}
    onSave={save}
    previewVariables={sampleVariables(fields, pictograms, kind)}
    extraVariables={variables} />

  <details class="mt-4">
    <summary>Platzhalter für dieses Template</summary>
    <p class="small text-secondary mt-2 mb-1">
      Text-Objekt auswählen → Menü <MdIcon icon="data_object" /> → Platzhalter einfügen, oder direkt in den Text schreiben.
      <code>{"{dt|DD.MM.YYYY}"}</code> ist das aktuelle Datum beim Druck.
      <code>{"{piktogramme|9mm}"}</code> als eigenes Textfeld: wird durch die passenden Piktogramme ersetzt
      (Höhe 9 mm bzw. <code>{"{piktogramme|60}"}</code> = 60 px; Breite/Ausrichtung des Textfelds bestimmen die Reihe).
    </p>
    <div class="table-responsive">
      <table class="table table-sm small">
        <tbody>
          {#each variables as v (v.key)}
            <tr><td><code>{`{${v.key}}`}</code></td><td>{v.label}</td></tr>
          {/each}
        </tbody>
      </table>
    </div>
  </details>
{:else}
  <div class="spinner-border"></div>
{/if}
