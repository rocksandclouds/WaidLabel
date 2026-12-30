import type * as Leaflet from "leaflet";
import type { Animal } from "./types";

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

const LAYER_KEY = "waidlabel.mapLayer";

/** Karte anlegen (Leaflet wird erst hier geladen); gewählte Kartenart merkt sich das Gerät */
export const createMap = async (el: HTMLElement): Promise<{ L: typeof Leaflet; map: Leaflet.Map }> => {
  const [mod] = await Promise.all([import("leaflet"), import("leaflet/dist/leaflet.css")]);
  const L = (mod as unknown as { default?: typeof Leaflet }).default ?? mod;
  const osm = '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>';
  const layers: Record<string, Leaflet.TileLayer> = {
    Karte: L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, attribution: osm }),
    Gelände: L.tileLayer("https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png", {
      maxZoom: 19, maxNativeZoom: 17,
      attribution: `${osm}, SRTM | &copy; <a href="https://opentopomap.org">OpenTopoMap</a> (CC-BY-SA)`,
    }),
    // offene Daten (CC BY 4.0), Adresse laut WMTSCapabilities; außerhalb Bayerns nur weiße Kacheln
    "Luftbild Bayern": L.tileLayer("https://wmtsod{s}.bayernwolke.de/wmts/by_dop/smerc/{z}/{x}/{y}", {
      subdomains: "123456789", maxZoom: 20, maxNativeZoom: 19, bounds: [[47.2, 8.9], [50.6, 13.9]],
      attribution: 'Luftbild: <a href="https://www.geodaten.bayern.de">Bayerische Vermessungsverwaltung</a> (CC BY 4.0)',
    }),
    // ohne Schlüssel nutzbar, von Esri aber nicht zugesichert; Kachelpfad ist {z}/{y}/{x}
    Luftbild: L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", {
      maxZoom: 19, maxNativeZoom: 18,
      attribution: "Luftbild: Esri, Vantor, Earthstar Geographics, GIS User Community",
    }),
  };
  let saved = "";
  try {
    saved = localStorage.getItem(LAYER_KEY) ?? "";
  } catch {
    /* ignorieren */
  }
  const map = L.map(el, { center: DEFAULT_CENTER, zoom: 6 });
  (layers[saved] ?? layers.Karte).addTo(map);
  L.control.layers(layers, undefined, { collapsed: false }).addTo(map);
  map.on("baselayerchange", (e) => {
    try {
      localStorage.setItem(LAYER_KEY, e.name);
    } catch {
      /* ignorieren */
    }
  });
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
