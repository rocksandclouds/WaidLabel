<script lang="ts">
  /** Piktogramm der Wildart auf farbigem Feld; ohne passendes Bild das allgemeine Fleisch-Symbol */
  import FoodIcon from "./FoodIcon.svelte";
  import { matchPictograms, pictogramsFor, type Pictogram } from "../core/pictograms";

  interface Props {
    species: string;
    pictograms: Pictogram[];
  }
  let { species, pictograms }: Props = $props();
  const pics = $derived(matchPictograms(species, pictogramsFor(pictograms, "meat")));
</script>

<span class="wl-icon-box">
  {#each pics as p (p.name)}<img class="wl-pic" src={p.data} alt="" />{:else}<FoodIcon kind="meat" />{/each}
</span>
