<script lang="ts">
  import { onMount } from "svelte";
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import AppModal from "$/components/basic/AppModal.svelte";
  import { appConfirm } from "$/stores/confirm";
  import { ExportedLabelTemplateSchema } from "$/types";
  import { Toasts } from "$/utils/toasts";
  import { auth } from "../core/auth.svelte";
  import { store } from "../core/datastore";
  import { blankLabel, renderThumbnail } from "../core/render";
  import { sampleVariables } from "../core/placeholders";
  import type { Pictogram } from "../core/pictograms";
  import { router } from "../core/router.svelte";
  import FoodIcon from "../components/FoodIcon.svelte";
  import { TEMPLATE_KINDS, templateKindLabel } from "../core/kinds";
  import type { TemplateKind, TemplateSummary } from "../core/types";
  const SIZES: [number, number][] = [[50, 30], [40, 30], [50, 40], [50, 50], [40, 20], [30, 15]];

  let templates = $state<TemplateSummary[]>([]);
  let showNew = $state(false);
  let newName = $state("");
  let newKind = $state<TemplateKind>("meat");
  let newW = $state(50);
  let newH = $state(30);
  let newDpmm = $state(8);
  let fileInput = $state<HTMLInputElement>()!;

  let generating = $state<Set<number>>(new Set());

  /** Templates nach Verwendungszweck gruppiert (leere Gruppen ausgeblendet) */
  const groups = $derived(
    TEMPLATE_KINDS.map((kind) => [kind, templates.filter((t) => t.kind === kind)] as const).filter(([, list]) => list.length),
  );

  /** fehlende Vorschaubilder erzeugen und speichern (einmalig, danach für alle Geräte vorhanden) */
  const generateMissingThumbnails = async () => {
    const missing = templates.filter((t) => !t.thumbnail);
    if (missing.length === 0) return;
    const [settings, pictograms] = await Promise.all([store.getSettings(), store.getAssets<Pictogram>("pictograms")]);
    for (const t of missing) {
      const vars = sampleVariables(settings.business_fields, pictograms, t.kind);
      generating = new Set([...generating, t.id]);
      try {
        const full = await store.getTemplate(t.id);
        const thumb = await renderThumbnail(full.label, vars);
        if (auth.isAdmin) await store.setTemplateThumbnail(t.id, thumb);
        templates = templates.map((x) => (x.id === t.id ? { ...x, thumbnail: thumb } : x));
      } catch (e) {
        console.warn("Vorschau für", t.name, "nicht erzeugt:", e);
      } finally {
        generating = new Set([...generating].filter((id) => id !== t.id));
      }
    }
  };

  const load = async () => {
    try {
      templates = await store.listTemplates();
      generateMissingThumbnails();
    } catch (e) {
      Toasts.error(e);
    }
  };

  const create = async () => {
    try {
      const label = blankLabel(newW, newH, newDpmm);
      const t = await store.createTemplate(newName.trim() || `Neues Template ${newW}×${newH}`, newKind, label);
      showNew = false;
      router.go(`/templates/${t.id}`);
    } catch (e) {
      Toasts.error(e);
    }
  };

  const duplicate = async (t: TemplateSummary) => {
    try {
      await store.duplicateTemplate(t.id);
      await load();
    } catch (e) {
      Toasts.error(e);
    }
  };

  const remove = async (t: TemplateSummary) => {
    const res = await appConfirm({
      title: `Template „${t.name}“ löschen?`,
      message: "Die Historie bleibt erhalten, kann aber nur mit einem anderen Template nachgedruckt werden.",
      buttons: ["yes", "no"],
    });
    if (res !== "yes") return;
    try {
      await store.deleteTemplate(t.id);
      await load();
    } catch (e) {
      Toasts.error(e);
    }
  };

  const restoreDefaults = async () => {
    const res = await appConfirm({
      title: "Standard-Templates wiederherstellen?",
      message: "Die mitgelieferten Templates (gleicher Name) werden auf den Auslieferungszustand zurückgesetzt. Eigene Templates bleiben unverändert.",
      buttons: ["yes", "no"],
    });
    if (res !== "yes") return;
    try {
      const r = await store.restoreDefaultTemplates();
      Toasts.message(`${r.restored} Standard-Templates wiederhergestellt`);
      await load();
    } catch (e) {
      Toasts.error(e);
    }
  };

  /** Export im niimblue-Format (in niimblue importierbar) */
  const exportTpl = async (t: TemplateSummary) => {
    try {
      const full = await store.getTemplate(t.id);
      const data = { ...full.label, title: full.name, thumbnailBase64: full.thumbnail ?? undefined };
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = `${full.name.replace(/[^\p{L}\p{N}_-]+/gu, "_")}.json`;
      a.click();
      URL.revokeObjectURL(a.href);
    } catch (e) {
      Toasts.error(e);
    }
  };

  const importFiles = async () => {
    for (const file of fileInput.files ?? []) {
      try {
        const raw = JSON.parse(await file.text());
        // niimblue exportiert einzelne Labels oder Listen gespeicherter Labels
        const list = Array.isArray(raw) ? raw : [raw];
        for (const item of list) {
          const label = ExportedLabelTemplateSchema.parse(item);
          const name = label.title || file.name.replace(/\.json$/i, "");
          await store.createTemplate(name, "any", label);
        }
        Toasts.message(`${file.name} importiert`);
      } catch (e) {
        Toasts.error(`${file.name}: ${e}`);
      }
    }
    fileInput.value = "";
    await load();
  };

  onMount(load);
