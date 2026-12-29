<script lang="ts">
  import type { MaterialIcon } from "material-icons";
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import AnimalManager from "../components/AnimalManager.svelte";
  import StockAdd from "../components/StockAdd.svelte";
  import StockList from "../components/StockList.svelte";
  import StockPrint from "../components/StockPrint.svelte";
  import BatchManager from "../components/BatchManager.svelte";
  import LocationManager from "../components/LocationManager.svelte";
  import { router } from "../core/router.svelte";

  const TABS: [string, string, MaterialIcon][] = [
    ["bestand", "Bestand", "inventory_2"],
    ["strecke", "Strecke", "forest"],
    ["chargen", "Chargen", "tag"],
    ["orte", "Orte", "kitchen"],
  ];
  const tab = $derived(router.path.split("/")[2] || "bestand");
</script>

<h2 class="h4 mb-3"><MdIcon icon="inventory_2" /> Lager</h2>

<ul class="nav nav-tabs flex-nowrap mb-3">
  {#each TABS as [key, label, icon] (key)}
    <li class="nav-item">
      <a class="nav-link {(['neu', 'druck'].includes(tab) ? 'bestand' : tab) === key ? 'active' : ''}" href="#/lager/{key}"><span class="d-none d-sm-inline"><MdIcon {icon} /></span> {label}</a>
    </li>
  {/each}
</ul>

{#if tab === "bestand"}
  <StockList />
{:else if tab === "neu"}
  <StockAdd />
{:else if tab === "druck"}
  <StockPrint />
{:else if tab === "strecke"}
  <AnimalManager />
{:else if tab === "chargen"}
  <BatchManager />
{:else if tab === "orte"}
  <LocationManager />
{:else}
  <div class="alert alert-warning">Seite nicht gefunden. <a href="#/lager">Zum Lager</a></div>
{/if}

<style>
  /* Handy: alle Reiter in einer Zeile */
  @media (max-width: 575.98px) {
    .nav-link {
      padding-inline: 0.7rem;
      white-space: nowrap;
    }
  }
</style>
