<script lang="ts">
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import { Toasts } from "$/utils/toasts";

  let { codes, onDone }: { codes: string[]; onDone: () => void } = $props();
  let saved = $state(false);
  const uid = $props.id();

  const download = () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([`WaidLabel Wiederherstellungscodes (${location.host})\nJeder Code gilt einmal.\n\n${codes.join("\n")}\n`], { type: "text/plain" }));
    a.download = "waidlabel-wiederherstellungscodes.txt";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(codes.join("\n"));
      Toasts.message("Kopiert");
    } catch (e) {
      Toasts.error(e);
    }
  };
</script>

<h3 class="h6">Wiederherstellungscodes</h3>
<p class="small text-secondary">Falls das Handy mit der Code-App verloren geht. Jeder Code ersetzt einmal den Code aus der App. Sie werden nur jetzt angezeigt.</p>
<div class="row row-cols-2 g-1 font-monospace mb-3">{#each codes as c (c)}<div class="col">{c}</div>{/each}</div>
<div class="d-flex gap-2 mb-3">
  <button type="button" class="btn btn-sm btn-outline-secondary" onclick={download}><MdIcon icon="download" /> Speichern</button>
  {#if window.isSecureContext}<button type="button" class="btn btn-sm btn-outline-secondary" onclick={copy}><MdIcon icon="content_copy" /> Kopieren</button>{/if}
</div>
<div class="form-check mb-3">
  <input class="form-check-input" type="checkbox" id="{uid}-ok" bind:checked={saved} />
  <label class="form-check-label" for="{uid}-ok">Ich habe die Codes sicher aufbewahrt</label>
</div>
<button type="button" class="btn btn-success" disabled={!saved} onclick={onDone}>Fertig</button>
