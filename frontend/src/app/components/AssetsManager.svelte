<script lang="ts">
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import { BUNDLED_FONTS } from "$/defaults";
  import { userFonts, userIcons } from "$/stores/app";
  import { appConfirm } from "$/stores/confirm";
  import { FileUtils } from "$/utils/file_utils";
  import { Toasts } from "$/utils/toasts";

  const SAMPLE = "WAIDFLEISCH · Rehkeule 1,24 kg";
  let fontInput: HTMLInputElement;
  let logoInput: HTMLInputElement;

  const svgSrc = (data: string) => `data:image/svg+xml;base64,${FileUtils.base64str(data)}`;
  const fileBase = (name: string) => name.replace(/\.[^.]+$/, "");

  /** Schriften: TTF/OTF/WOFF/WOFF2, gzip-komprimiert wie bei niimblue (wird mit dem Server synchronisiert) */
  const addFonts = async () => {
    for (const file of fontInput.files ?? []) {
      const family = fileBase(file.name);
      if ($userFonts.some((f) => f.family === family) || BUNDLED_FONTS.includes(family)) {
        Toasts.error(`Schrift „${family}“ ist schon vorhanden`);
        continue;
      }
      try {
        const ext = (file.name.split(".").pop() ?? "ttf").toLowerCase();
        const compressed = await FileUtils.compressData(await file.arrayBuffer());
        const b64 = await FileUtils.base64buf(compressed);
        userFonts.update((prev) => [...prev, { family, mimeType: `font/${ext}`, gzippedDataB64: b64 }]);
        Toasts.message(`Schrift „${family}“ hinzugefügt`);
      } catch (e) {
        Toasts.error(e);
      }
    }
    fontInput.value = "";
  };

  /** Logos/Icons: SVG direkt, PNG/JPEG als Bild in ein SVG verpackt (niimblue fügt SVG als Vektorgrafik ein) */
  const addLogos = async () => {
    for (const file of logoInput.files ?? []) {
      try {
        let data: string;
        if (file.type === "image/svg+xml" || file.name.toLowerCase().endsWith(".svg")) {
          data = await file.text();
        } else {
          const url = await FileUtils.blobToDataUrl(file);
          const img = new Image();
          img.src = url;
          await img.decode();
          data = `<svg xmlns="http://www.w3.org/2000/svg" width="${img.width}" height="${img.height}" viewBox="0 0 ${img.width} ${img.height}"><image href="${url}" width="${img.width}" height="${img.height}"/></svg>`;
        }
        let name = fileBase(file.name);
        while ($userIcons.some((i) => i.name === name)) name += " (2)";
        userIcons.update((prev) => [...prev, { name, data }]);
      } catch (e) {
        Toasts.error(`${file.name}: ${e}`);
      }
    }
    logoInput.value = "";
  };

  const removeFont = async (family: string) => {
    if ((await appConfirm({ title: `Schrift „${family}“ löschen?`, buttons: ["yes", "no"] })) !== "yes") return;
    userFonts.update((prev) => prev.filter((f) => f.family !== family));
  };

  const removeLogo = async (name: string) => {
    if ((await appConfirm({ title: `„${name}“ löschen?`, buttons: ["yes", "no"] })) !== "yes") return;
    userIcons.update((prev) => prev.filter((i) => i.name !== name));
  };
</script>

<h3 class="h6">Schriftarten</h3>
<ul class="list-group mb-2">
  {#each BUNDLED_FONTS as family (family)}
    <li class="list-group-item d-flex align-items-center gap-3">
      <div class="me-auto" style="min-width: 0">
        <div class="small text-secondary">{family.replace(" Variable", "")} · mitgeliefert</div>
        <div class="fs-5 text-truncate" style:font-family="'{family}'">{SAMPLE}</div>
      </div>
    </li>
  {/each}
  {#each $userFonts as font (font.family)}
    <li class="list-group-item d-flex align-items-center gap-3">
      <div class="me-auto" style="min-width: 0">
        <div class="small text-secondary">{font.family} · eigene</div>
        <div class="fs-5 text-truncate" style:font-family="'{font.family}'">{SAMPLE}</div>
      </div>
      <button class="btn btn-sm btn-outline-danger" title="löschen" onclick={() => removeFont(font.family)}><MdIcon icon="delete" /></button>
    </li>
  {/each}
</ul>
<button class="btn btn-sm btn-outline-secondary mb-4" onclick={() => fontInput.click()}><MdIcon icon="font_download" /> Schrift hochladen (TTF, OTF, WOFF2)</button>
<input type="file" class="d-none" accept=".ttf,.otf,.woff,.woff2" multiple bind:this={fontInput} onchange={addFonts} />

<h3 class="h6">Logos & Icons</h3>
<p class="small text-secondary mb-2">Im Template-Editor über <MdIcon icon="emoji_emotions" /> einfügen. SVG wird als Vektorgrafik eingefügt.</p>
<div class="wl-logos mb-2">
  {#each $userIcons as icon (icon.name)}
    <div class="card">
      <div class="thumb"><img src={svgSrc(icon.data)} alt={icon.name} /></div>
      <div class="card-body p-2 d-flex align-items-center gap-1">
        <span class="small text-truncate me-auto" title={icon.name}>{icon.name}</span>
        <button class="btn btn-sm btn-outline-danger" title="löschen" onclick={() => removeLogo(icon.name)}><MdIcon icon="delete" /></button>
      </div>
    </div>
  {:else}
    <div class="small text-secondary fst-italic">Noch keine Logos.</div>
  {/each}
</div>
<button class="btn btn-sm btn-outline-secondary" onclick={() => logoInput.click()}><MdIcon icon="add_photo_alternate" /> Logo hochladen (SVG, PNG)</button>
<input type="file" class="d-none" accept="image/svg+xml,image/png,image/jpeg" multiple bind:this={logoInput} onchange={addLogos} />

<style>
  .wl-logos {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(11rem, 1fr));
    gap: 0.75rem;
  }
  .thumb {
    height: 5rem;
    display: flex;
    align-items: center;
    justify-content: center;
    background: #fff;
    border-bottom: 1px solid var(--bs-border-color);
    border-radius: var(--bs-border-radius) var(--bs-border-radius) 0 0;
  }
  .thumb img {
    max-width: 90%;
    max-height: 80%;
  }
</style>
