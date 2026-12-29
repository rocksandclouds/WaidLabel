<script lang="ts">
  import type { Snippet } from "svelte";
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
    /** ohne buildJob/save wird nur gedruckt (Ersatz-Etiketten) */
    buildJob?: () => PrintJobInput;
    /** statt nur in der Historie zu speichern, z. B. zusätzlich einbuchen */
    save?: () => Promise<PrintJob | null>;
    onSaved?: (job: PrintJob) => void;
    /** Grund, warum noch nicht gedruckt werden kann */
    blocked?: string;
    children?: Snippet;
    /** Zusatz unter jedem Vorschaubild */
    pageExtra?: Snippet<[number]>;
  }
  let { template, pages, buildJob, save, onSaved, blocked = "", children, pageExtra }: Props = $props();

  let dialog = $state<"none" | "preview" | "print">("none");
  let savedJob = $state<PrintJob | null>(null);
  /** Etiketten liegen evtl. vor, sind aber noch nicht gespeichert */
  let unsaved = $state<"print" | "save" | null>(null);
  let saving = $state(false);
  const total = $derived(countLabels(pages));
  const saves = $derived(!!(save || buildJob));

  const persist = async () => {
    if (!saves || saving) return;
    saving = true;
    try {
      savedJob = save ? await save() : await store.addHistory(buildJob!());
      unsaved = null;
      Toasts.message("Gespeichert");
      if (savedJob) onSaved?.(savedJob);
    } catch (e) {
      unsaved = "save";
      Toasts.error(`Gedruckt, aber nicht gespeichert: ${e}`);
    } finally {
      saving = false;
    }
  };

  const onPrinted = async (result: { ok: boolean; error?: string }) => {
    // Papierverbrauch aktualisieren (Anzeige in der Übersicht)
    $printerClient?.fetchRfidInfo().catch(() => undefined);
    if (result.ok) await persist();
    else if (saves) unsaved = "print";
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
  <button class="btn btn-success btn-lg" disabled={$connectionState !== "connected" || total === 0 || !!blocked || saving} onclick={() => (dialog = "print")}>
    <MdIcon icon="print" /> Drucken
  </button>
</div>

{#if $connectionState !== "connected"}
  <div class="alert alert-info py-2">
    <MdIcon icon="bluetooth" /> Drucker oben rechts verbinden, dann „Drucken“.
  </div>
{/if}

{#if blocked}
  <div class="alert alert-warning py-2"><MdIcon icon="warning" /> {blocked}</div>
{/if}

{@render children?.()}

{#if unsaved}
  <div class="alert alert-warning d-flex flex-wrap gap-2 align-items-center">
    <span class="me-auto">
      {unsaved === "print"
        ? "Der Druck wurde mit einem Fehler beendet und deshalb nicht gespeichert. Sind die Etiketten trotzdem vollständig?"
        : "Die Etiketten sind gedruckt, das Speichern hat aber nicht geklappt."}
    </span>
    <button class="btn btn-sm btn-success" disabled={saving || !!blocked} onclick={persist}><MdIcon icon="save" /> Jetzt speichern</button>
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
      {#if pageExtra}{@render pageExtra(idx)}{:else}<div class="small mt-1">× {page.quantity}</div>{/if}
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
