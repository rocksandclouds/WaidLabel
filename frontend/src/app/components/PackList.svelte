<script lang="ts">
  import { formatWeight } from "../core/placeholders";
  import { packWeight, placementText } from "../core/stock";
  import type { StockItem, StorageLocation } from "../core/types";

  interface Props {
    items: StockItem[];
    locations: StorageLocation[];
  }
  let { items, locations }: Props = $props();
</script>

{#if items.length}
  <ul class="list-unstyled small mb-0 mt-1">
    {#each items as item (item.id)}
      <li>
        <a href="#/s/{item.code}">{item.title}</a>
        <span class="text-secondary">{[packWeight(item, formatWeight), placementText(item.placements, locations)].filter(Boolean).join(" · ")}</span>
      </li>
    {/each}
  </ul>
{/if}