</script>

<div class="d-flex flex-wrap align-items-center gap-2 mb-3">
  <h2 class="h4 mb-0 me-auto"><MdIcon icon="label" /> Templates</h2>
  {#if auth.isAdmin}
  <button class="btn btn-outline-secondary" onclick={restoreDefaults} title="Mitgelieferte Templates zurücksetzen"><MdIcon icon="restart_alt" /> Standard wiederherstellen</button>
  <button class="btn btn-outline-secondary" onclick={() => fileInput.click()}><MdIcon icon="upload_file" /> Importieren (niimblue JSON)</button>
  <button class="btn btn-success" onclick={() => (showNew = true)}><MdIcon icon="add" /> Neues Template</button>
  <input type="file" accept=".json,application/json" multiple class="d-none" bind:this={fileInput} onchange={importFiles} />
  {/if}
</div>
{#if !auth.isAdmin}<p class="small text-secondary">Templates gelten für alle und werden von Administratoren gepflegt.</p>{/if}

{#each groups as [kind, list] (kind)}
<section class="mb-4">
<h3 class="h5 d-flex align-items-center gap-2 mb-2">
  {#if kind === "any"}<MdIcon icon="label" />{:else}<FoodIcon {kind} />{/if}
  {templateKindLabel(kind)} <span class="badge rounded-pill text-bg-light border fw-normal">{list.length}</span>
</h3>
<div class="row g-3">
  {#each list as t (t.id)}
    <div class="col-sm-6 col-lg-4 col-xl-3">
      <div class="card h-100">
        <a class="thumb" href={auth.isAdmin ? `#/templates/${t.id}` : undefined}>
          {#if t.thumbnail}
            <img src={t.thumbnail} alt={t.name} />
          {:else if generating.has(t.id)}
            <span class="spinner-border spinner-border-sm text-secondary" role="status" aria-label="Vorschau wird erzeugt"></span>
          {:else}
            <span class="text-secondary small">keine Vorschau</span>
          {/if}
        </a>
        <div class="card-body py-2">
          <div class="fw-semibold">{t.name}</div>
          <div class="small text-secondary">
            {#if t.width_mm}{t.width_mm} × {t.height_mm} mm{/if}
            {#if t.dpi && t.dpi !== 203}· {t.dpi} dpi{/if}
          </div>
        </div>
        <div class="card-footer d-flex gap-1">
          {#if auth.isAdmin}
          <a class="btn btn-sm btn-primary me-auto" href="#/templates/{t.id}"><MdIcon icon="edit" /> Bearbeiten</a>
          <button class="btn btn-sm btn-outline-secondary" title="duplizieren" onclick={() => duplicate(t)}><MdIcon icon="content_copy" /></button>
          {/if}
          <button class="btn btn-sm btn-outline-secondary" title="exportieren" onclick={() => exportTpl(t)}><MdIcon icon="download" /></button>
          {#if auth.isAdmin}<button class="btn btn-sm btn-outline-danger" title="löschen" onclick={() => remove(t)}><MdIcon icon="delete" /></button>{/if}
        </div>
      </div>
    </div>
  {/each}
</div>
</section>
{/each}

<div class="alert alert-light mt-4 small">
  <b>Tipp:</b> Templates arbeiten mit Platzhaltern in geschweiften Klammern, z. B. <code>{"{tier}"}</code>,
  <code>{"{gewicht}"}</code>, <code>{"{datum}"}</code>. Die vollständige Liste steht im Editor und unter
  <a href="#/einstellungen">Einstellungen</a>. Labels aus <a href="https://niim.blue" target="_blank" rel="noreferrer">niim.blue</a>
  lassen sich als JSON importieren und umgekehrt.
</div>

{#if showNew}
  <AppModal title="Neues Template" onClose={() => (showNew = false)}>
    <div class="mb-3">
      <label class="form-label" for="tname">Name</label>
      <input id="tname" class="form-control" bind:value={newName} placeholder="z. B. Wildfleisch groß" />
    </div>
    <div class="mb-3">
      <label class="form-label" for="tkind">Verwendung</label>
      <select id="tkind" class="form-select" bind:value={newKind}>
        {#each TEMPLATE_KINDS as k (k)}
          <option value={k}>{k === "any" ? "Universell (alle)" : templateKindLabel(k)}</option>
        {/each}
      </select>
    </div>
    <div class="mb-2">Größe (mm)</div>
    <div class="d-flex flex-wrap gap-1 mb-2">
      {#each SIZES as [w, h] (`${w}x${h}`)}
        <button class="btn btn-sm {newW === w && newH === h ? 'btn-secondary' : 'btn-outline-secondary'}" onclick={() => { newW = w; newH = h; }}>{w}×{h}</button>
      {/each}
    </div>
    <div class="input-group mb-1">
      <input type="number" class="form-control" min="10" max="100" bind:value={newW} aria-label="Breite" />
      <span class="input-group-text">×</span>
      <input type="number" class="form-control" min="10" max="200" bind:value={newH} aria-label="Höhe" />
      <span class="input-group-text">mm</span>
    </div>
    <div class="input-group mt-2">
      <span class="input-group-text">Auflösung</span>
      <select class="form-select" bind:value={newDpmm}>
        <option value={8}>203 dpi (B1, B21, B3S …)</option>
        <option value={11.81}>300 dpi (B1 Pro …)</option>
      </select>
    </div>
    <div class="form-text">
      Max. 48 mm Breite. Beim Drucken wird automatisch auf die Auflösung des verbundenen Druckers umgerechnet –
      ein 203-dpi-Template druckt auch auf dem B1 Pro in der richtigen Größe.
    </div>
    {#snippet footer()}
      <button class="btn btn-secondary" onclick={() => (showNew = false)}>Abbrechen</button>
      <button class="btn btn-success" onclick={create}>Anlegen & bearbeiten</button>
    {/snippet}
  </AppModal>
{/if}

<style>
  .thumb {
    height: 8rem;
    display: flex;
    align-items: center;
    justify-content: center;
    background: var(--bs-tertiary-bg);
    border-bottom: 1px solid var(--bs-border-color);
  }
  .thumb img {
    max-width: 90%;
    max-height: 90%;
    background: #fff;
    box-shadow: 0 0 0 1px #ccc;
  }
</style>
