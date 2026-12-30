<script lang="ts">
  /** Erlegeort auf der Karte: tippen setzt den Pin, ziehen verschiebt ihn */
  import { onDestroy, onMount } from "svelte";
  import type * as Leaflet from "leaflet";
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import { Toasts } from "$/utils/toasts";
  import { createMap, pinIcon, toPosition, type Position } from "../core/map";

  interface Props {
    value: Position | null;
    /** Kartenausschnitt, solange kein Pin gesetzt ist (z. B. letzter Erlegeort) */
    near?: Position | null;
    onChange: (p: Position | null) => void;
  }
  let { value, near = null, onChange }: Props = $props();

  let el: HTMLDivElement;
  let L: typeof Leaflet | undefined;
  let map = $state.raw<Leaflet.Map>();
  let marker: Leaflet.Marker | undefined;
  let destroyed = false;
  let locating = $state(false);

  const pick = (ll: Leaflet.LatLng) => {
    const { lat, lng } = ll.wrap();
    onChange(toPosition(lat, lng));
  };

  onMount(async () => {
    try {
      const created = await createMap(el);
      if (destroyed) return void created.map.remove();
      L = created.L;
      if (!value && near) created.map.setView([near.lat, near.lon], 13);
      created.map.on("click", (e) => pick(e.latlng));
      map = created.map;
    } catch (e) {
      Toasts.error(e);
    }
  });
  onDestroy(() => {
    destroyed = true;
    map?.remove();
  });

  // Pin folgt dem Wert (Foto, Standort, Tippen); Ausschnitt nur ändern, wenn er sonst nicht zu sehen wäre
  $effect(() => {
    if (!map || !L) return;
    if (!value) {
      marker?.remove();
      marker = undefined;
      return;
    }
    const ll = L.latLng(value.lat, value.lon);
    if (!marker) {
      marker = L.marker(ll, { draggable: true, icon: pinIcon(L), autoPan: true, title: "Erlegeort – zum Verschieben ziehen" }).addTo(map);
      marker.on("dragend", () => marker && pick(marker.getLatLng()));
    } else marker.setLatLng(ll);
    if (map.getZoom() < 11 || !map.getBounds().contains(ll)) map.setView(ll, Math.max(map.getZoom(), 15));
  });

  const locate = () => {
    locating = true;
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        locating = false;
        onChange(toPosition(coords.latitude, coords.longitude));
      },
      () => {
        locating = false;
        Toasts.error("Standort nicht verfügbar – ist die Ortungsfreigabe für den Browser an?");
      },
      { enableHighAccuracy: true, timeout: 15_000 },
    );
  };
</script>

<div bind:this={el} class="wl-map picker"></div>
<div class="d-flex flex-wrap align-items-center gap-2 mt-2">
  <span class="small text-secondary me-auto">
    {value ? "Pin ziehen oder auf die Karte tippen, um ihn zu verschieben." : "Auf die Karte tippen, um den Erlegeort zu setzen."}
  </span>
  {#if window.isSecureContext && navigator.geolocation}
    <button type="button" class="btn btn-sm btn-outline-secondary" disabled={locating} onclick={locate}><MdIcon icon="my_location" /> Mein Standort</button>
  {/if}
  {#if value}
    <button type="button" class="btn btn-sm btn-outline-secondary" onclick={() => onChange(null)}><MdIcon icon="location_off" /> Pin entfernen</button>
  {/if}
</div>

<style>
  .picker {
    height: 19rem;
  }
</style>
