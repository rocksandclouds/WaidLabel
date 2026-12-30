<script lang="ts">
  import { onMount } from "svelte";
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import StockSettings from "../components/StockSettings.svelte";
  import DataSettings from "../components/DataSettings.svelte";
  import MapSettings from "../components/MapSettings.svelte";
  import AssetsManager from "../components/AssetsManager.svelte";
  import { Toasts } from "$/utils/toasts";
  import { store } from "../core/datastore";
  import { KINDS } from "../core/kinds";
  import { PLACEHOLDERS } from "../core/placeholders";
  import type { BusinessField } from "../core/types";

  let fields = $state<BusinessField[]>([]);
  let dirty = $state(false);

  onMount(async () => {
    try {
      fields = (await store.getSettings()).business_fields;
    } catch (e) {
      Toasts.error(e);
    }
  });

  const save = async () => {
    try {
      fields = (await store.saveSettings({ business_fields: fields })).business_fields;
      dirty = false;
      Toasts.message("Gespeichert");
    } catch (e) {
      Toasts.error(e);
    }
  };

  const addField = () => {
    fields.push({ key: `feld${fields.length + 1}`, label: "", value: "" });
    dirty = true;
  };
</script>

<h2 class="h4 mb-3"><MdIcon icon="settings" /> Einstellungen</h2>

<div class="card mb-4">
  <div class="card-header fw-semibold">Schriftarten & Logos</div>
  <div class="card-body">
    <p class="small text-secondary">Werden zentral auf dem Server gespeichert und stehen auf allen Geräten zur Verfügung.</p>
    <AssetsManager />
  </div>
</div>

<StockSettings />

<MapSettings />

<div class="card mb-4">
  <div class="card-header fw-semibold">Individuelle Platzhalter</div>
  <div class="card-body">
    <p class="small text-secondary">
      Eigene Platzhalter mit festem Wert, z. B. Betrieb, Adresse oder Lagerhinweis. Im Template als
      <code>{"{platzhalter}"}</code> verwenden – geändert wird der Wert dann nur noch hier.
    </p>
    {#each fields as f, idx (idx)}
      <div class="row g-2 mb-2 align-items-center">
        <div class="col-md-3">
          <div class="input-group input-group-sm">
            <span class="input-group-text">{"{"}</span>
            <input class="form-control" bind:value={f.key} oninput={() => (dirty = true)} aria-label="Platzhalter" />
            <span class="input-group-text">{"}"}</span>
          </div>
        </div>
        <div class="col-md-3"><input class="form-control form-control-sm" placeholder="Bezeichnung" bind:value={f.label} oninput={() => (dirty = true)} /></div>
        <div class="col-md-5"><input class="form-control form-control-sm" placeholder="Wert" bind:value={f.value} oninput={() => (dirty = true)} /></div>
        <div class="col-md-1 text-end">
          <button class="btn btn-sm btn-outline-danger" onclick={() => { fields.splice(idx, 1); dirty = true; }}><MdIcon icon="delete" /></button>
        </div>
      </div>
    {/each}
    <div class="d-flex gap-2 mt-3">
      <button class="btn btn-outline-secondary btn-sm" onclick={addField}><MdIcon icon="add" /> Feld</button>
      <button class="btn btn-success btn-sm" disabled={!dirty} onclick={save}><MdIcon icon="save" /> Speichern</button>
    </div>
  </div>
</div>

<div class="card mb-4">
  <div class="card-header fw-semibold">Platzhalter</div>
  <div class="card-body">
    <div class="table-responsive">
      <table class="table table-sm small mb-0">
        <thead><tr><th>Platzhalter</th><th>Bedeutung</th><th>Verwendung</th><th>Beispiel</th></tr></thead>
        <tbody>
          {#each PLACEHOLDERS as p (p.key)}
            <tr>
              <td><code>{`{${p.key}}`}</code></td>
              <td>{p.label}</td>
              <td>{p.kinds.map((k) => KINDS[k].short).join(", ")}</td>
              <td class="text-secondary">{p.example}</td>
            </tr>
          {/each}
          <tr><td><code>{"{dt|DD.MM.YYYY}"}</code></td><td>Druckdatum (niimblue)</td><td>alle</td><td class="text-secondary">12.12.2026</td></tr>
        </tbody>
      </table>
    </div>
  </div>
</div>

<DataSettings />

<div class="small text-secondary">
  WaidLabel basiert auf <a href="https://github.com/MultiMote/niimblue" target="_blank" rel="noreferrer">niimblue</a>
  und <a href="https://github.com/MultiMote/niimbluelib" target="_blank" rel="noreferrer">niimbluelib</a> von MultiMote (MIT-Lizenz).
  Piktogramme und Menü-Icons: <a href="https://game-icons.net" target="_blank" rel="noreferrer">game-icons.net</a> (CC BY 3.0).
  Schrift: Josefin Sans (SIL Open Font License).
</div>

