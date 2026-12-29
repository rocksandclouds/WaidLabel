<script lang="ts">
  import type { StorageLocation } from "../core/types";

  interface Props {
    locations: StorageLocation[];
    value: number | null;
    onPick: (id: number | null) => void;
    label?: string;
    small?: boolean;
  }
  let { locations, value, onPick, label = "Lagerort", small = false }: Props = $props();

  const active = $derived(locations.filter((l) => l.active || l.id === value));
</script>

<select class="form-select {small ? 'form-select-sm' : ''}" aria-label={label} bind:value={() => value, onPick}>
  <option value={null}>noch nicht eingelagert</option>
  {#each active.filter((l) => !l.external) as l (l.id)}<option value={l.id}>{l.name}</option>{/each}
  {#if active.some((l) => l.external)}
    <optgroup label="Extern">
      {#each active.filter((l) => l.external) as l (l.id)}<option value={l.id}>{l.name}</option>{/each}
    </optgroup>
  {/if}
</select>
