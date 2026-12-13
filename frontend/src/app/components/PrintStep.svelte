<script lang="ts">
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import PrintPreview from "$/components/dialogs/PrintPreview.svelte";
  import { connectionState, printerClient } from "$/stores/app";
  import type { PrintPage } from "$/types";
  import { Toasts } from "$/utils/toasts";
  import { store } from "../core/datastore";
  import { countLabels } from "../core/placeholders";
  import type { PrintJob, PrintJobInput, TemplateFull } from "../core/types";
  import LabelImage from "./LabelImage.svelte";

  interface Props {
    template: TemplateFull;
    pages: PrintPage[];
    buildJob: () => PrintJobInput;
    onSaved?: (job: PrintJob) => void;
  }
  let { template, pages, buildJob, onSaved }: Props = $props();

  let dialog = $state<"none" | "preview" | "print">("none");
  let savedJob = $state<PrintJob | null>(null);
  const total = $derived(countLabels(pages));

  const onPrinted = async (result: { ok: boolean; error?: string }) => {
    // Papierverbrauch aktualisieren (Anzeige in der Übersicht)
    $printerClient?.fetchRfidInfo().catch(() => undefined);
    if (!result.ok) return;
    try {
      savedJob = await store.addHistory(buildJob());
      Toasts.message(`${total} Label(s) gedruckt und in der Historie gespeichert`);
      onSaved?.(savedJob);
    } catch (e) {
      Toasts.error(`Gedruckt, aber Historie nicht gespeichert: ${e}`);
    }
  };
</script>

<div class="d-flex flex-wrap align-items-center gap-2 mb-3">
  <div class="me-auto">
    <span class="fs-5 fw-semibold">{total} Label{total === 1 ? "" : "s"}</span>
    <span class="text-secondary">· {pages.length} verschiedene · Template „{template.name}“</span>
  </div>
  <button class="btn btn-outline-secondary" onclick={() => (dialog = "preview")}>
    <MdIcon icon="tune" /> Vorschau & Druckeinstellungen
  </button>
  <button class="btn btn-success btn-lg" disabled={$connectionState !== "connected" || total === 0} onclick={() => (dialog = "print")}>
    <MdIcon icon="print" /> Drucken
  </button>
</div>

{#if $connectionState !== "connected"}
  <div class="alert alert-info py-2">
    <MdIcon icon="bluetooth" /> Drucker oben rechts verbinden, dann „Drucken“.
  </div>
{/if}

{#if savedJob}
  <div class="alert alert-success d-flex flex-wrap gap-2 align-items-center">
    <span class="me-auto"><MdIcon icon="check_circle" /> Gedruckt und gespeichert (Historie #{savedJob.id}).</span>
    <a class="btn btn-sm btn-outline-success" href="#/">Fertig</a>
    <a class="btn btn-sm btn-outline-success" href="#/historie">Zur Historie</a>
  </div>
{/if}

<div class="wl-preview-grid">
  {#each pages as page, idx (idx)}
    <div class="text-center">
      <LabelImage template={template.label} variables={page.variables} maxHeight="9rem" />
      <div class="small mt-1">× {page.quantity}</div>
    </div>
  {/each}
</div>

{#if dialog !== "none"}
  <PrintPreview
    labelProps={template.label.label}
    canvasCallback={() => template.label.canvas}
    csvData=""
    csvEnabled={false}
    {pages}
    printNow={dialog === "print"}
    {onPrinted}
    onClose={() => (dialog = "none")} />
{/if}

<style>
  .wl-preview-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(12rem, 1fr));
    gap: 1rem;
  }
</style>
