/**
 * Piktogramme online suchen und direkt übernehmen (im Browser, beide Dienste erlauben CORS):
 * game-icons.net und weitere freie, einfarbige Icon-Sets über die Iconify-API sowie
 * SVG-Grafiken von Wikimedia Commons.
 */
import { normalizeSvgDataUrl, type PictogramSource } from "./pictograms";

export type SearchSourceId = "game-icons" | "iconify" | "commons";

export const SEARCH_SOURCES: { id: SearchSourceId; label: string; hint: string }[] = [
  { id: "game-icons", label: "game-icons.net", hint: "Silhouetten (Tiere, Essen, Werkzeug), CC BY 3.0 – englische Begriffe: deer, boar, onion" },
  { id: "iconify", label: "Icon-Sets", hint: "Freie einfarbige Icon-Sets (Material, Tabler, Phosphor …) über Iconify – englische Begriffe" },
  { id: "commons", label: "Wikimedia Commons", hint: "Freie SVG-Grafiken, auch deutsche Begriffe – Lizenz je Bild beachten" },
];

export interface SearchHit {
  id: string;
  title: string;
  /** Vorschaubild-URL */
  preview: string;
  source: PictogramSource;
  /** Bild laden → Data-URL */
  load: () => Promise<string>;
}

const ICONIFY = "https://api.iconify.design";
const COMMONS = "https://commons.wikimedia.org/w/api.php";
const MAX_BYTES = 1024 * 1024;

interface IconifyCollection {
  name: string;
  author?: { name: string; url?: string };
  license?: { title: string; spdx?: string };
  palette?: boolean;
}

const toDataUrl = (svg: string): string => {
  const bytes = new TextEncoder().encode(svg);
  let bin = "";
  bytes.forEach((b) => (bin += String.fromCharCode(b)));
  return normalizeSvgDataUrl(`data:image/svg+xml;base64,${btoa(bin)}`);
};

const fetchSvg = async (url: string): Promise<string> => {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`Bild konnte nicht geladen werden (${res.status})`);
  const text = await res.text();
  if (text.length > MAX_BYTES) throw new Error("Bild ist größer als 1 MB");
  if (!/<svg\b/i.test(text)) throw new Error("Keine SVG-Grafik");
  return toDataUrl(text);
};

interface IconifyIcon {
  body: string;
  width?: number;
  height?: number;
  left?: number;
  top?: number;
}
interface IconifySet {
  icons: Record<string, IconifyIcon>;
  aliases?: Record<string, { parent: string }>;
  width?: number;
  height?: number;
}

/**
 * Icon-Daten eines Sets gebündelt laden (eine Anfrage statt je Icon – sonst drosselt die API)
 * und daraus schwarze SVGs mit fester Größe bauen.
 */
const loadIconifySet = async (prefix: string, names: string[]): Promise<Record<string, string>> => {
  const res = await fetch(`${ICONIFY}/${prefix}.json?icons=${names.map(encodeURIComponent).join(",")}`);
  if (!res.ok) throw new Error(`Iconify: ${res.status}`);
  const set: IconifySet = await res.json();
  const result: Record<string, string> = {};
  for (const name of names) {
    const icon = set.icons?.[name] ?? set.icons?.[set.aliases?.[name]?.parent ?? ""];
    if (!icon) continue;
    const w = icon.width ?? set.width ?? 16;
    const h = icon.height ?? set.height ?? 16;
    const body = icon.body.replace(/currentColor/g, "#000");
    result[name] = toDataUrl(
      `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="${icon.left ?? 0} ${icon.top ?? 0} ${w} ${h}">${body}</svg>`,
    );
  }
  return result;
};

const searchIconify = async (query: string, gameIconsOnly: boolean): Promise<SearchHit[]> => {
  const params = new URLSearchParams({ query, limit: "64" });
  if (gameIconsOnly) params.set("prefix", "game-icons");
  const res = await fetch(`${ICONIFY}/search?${params}`);
  if (!res.ok) throw new Error(`Iconify: ${res.status}`);
  const data: { icons: string[]; collections: Record<string, IconifyCollection> } = await res.json();
  const icons = data.icons.filter((icon) => !data.collections[icon.split(":")[0]]?.palette); // nur einfarbig (Thermodruck)

  const byPrefix = new Map<string, string[]>();
  for (const icon of icons) {
    const [prefix, name] = icon.split(":");
    byPrefix.set(prefix, [...(byPrefix.get(prefix) ?? []), name]);
  }
  const svgs = new Map<string, Record<string, string>>();
  await Promise.all([...byPrefix].map(async ([prefix, names]) => svgs.set(prefix, await loadIconifySet(prefix, names))));

  return icons.flatMap((icon) => {
    const [prefix, name] = icon.split(":");
    const svg = svgs.get(prefix)?.[name];
    if (!svg) return [];
    const c = data.collections[prefix];
    return [
      {
        id: icon,
        title: name.replace(/-/g, " "),
        preview: svg,
        source: {
          site: c?.name ?? prefix,
          author: c?.author?.name,
          license: c?.license?.spdx || c?.license?.title,
          url: prefix === "game-icons" ? `https://game-icons.net/` : c?.author?.url ?? `https://icon-sets.iconify.design/${prefix}/`,
        },
        load: async () => svg,
      },
    ];
  });
};

const stripHtml = (s: string | undefined) => (s ? new DOMParser().parseFromString(s, "text/html").body.textContent?.trim() : undefined);

interface CommonsPage {
  title: string;
  imageinfo?: {
    url: string;
    thumburl?: string;
    mime: string;
    size?: number;
    descriptionurl: string;
    extmetadata?: Record<string, { value: string }>;
  }[];
}

const searchCommons = async (query: string): Promise<SearchHit[]> => {
  const params = new URLSearchParams({
    action: "query",
    format: "json",
    origin: "*",
    generator: "search",
    gsrsearch: `${query} filetype:drawing`,
    gsrnamespace: "6",
    gsrlimit: "48",
    prop: "imageinfo",
    iiprop: "url|mime|size|extmetadata",
    iiextmetadatafilter: "LicenseShortName|Artist",
    iiurlwidth: "160",
  });
  const res = await fetch(`${COMMONS}?${params}`);
  if (!res.ok) throw new Error(`Wikimedia Commons: ${res.status}`);
  const data: { query?: { pages: Record<string, CommonsPage & { index: number }> } } = await res.json();
  return Object.values(data.query?.pages ?? {})
    .sort((a, b) => a.index - b.index)
    .flatMap((p) => {
      const info = p.imageinfo?.[0];
      if (!info || info.mime !== "image/svg+xml" || (info.size ?? 0) > MAX_BYTES) return [];
      const meta = info.extmetadata ?? {};
      return [
        {
          id: p.title,
          title: p.title.replace(/^File:/, "").replace(/\.svg$/i, "").replace(/_/g, " "),
          preview: info.thumburl ?? info.url,
          source: {
            site: "Wikimedia Commons",
            author: stripHtml(meta.Artist?.value),
            license: meta.LicenseShortName?.value,
            url: info.descriptionurl,
          },
          load: () => fetchSvg(info.url),
        },
      ];
    });
};

export const searchPictograms = (source: SearchSourceId, query: string): Promise<SearchHit[]> => {
  const q = query.trim();
  if (!q) return Promise.resolve([]);
  if (source === "commons") return searchCommons(q);
  return searchIconify(q, source === "game-icons");
};
