<script lang="ts">
  import { onMount } from "svelte";
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import { appConfirm } from "$/stores/confirm";
  import { Toasts } from "$/utils/toasts";
  import { store } from "../core/datastore";
  import { matchPictograms, normalizeSvgDataUrl, type Pictogram } from "../core/pictograms";

  let pictograms = $state<Pictogram[]>([]);
  let testText = $state("30% Reh, 30% Wildschwein, 30% Schweinerückenspeck, Speisesalz, Gewürze");
  let fileInput: HTMLInputElement;
  let replaceIdx: number | null = null;

  const matched = $derived(matchPictograms(testText, pictograms));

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
        pictograms.push({ name, keywords: [name], data });
      }
    }
    fileInput.value = "";
    await save();
  };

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
  Piktogramme werden beim Wildfleisch über die <b>Tierart</b>, bei der Bratwurst über die <b>Zutaten</b> gefunden
  (je Zutat gewinnt der längste passende Suchbegriff – „Wildschwein“ schlägt „Schwein“). Am besten schwarze
  SVG- oder PNG-Grafiken mit transparentem Hintergrund verwenden.
</p>

<div class="card mb-3">
  <div class="card-body py-2">
    <label class="form-label small mb-1" for="pictest">Test: Text eingeben → erkannte Piktogramme</label>
    <input id="pictest" class="form-control form-control-sm mb-2" bind:value={testText} />
    <div class="d-flex flex-wrap gap-3">
      {#each matched as p (p.name)}
        <div class="text-center small"><img class="wl-pic" src={p.data} alt="" style="height: 2.5rem" /><br />{p.name}</div>
      {:else}
        <span class="small fst-italic text-secondary">keine Treffer</span>
      {/each}
    </div>
  </div>
</div>

<ul class="list-group mb-3">
  {#each pictograms as p, idx (idx)}
    <li class="list-group-item d-flex flex-wrap gap-2 align-items-center">
      <button class="btn btn-outline-secondary p-1" title="Bild ersetzen" onclick={() => pick(idx)}>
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
      <button class="btn btn-sm btn-outline-danger" title="löschen" onclick={() => remove(idx)}><MdIcon icon="delete" /></button>
    </li>
  {/each}
</ul>

<div class="d-flex flex-wrap gap-2">
  <button class="btn btn-success" onclick={() => pick(null)}><MdIcon icon="add" /> Piktogramm hochladen</button>
  <button class="btn btn-outline-secondary" onclick={restoreDefaults}><MdIcon icon="restart_alt" /> Standard wiederherstellen</button>
</div>
<input type="file" accept="image/svg+xml,image/png,image/webp" multiple class="d-none" bind:this={fileInput} onchange={onFiles} />

<p class="small text-secondary mt-3">
  Start-Piktogramme: <a href="https://game-icons.net" target="_blank" rel="noreferrer">game-icons.net</a>
  (Caro Asercion, Lorc, Delapouite, Skoll), Lizenz CC BY 3.0.
</p>
