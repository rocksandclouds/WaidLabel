<script lang="ts">
  import { onMount } from "svelte";
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import History from "./History.svelte";
  import PrinterStatus from "../components/PrinterStatus.svelte";
  import FoodIcon from "../components/FoodIcon.svelte";
  import GivenNotice from "../components/GivenNotice.svelte";
  import { store } from "../core/datastore";
  import type { StockItem } from "../core/types";

  let items = $state<StockItem[]>([]);
  // nur für den Hinweis: ohne ihn geht es auch
  onMount(() => void store.listStock().then((i) => (items = i)).catch(() => {}));

  const secure = window.isSecureContext;
  const bluetooth = "bluetooth" in navigator;
</script>

{#if !secure}
  <div class="alert alert-warning">
    <MdIcon icon="lock_open" /> Die Seite läuft nicht über HTTPS. Browser erlauben Bluetooth/USB-Druck nur über
    <b>HTTPS</b> oder <code>localhost</code> – bitte über den Reverse Proxy aufrufen.
  </div>
{:else if !bluetooth}
  <div class="alert alert-warning">
    <MdIcon icon="bluetooth_disabled" /> Dieser Browser unterstützt kein Web Bluetooth. Chrome oder Edge (Desktop/Android)
    verwenden, auf dem iPhone/iPad Safari mit der Erweiterung
    <a href="https://apps.apple.com/de/app/beacio/id6761301368" target="_blank" rel="noreferrer">beacio</a>
    (in den Einstellungen unter Apps → Safari → Erweiterungen aktivieren).
  </div>
{/if}

<div class="d-flex gap-3 mb-3">
  <a class="btn btn-lg btn-outline-secondary flex-fill" href="#/scan"><MdIcon icon="qr_code_scanner" /> Scannen</a>
  <a class="btn btn-lg btn-outline-secondary flex-fill" href="#/lager"><MdIcon icon="inventory_2" /> Lager</a>
</div>

<GivenNotice {items} />

<PrinterStatus />

<div class="wl-hero mb-4">
  <h1 class="h3 mb-1">Was soll etikettiert werden?</h1>
  <p class="text-secondary mb-0">Wizard starten – oder unten einen früheren Auftrag erneut drucken.</p>
</div>

<div class="row g-3 mb-5">
  <div class="col-md-6 col-xl-4">
    <a class="wl-tile card text-decoration-none h-100 meat" href="#/fleisch">
      <div class="card-body">
        <span class="ico"><FoodIcon kind="meat" /></span>
        <div class="flex-grow-1">
          <div class="h4 mb-1">Wildfleisch</div>
          <div class="text-secondary">Teilstücke mit Gewicht – mehrere Labels in einer Liste</div>
        </div>
        <MdIcon icon="arrow_forward" class="go" />
      </div>
    </a>
  </div>
  <div class="col-md-6 col-xl-4">
    <a class="wl-tile card text-decoration-none h-100 sausage" href="#/bratwurst">
      <div class="card-body">
        <span class="ico"><FoodIcon kind="sausage" /></span>
        <div class="flex-grow-1">
          <div class="h4 mb-1">Wildbratwurst</div>
          <div class="text-secondary">Sorte, Zubereitung, Zutaten und Anzahl</div>
        </div>
        <MdIcon icon="arrow_forward" class="go" />
      </div>
    </a>
  </div>
  <div class="col-md-6 col-xl-4">
    <a class="wl-tile card text-decoration-none h-100 household" href="#/haushalt">
      <div class="card-body">
        <span class="ico"><FoodIcon kind="household" /></span>
        <div class="flex-grow-1">
          <div class="h4 mb-1">Haushalt</div>
          <div class="text-secondary">Behälter, Dosen und Vorräte beschriften</div>
        </div>
        <MdIcon icon="arrow_forward" class="go" />
      </div>
    </a>
  </div>
</div>

<div class="d-flex align-items-center mb-2">
  <h2 class="h5 mb-0 me-auto">Zuletzt gedruckt</h2>
  <a href="#/historie">Alle anzeigen</a>
</div>
<History limit={5} compact />

<style>
  .wl-hero h1 {
    font-weight: 700;
    letter-spacing: -0.01em;
  }
  .wl-tile {
    transition:
      transform 0.15s ease,
      box-shadow 0.15s ease;
  }
  .wl-tile:hover {
    transform: translateY(-2px);
    box-shadow:
      0 2px 4px rgba(40, 35, 20, 0.08),
      0 12px 28px rgba(40, 35, 20, 0.1);
  }
  .wl-tile .card-body {
    display: flex;
    gap: 1.25rem;
    align-items: center;
    padding: 1.75rem;
  }
  .wl-tile .h4 {
    font-weight: 700;
    color: var(--bs-body-color);
  }
  .ico {
    flex: none;
    width: 4.25rem;
    height: 4.25rem;
    border-radius: 1.1rem;
    display: inline-flex;
    align-items: center;
    justify-content: center;
  }
  .ico :global(.wl-food-icon) {
    width: 2.6rem;
    height: 2.6rem;
  }
  .meat .ico {
    background: var(--wl-brown-soft);
    color: var(--wl-brown);
  }
  .sausage .ico {
    background: var(--wl-green-soft);
    color: var(--wl-green);
  }
  .household .ico {
    background: var(--wl-slate-soft);
    color: var(--wl-slate);
  }
  .wl-tile :global(.go) {
    color: var(--bs-secondary-color);
    font-size: 1.5rem;
  }
</style>
