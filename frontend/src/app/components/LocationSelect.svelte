<script lang="ts">
  import { placeGroups } from "../core/stock";
  import type { StorageLocation } from "../core/types";

  interface Props {
    locations: StorageLocation[];
    value: number | null;
    onPick: (id: number | null) => void;
    label?: string;
    small?: boolean;
  }
  let { locations, value, onPick, label = "Lagerort", small = false }: Props = $props();

  const groups = $derived(placeGroups(locations, value));
  /** zugeklappt zeigt die Auswahl nur den Ort, nicht wem er gehört */
  const group = $derived(groups.find((g) => g.places.some((p) => p.id === value))?.label);
</script>

<div class="flex-grow-1" style="min-width: 0">
  <select class="form-select {small ? 'form-select-sm' : ''}" aria-label={label} bind:value={() => value, onPick}>
    <option value={null}>noch nicht eingelagert</option>
    {#each groups as g (`${g.kind}-${g.label}`)}
      {#if g.label}
        <optgroup label={g.label}>
          {#each g.places as p (p.id)}<option value={p.id}>{p.name}</option>{/each}
        </optgroup>
      {:else}
        {#each g.places as p (p.id)}<option value={p.id}>{p.name}</option>{/each}
      {/if}
    {/each}
  </select>
  {#if group}<div class="small fw-semibold text-secondary text-truncate mt-1">{group}</div>{/if}
</div>
