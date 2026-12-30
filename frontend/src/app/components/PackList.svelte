<script lang="ts">
  import { formatWeight } from "../core/placeholders";
  import { packWeight, placementText } from "../core/stock";
  import type { StockItem, StorageLocation } from "../core/types";

  interface Props {
    items: StockItem[];
    locations: StorageLocation[];
  }
  let { items, locations }: Props = $props();

  const isTaken = (item: StockItem) => !item.placements.length;
  /** Entnommene ans Ende */
  const sorted = $derived([...items].sort((a, b) => Number(isTaken(a)) - Number(isTaken(b))));
</script>

{#if items.length}
  <ul class="list-unstyled small mb-0 mt-1">
    {#each sorted as item (item.id)}
      <li class:taken={isTaken(item)}>
        <a href="#/s/{item.code}">{item.title}</a>
        <span class="text-secondary">{[packWeight(item, formatWeight), placementText(item.placements, locations)].filter(Boolean).join(" · ")}</span>
      </li>
    {/each}
  </ul>
{/if}

<style>
  .taken {
    opacity: 0.55;
  }
  .taken a {
    color: var(--bs-secondary-color);
  }
</style>
