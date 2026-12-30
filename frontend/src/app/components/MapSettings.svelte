<script lang="ts">
  /** Welche Karten die Strecke anbietet und welche zuerst erscheint */
  import { onMount } from "svelte";
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import SettingsSection from "./SettingsSection.svelte";
  import { Toasts } from "$/utils/toasts";
  import { store } from "../core/datastore";
  import { MAP_LAYER_KEYS, MAP_LAYERS } from "../core/map";
  import type { MapLayer } from "../core/types";

  let chosen = $state<MapLayer[]>([]);
  let first = $state<MapLayer | null>(null);
  let dirty = $state(false);

  const apply = (layers: MapLayer[]) => {
    chosen = layers;
    first = layers[0];
    dirty = false;
  };

  onMount(async () => {
    try {
      apply((await store.getSettings()).map_layers);
    } catch (e) {
      Toasts.error(e);
    }
  });

  const toggle = (key: MapLayer) => {
    chosen = chosen.includes(key) ? chosen.filter((k) => k !== key) : MAP_LAYER_KEYS.filter((k) => k === key || chosen.includes(k));
    if (!first || !chosen.includes(first)) first = chosen[0] ?? null;
    dirty = true;
  };

  const save = async (e: Event) => {
    e.preventDefault();
    if (!first) return;
    try {
      const rest = MAP_LAYER_KEYS.filter((k) => k !== first && chosen.includes(k));
      apply((await store.saveSettings({ map_layers: [first, ...rest] })).map_layers);
      Toasts.message("Gespeichert");
    } catch (err) {
      Toasts.error(err);
    }
  };
</script>

<form onsubmit={save}>
  <SettingsSection id="maps" title="Karten in der Strecke">
    <p class="small text-secondary">
      Gewählte Karten stehen auf allen Geräten zur Auswahl, die Startkarte erscheint zuerst. Der jeweilige Anbieter sieht den Kartenausschnitt, den du öffnest.
    </p>
    {#each MAP_LAYER_KEYS as key (key)}
      <div class="d-flex align-items-center gap-3 py-2 border-bottom">
        <div class="form-check flex-grow-1 mb-0">
          <input class="form-check-input" type="checkbox" id="map-{key}" checked={chosen.includes(key)} onchange={() => toggle(key)} />
          <label class="form-check-label" for="map-{key}">
            {MAP_LAYERS[key].label}<span class="d-block small text-secondary">{MAP_LAYERS[key].info}</span>
          </label>
        </div>
        <div class="form-check mb-0 flex-shrink-0">
          <input class="form-check-input" type="radio" name="map-first" id="map-first-{key}" value={key} disabled={!chosen.includes(key)} bind:group={first} onchange={() => (dirty = true)} />
          <label class="form-check-label" for="map-first-{key}">Startkarte</label>
        </div>
      </div>
    {/each}
    {#if !chosen.length}<div class="small text-danger mt-2">Mindestens eine Karte auswählen.</div>{/if}
    <button class="btn btn-success btn-sm mt-3" disabled={!dirty || !first}><MdIcon icon="save" /> Speichern</button>
  </SettingsSection>
</form>
