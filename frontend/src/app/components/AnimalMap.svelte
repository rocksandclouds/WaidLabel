<script lang="ts">
  /** Alle erlegten Stücke mit Position; Pin öffnet eine Kurzinfo mit Link zum Eintrag */
  import { onDestroy, onMount } from "svelte";
  import type * as Leaflet from "leaflet";
  import { Toasts } from "$/utils/toasts";
  import { store } from "../core/datastore";
  import { createMap, pinIcon, positionOf } from "../core/map";
  import { matchPictograms, pictogramsFor, type Pictogram } from "../core/pictograms";
  import { formatDate } from "../core/placeholders";
  import { animalTitle } from "../core/stock";
  import type { Animal } from "../core/types";

  interface Props {
    animals: Animal[];
    pictograms: Pictogram[];
    /** dieses Stück zuerst zeigen */
    focusId?: number | null;
    onOpen: (id: number) => void;
  }
  let { animals, pictograms, focusId = null, onOpen }: Props = $props();

  let el: HTMLDivElement;
  let L: typeof Leaflet | undefined;
  let map = $state.raw<Leaflet.Map>();
  let group: Leaflet.FeatureGroup | undefined;
  let destroyed = false;

  const located = $derived(animals.filter((a) => positionOf(a)));
  const missing = $derived(animals.length - located.length);

  onMount(async () => {
    try {
      const created = await createMap(el);
      if (destroyed) return void created.map.remove();
      L = created.L;
      map = created.map;
    } catch (e) {
      Toasts.error(e);
    }
  });
  onDestroy(() => {
    destroyed = true;
    map?.remove();
  });

  /** als DOM statt HTML-Text: Erleger, Ort usw. sind freie Eingaben */
  const popup = (a: Animal): HTMLElement => {
    const box = document.createElement("div");
    if (a.photos.length) {
      const img = document.createElement("img");
      img.src = store.photoUrl(a.photos[0], true);
      img.alt = "";
      img.className = "wl-photo-thumb d-block mb-1";
      box.append(img);
    }
    const title = document.createElement("strong");
    title.textContent = animalTitle(a);
    const info = document.createElement("div");
    info.textContent = [formatDate(a.harvested_on), a.place, a.hunter].filter(Boolean).join(" · ");
    const open = document.createElement("button");
    open.type = "button";
    open.className = "btn btn-sm btn-success mt-2";
    open.textContent = "In der Strecke zeigen";
    open.onclick = () => onOpen(a.id);
    box.append(title, info, open);
    return box;
  };

  $effect(() => {
    if (!map || !L) return;
    group?.remove();
    group = L.featureGroup().addTo(map);
    const pics = pictogramsFor(pictograms, "meat");
    let focus: Leaflet.Marker | undefined;
    for (const a of located) {
      const m = L.marker([a.lat!, a.lon!], { icon: pinIcon(L, matchPictograms(a.species, pics)[0]?.data), title: animalTitle(a), riseOnHover: true })
        .bindPopup(() => popup(a), { minWidth: 160 })
        .addTo(group);
      if (a.id === focusId) focus = m;
    }
    if (focus) {
      map.setView(focus.getLatLng(), 15, { animate: false });
      focus.openPopup();
    } else if (located.length) map.fitBounds(group.getBounds(), { padding: [50, 50], maxZoom: 15, animate: false });
  });
</script>

<div bind:this={el} class="wl-map overview"></div>
<div class="small text-secondary mt-2">
  {located.length} Stück auf der Karte{missing ? ` · ${missing} ohne Position (beim Bearbeiten auf der Karte setzen)` : ""}
</div>

<style>
  .overview {
    height: max(22rem, calc(100dvh - 21rem));
  }
</style>
