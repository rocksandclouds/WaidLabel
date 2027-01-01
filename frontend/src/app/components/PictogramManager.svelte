<script lang="ts">
  import { onMount } from "svelte";
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import { appConfirm } from "$/stores/confirm";
  import { Toasts } from "$/utils/toasts";
  import { auth } from "../core/auth.svelte";
  import { store } from "../core/datastore";
  import { matchPictograms, normalizeSvgDataUrl, pictogramKinds, pictogramsFor, type Pictogram, type PictogramSource } from "../core/pictograms";
  import PictogramSearch from "./PictogramSearch.svelte";
  import type { LabelKind } from "../core/types";

  /** Verwendung eines Piktogramms: Wild (Fleisch + Wurst) oder Haushalt */
  type Use = "wild" | "household";
  const USE_KINDS: Record<Use, LabelKind[] | undefined> = { wild: undefined, household: ["household"] };
  const useOf = (p: Pictogram): Use => (pictogramKinds(p).includes("household") ? "household" : "wild");

  let pictograms = $state<Pictogram[]>([]);
  const WILD_TEST = "30% Reh, 30% Wildschwein, 30% Schweinerückenspeck, Speisesalz, Gewürze";
  let testText = $state(WILD_TEST);
  let testUse = $state<Use>("wild");
  let filter = $state<Use | "">("");
  let fileInput: HTMLInputElement;
  let replaceIdx: number | null = null;
  let searchOpen = $state(false);
  let searchAnchor: HTMLDivElement;

  const openSearch = () => {
    searchOpen = true;
    searchAnchor.scrollIntoView({ behavior: "smooth" });
  };

  const matched = $derived(matchPictograms(testText, pictogramsFor(pictograms, testUse === "wild" ? "sausage" : "household")));

  const setUse = (p: Pictogram, use: Use) => {
    const kinds = USE_KINDS[use];
    if (kinds) p.kinds = kinds;
    else delete p.kinds;
    save();
  };

  const save = async () => {
    try {
      pictograms = await store.saveAssets<Pictogram>("pictograms", $state.snapshot(pictograms));
    } catch (e) {
      Toasts.error(e);
    }
  };

  const readFile = (file: File) =>
    new Promise<string>((resolve, reject) => {
      const r = new FileReader();
      r.onload = () => resolve(r.result as string);
      r.onerror = () => reject(r.error);
      r.readAsDataURL(file);
    });

  const pick = (idx: number | null) => {
    replaceIdx = idx;
    fileInput.click();
  };

  const onFiles = async () => {
    for (const file of fileInput.files ?? []) {
      if (file.size > 1024 * 1024) {
        Toasts.error(`${file.name}: max. 1 MB`);
        continue;
      }
      const data = normalizeSvgDataUrl(await readFile(file));
      if (replaceIdx !== null) {
        pictograms[replaceIdx].data = data;
      } else {
        const name = file.name.replace(/\.[^.]+$/, "");
        pictograms.push({ name, keywords: [name], data, ...(filter === "household" ? { kinds: ["household"] } : {}) });
      }
    }
    fileInput.value = "";
    await save();
  };

  const adopt = async (name: string, data: string, source: PictogramSource) => {
    pictograms.push({ name, keywords: [name], data, source, ...(filter === "household" ? { kinds: ["household"] } : {}) });
    await save();
  };

  const sourceText = (s: PictogramSource) => [s.site, s.author, s.license].filter(Boolean).join(" · ");

  const restoreDefaults = async () => {
    const res = await appConfirm({
      title: "Piktogramme: Standard wiederherstellen?",
      message: "Alle Piktogramme werden durch die mitgelieferten ersetzt. Eigene Piktogramme und Suchbegriffe gehen verloren.",
      buttons: ["yes", "no"],
    });
    if (res !== "yes") return;
    try {
      pictograms = await store.restorePictograms<Pictogram>();
      Toasts.message("Piktogramme wiederhergestellt");
    } catch (e) {
      Toasts.error(e);
    }
  };

  const remove = async (idx: number) => {
    const res = await appConfirm({ title: `Piktogramm „${pictograms[idx].name}“ löschen?`, buttons: ["yes", "no"] });
    if (res !== "yes") return;
    pictograms.splice(idx, 1);
    await save();
  };

  const setKeywords = (p: Pictogram, value: string) => {
    p.keywords = value.split(",").map((s) => s.trim()).filter(Boolean);
    save();
  };

  onMount(async () => {
    try {
      pictograms = await store.getAssets<Pictogram>("pictograms");
    } catch (e) {
      Toasts.error(e);
    }
  });
</script>

