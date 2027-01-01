<script lang="ts">
  import { untrack } from "svelte";
  import { placeGroups, splitPlacements, type PlaceGroup } from "../core/stock";
  import type { StorageLocation } from "../core/types";

  interface Props {
    locations: StorageLocation[];
    total: number;
    /** Menge je Platz */
    split: Record<number, number | null>;
  }
  let { locations, total, split = $bindable() }: Props = $props();

  const placements = $derived(splitPlacements(total, split));
  const rest = $derived(placements?.find((p) => p.location_id === null)?.quantity ?? 0);
  const groups = $derived(placeGroups(locations));
  const near = $derived(groups.filter((g) => g.kind !== "store"));
  const others = $derived(groups.filter((g) => g.kind === "store"));
  const amountIn = (list: PlaceGroup[]) => list.flatMap((g) => g.places).reduce((n, p) => n + Math.round(split[p.id] ?? 0), 0);
  let showOthers = $state(untrack(() => amountIn(others) > 0));

  /** den Rest an diesen Ort legen */
  const fill = (id: number) => (split[id] = (split[id] ?? 0) + rest);
</script>

{#snippet rows(list: PlaceGroup[], headings: boolean)}
  <ul class="list-group mb-2">
    {#each list as g (`${g.kind}-${g.label}`)}
      {#if headings}<li class="list-group-item py-1 small fw-semibold text-secondary">{g.label}</li>{/if}
      {#each g.places as p (p.id)}
        <li class="list-group-item d-flex align-items-center gap-2">
          <span class="flex-grow-1">{p.name}{#if g.kind === "external"}<span class="badge text-bg-secondary ms-2">extern</span>{:else if g.kind === "give"}<span class="badge text-bg-info ms-2">übergeben</span>{/if}</span>
          <button type="button" class="btn btn-sm btn-outline-secondary" disabled={rest === 0} onclick={() => fill(p.id)}>Rest</button>
          <input class="form-control text-center" style="width: 5.5rem" type="number" min="0" step="1" placeholder="0" aria-label="Menge {headings ? `${g.label}: ` : ''}{p.name}" bind:value={split[p.id]} />
        </li>
      {/each}
    {/each}
  </ul>
{/snippet}

{@render rows(near, false)}
{#if others.length}
  <details class="mb-2" bind:open={showOthers}>
    <summary class="mb-2">Andere Lager{amountIn(others) ? ` (${amountIn(others)})` : ""}</summary>
    {@render rows(others, true)}
  </details>
{/if}
<div class="small {placements ? 'text-secondary' : 'text-danger'}">
  {#if !placements}Mehr verteilt als vorhanden ({total}).
  {:else if rest}{rest} von {total} noch nicht eingelagert.
  {:else}Alle {total} verteilt.{/if}
</div>
