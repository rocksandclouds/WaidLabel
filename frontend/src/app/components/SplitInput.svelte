<script lang="ts">
  import { splitPlacements } from "../core/stock";
  import type { StorageLocation } from "../core/types";

  interface Props {
    locations: StorageLocation[];
    total: number;
    /** Menge je Lagerort-ID */
    split: Record<number, number | null>;
  }
  let { locations, total, split = $bindable() }: Props = $props();

  const placements = $derived(splitPlacements(total, split));
  const rest = $derived(placements?.find((p) => p.location_id === null)?.quantity ?? 0);

  /** den Rest an diesen Ort legen */
  const fill = (id: number) => (split[id] = (split[id] ?? 0) + rest);
</script>

<ul class="list-group mb-2">
  {#each locations.filter((l) => l.active) as l (l.id)}
    <li class="list-group-item d-flex align-items-center gap-2">
      <span class="flex-grow-1">{l.name}{#if l.external}<span class="badge text-bg-secondary ms-2">extern</span>{/if}</span>
      <button type="button" class="btn btn-sm btn-outline-secondary" disabled={rest === 0} onclick={() => fill(l.id)}>Rest</button>
      <input class="form-control text-center" style="width: 5.5rem" type="number" min="0" step="1" placeholder="0" aria-label="Menge {l.name}" bind:value={split[l.id]} />
    </li>
  {/each}
</ul>
<div class="small {placements ? 'text-secondary' : 'text-danger'}">
  {#if !placements}Mehr verteilt als vorhanden ({total}).
  {:else if rest}{rest} von {total} noch nicht eingelagert.
  {:else}Alle {total} verteilt.{/if}
</div>