<p class="small text-secondary">
  Piktogramme werden beim Wildfleisch über die <b>Tierart</b>, bei der Bratwurst über die <b>Zutaten</b> und im
  Haushalt über den <b>Inhalt</b> gefunden – jeweils nur unter den Piktogrammen dieser Verwendung (je Zutat gewinnt der längste passende Suchbegriff – „Wildschwein“ schlägt „Schwein“). Am besten schwarze
  SVG- oder PNG-Grafiken mit transparentem Hintergrund verwenden.
</p>

<div class="card mb-3">
  <div class="card-body py-2">
    <label class="form-label small mb-1" for="pictest">Test: Text eingeben → erkannte Piktogramme</label>
    <div class="input-group input-group-sm mb-2">
      <select class="form-select" style="max-width: 9rem" bind:value={testUse} aria-label="Verwendung"
        onchange={() => (testText = testUse === "household" ? "Dinkelmehl, Haferflocken, Paprika edelsüß" : WILD_TEST)}>
        <option value="wild">Wild</option>
        <option value="household">Haushalt</option>
      </select>
      <input id="pictest" class="form-control" bind:value={testText} />
    </div>
    <div class="d-flex flex-wrap gap-3">
      {#each matched as p (p.name)}
        <div class="text-center small"><img class="wl-pic" src={p.data} alt="" style="height: 2.5rem" /><br />{p.name}</div>
      {:else}
        <span class="small fst-italic text-secondary">keine Treffer</span>
      {/each}
    </div>
  </div>
</div>

<div bind:this={searchAnchor}></div>
{#if searchOpen}
  <PictogramSearch onAdopt={adopt} onClose={() => (searchOpen = false)} />
{/if}

<div class="d-flex flex-wrap gap-2 align-items-center mb-2">
<div class="btn-group btn-group-sm">
  <button class="btn {filter === '' ? 'btn-secondary' : 'btn-outline-secondary'}" onclick={() => (filter = "")}>Alle</button>
  <button class="btn {filter === 'wild' ? 'btn-secondary' : 'btn-outline-secondary'}" onclick={() => (filter = "wild")}>Wild</button>
  <button class="btn {filter === 'household' ? 'btn-secondary' : 'btn-outline-secondary'}" onclick={() => (filter = "household")}>Haushalt</button>
</div>
{#if !searchOpen}
  <button class="btn btn-sm btn-outline-success ms-auto" onclick={openSearch}><MdIcon icon="travel_explore" /> Online suchen</button>
{/if}
</div>

<ul class="list-group mb-3">
  {#each pictograms as p, idx (idx)}
    {#if !filter || useOf(p) === filter}
    <li class="list-group-item d-flex flex-wrap gap-2 align-items-center">
      <button class="btn btn-outline-secondary p-1" title={p.source ? `Bild ersetzen\nQuelle: ${sourceText(p.source)}` : "Bild ersetzen"} onclick={() => pick(idx)}>
        <img class="wl-pic" src={p.data} alt={p.name} style="height: 2.75rem; width: 2.75rem; object-fit: contain" />
      </button>
      <input class="form-control form-control-sm" style="max-width: 12rem" bind:value={p.name} onchange={save} aria-label="Name" />
      <input
        class="form-control form-control-sm flex-grow-1"
        style="min-width: 12rem; flex-basis: 16rem"
        value={p.keywords.join(", ")}
        placeholder="Suchbegriffe, kommagetrennt"
        onchange={(e) => setKeywords(p, e.currentTarget.value)}
        aria-label="Suchbegriffe" />
      <select class="form-select form-select-sm" style="max-width: 9rem" value={useOf(p)} onchange={(e) => setUse(p, e.currentTarget.value as Use)} aria-label="Verwendung" title="Verwendung">
        <option value="wild">Wild</option>
        <option value="household">Haushalt</option>
      </select>
      <button class="btn btn-sm btn-outline-danger" title="löschen" onclick={() => remove(idx)}><MdIcon icon="delete" /></button>
    </li>
    {/if}
  {/each}
</ul>

<div class="d-flex flex-wrap gap-2">
  <button class="btn btn-success" onclick={() => pick(null)}><MdIcon icon="add" /> Piktogramm hochladen</button>
  <button class="btn btn-outline-success" onclick={openSearch}><MdIcon icon="travel_explore" /> Online suchen</button>
  {#if auth.isAdmin}<button class="btn btn-outline-secondary" onclick={restoreDefaults}><MdIcon icon="restart_alt" /> Standard wiederherstellen</button>{/if}
</div>
<input type="file" accept="image/svg+xml,image/png,image/webp" multiple class="d-none" bind:this={fileInput} onchange={onFiles} />

<p class="small text-secondary mt-3">
  Start-Piktogramme: <a href="https://game-icons.net" target="_blank" rel="noreferrer">game-icons.net</a>
  (Caro Asercion, Lorc, Delapouite, Skoll, Rihlsul), Lizenz CC BY 3.0. Online übernommene Piktogramme: Quelle und
  Lizenz im Tooltip des Bildes.
</p>
