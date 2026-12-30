<script lang="ts">
  /** Gespeicherte Druckdatei öffnen und drucken; Bestand und Historie ändern sich dabei nicht */
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import { Toasts } from "$/utils/toasts";
  import PrintStep from "../components/PrintStep.svelte";
  import { parsePrintFile, type PrintFile } from "../core/printFile";

  let input: HTMLInputElement;
  let file = $state.raw<PrintFile | null>(null);

  const open = async () => {
    const picked = input.files?.[0];
    input.value = "";
    if (!picked) return;
    try {
      file = parsePrintFile(await picked.text());
    } catch (e) {
      Toasts.error(`${picked.name}: ${e instanceof Error ? e.message : e}`);
    }
  };
</script>

<h2 class="h4 mb-3"><MdIcon icon="upload_file" /> Aus Datei drucken</h2>

<input type="file" accept=".json,application/json" hidden bind:this={input} onchange={open} />

{#if !file}
  <p class="text-secondary">
    Etiketten, die du im letzten Schritt eines Wizards mit „In Datei speichern“ gesichert hast, lassen sich hier später drucken.
  </p>
  <button class="btn btn-success btn-lg" onclick={() => input.click()}><MdIcon icon="folder_open" /> Druckdatei öffnen</button>
{:else}
  {#key file}
    <PrintStep template={file.template} pages={file.pages} fromFile>
      <div class="d-flex flex-wrap gap-2 align-items-center mb-3">
        <span class="me-auto">
          <span class="fw-semibold">{file.title}</span>
          <span class="small text-secondary d-block">
            gespeichert am {new Date(file.created).toLocaleString("de-DE", { dateStyle: "medium", timeStyle: "short" })} · Der Druck ändert nichts an Bestand und Historie.
          </span>
        </span>
        <button class="btn btn-outline-secondary" onclick={() => input.click()}><MdIcon icon="folder_open" /> Andere Datei</button>
      </div>
    </PrintStep>
  {/key}
{/if}
