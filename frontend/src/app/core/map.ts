import type * as Leaflet from "leaflet";
import { store } from "./datastore";
import type { Animal, MapLayer } from "./types";

export interface Position {
  lat: number;
  lon: number;
}

/** Mitte Deutschlands, wenn noch keine Position bekannt ist */
const DEFAULT_CENTER: [number, number] = [51.1, 10.4];

/** auf 6 Nachkommastellen (ca. 10 cm) */
export const toPosition = (lat: number, lon: number): Position | null =>
  Number.isFinite(lat) && Number.isFinite(lon) && Math.abs(lat) <= 90 && Math.abs(lon) <= 180 && !(lat === 0 && lon === 0)
    ? { lat: Math.round(lat * 1e6) / 1e6, lon: Math.round(lon * 1e6) / 1e6 }
    : null;

export const positionOf = (a: Pick<Animal, "lat" | "lon">): Position | null =>
  a.lat !== null && a.lon !== null ? { lat: a.lat, lon: a.lon } : null;

interface LayerInfo {
  /** Name in der Karte */
  label: string;
  /** Erklärung in den Einstellungen */
  info: string;
  url: string;
  options: Leaflet.TileLayerOptions;
}

const OSM = '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>';

/** Kartenarten; welche davon angeboten werden, steht in den Einstellungen (`map_layers`) */
export const MAP_LAYERS: Record<MapLayer, LayerInfo> = {
  osm: {
    label: "Karte",
    info: "Straßen, Wege und Orte (OpenStreetMap)",
    url: "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
    options: { maxZoom: 19, attribution: OSM },
  },
  topo: {
    label: "Gelände",
    info: "Höhenlinien und Schummerung (OpenTopoMap)",
    url: "https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png",
    options: {
      maxZoom: 19, maxNativeZoom: 17,
      attribution: `${OSM}, SRTM | &copy; <a href="https://opentopomap.org">OpenTopoMap</a> (CC-BY-SA)`,
    },
  },
  // offene Daten (CC BY 4.0), Adresse laut WMTSCapabilities; außerhalb Bayerns nur weiße Kacheln
  bayern: {
    label: "Luftbild Bayern",
    info: "Luftbilder der Bayerischen Vermessungsverwaltung, nur in Bayern",
    url: "https://wmtsod{s}.bayernwolke.de/wmts/by_dop/smerc/{z}/{x}/{y}",
    options: {
      subdomains: "123456789", maxZoom: 20, maxNativeZoom: 19, bounds: [[47.2, 8.9], [50.6, 13.9]],
      attribution: 'Luftbild: <a href="https://www.geodaten.bayern.de">Bayerische Vermessungsverwaltung</a> (CC BY 4.0)',
    },
  },
  // ohne Schlüssel nutzbar, von Esri aber nicht zugesichert; Kachelpfad ist {z}/{y}/{x}
  esri: {
    label: "Luftbild",
    info: "Luft- und Satellitenbilder weltweit (Esri)",
    url: "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    options: { maxZoom: 19, maxNativeZoom: 18, attribution: "Luftbild: Esri, Vantor, Earthstar Geographics, GIS User Community" },
  },
};
export const MAP_LAYER_KEYS = Object.keys(MAP_LAYERS) as MapLayer[];

/** Karte anlegen (Leaflet wird erst hier geladen) mit den in den Einstellungen gewählten Kartenarten */
export const createMap = async (el: HTMLElement): Promise<{ L: typeof Leaflet; map: Leaflet.Map }> => {
  const [mod, keys] = await Promise.all([
    import("leaflet"),
    store.getSettings().then((s) => s.map_layers),
    import("leaflet/dist/leaflet.css"),
  ]);
  const L = (mod as unknown as { default?: typeof Leaflet }).default ?? mod;
  const layers = keys.map((key) => L.tileLayer(MAP_LAYERS[key].url, MAP_LAYERS[key].options));
  const map = L.map(el, { center: DEFAULT_CENTER, zoom: 6 });
  layers[0].addTo(map);
  if (layers.length > 1) {
    L.control.layers(Object.fromEntries(keys.map((key, i) => [MAP_LAYERS[key].label, layers[i]])), undefined, { collapsed: false }).addTo(map);
  }
  return { L, map };
};

/** Pin mit optionalem Piktogramm; die Spitze zeigt auf die Position */
export const pinIcon = (L: typeof Leaflet, picture?: string): Leaflet.DivIcon => {
  const el = document.createElement("div");
  el.className = "wl-pin";
  if (picture) {
    const img = document.createElement("img");
    img.src = picture;
    img.alt = "";
    el.append(img);
  }
  return L.divIcon({ html: el, className: "", iconSize: [38, 46], iconAnchor: [19, 46], popupAnchor: [0, -44] });
};
