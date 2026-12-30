<script lang="ts">
  /** Fotos auswählen oder aufnehmen; liefert sie verkleinert, eins nach dem anderen */
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import { Toasts } from "$/utils/toasts";
  import { preparePhoto, type PreparedPhoto } from "../core/photo";

  interface Props {
    onPhoto: (photo: PreparedPhoto) => void | Promise<void>;
    class?: string;
    label?: string;
  }
  let { onPhoto, class: className = "btn btn-outline-secondary", label = "Foto" }: Props = $props();

  let input: HTMLInputElement;
  let busy = $state(false);

  const pick = async () => {
    const files = [...(input.files ?? [])];
    input.value = "";
    busy = true;
    try {
      for (const file of files) {
        try {
          await onPhoto(await preparePhoto(file));
        } catch (e) {
          Toasts.error(e);
        }
      }
    } finally {
      busy = false;
    }
  };
</script>

<button type="button" class={className} disabled={busy} title="Erlegerfoto hinzufügen" onclick={() => input.click()}>
  {#if busy}<span class="spinner-border spinner-border-sm" role="status"></span>{:else}<MdIcon icon="add_a_photo" />{/if}
  {label}
</button>
<!-- nach dem Knopf, sonst fehlt ihm in einer btn-group die Rundung -->
<input bind:this={input} type="file" accept="image/*" multiple hidden onchange={pick} />
