<script lang="ts">
  /** Hinweis: Andere haben mir Packungen übergeben, die noch nicht eingelagert sind */
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import { givenBy } from "../core/stock";
  import type { StockItem } from "../core/types";

  interface Props {
    items: StockItem[];
    /** fehlt = Link zum Bestand */
    onShow?: () => void;
  }
  let { items, onShow }: Props = $props();

  const given = $derived(givenBy(items));
  const text = $derived(given.map(([name, n]) => `${n} Packung${n === 1 ? "" : "en"} von ${name}`).join(", "));
</script>

{#if given.length}
  <div class="alert alert-info d-flex flex-wrap align-items-center gap-2 py-2">
    <span class="me-auto"><MdIcon icon="redeem" /> Erhalten: {text} – noch nicht eingelagert.</span>
    {#if onShow}
      <button class="btn btn-sm btn-outline-secondary" onclick={onShow}>Anzeigen</button>
    {:else}
      <a class="btn btn-sm btn-outline-secondary" href="#/lager">Zum Lager</a>
    {/if}
  </div>
{/if}
