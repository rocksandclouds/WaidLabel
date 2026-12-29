<script lang="ts">
  import BrowserWarning from "$/components/basic/BrowserWarning.svelte";
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import PrinterConnector from "$/components/PrinterConnector.svelte";
  import AppConfirm from "$/components/dialogs/AppConfirm.svelte";
  import AppPrompt from "$/components/dialogs/AppPrompt.svelte";
  import { router } from "$/app/core/router.svelte";
  import History from "$/app/pages/History.svelte";
  import HouseholdWizard from "$/app/pages/HouseholdWizard.svelte";
  import Home from "$/app/pages/Home.svelte";
  import MasterData from "$/app/pages/MasterData.svelte";
  import MeatWizard from "$/app/pages/MeatWizard.svelte";
  import Recipes from "$/app/pages/Recipes.svelte";
  import SausageWizard from "$/app/pages/SausageWizard.svelte";
  import Scan from "$/app/pages/Scan.svelte";
  import Inventory from "$/app/pages/Inventory.svelte";
  import StockItemPage from "$/app/pages/StockItemPage.svelte";
  import Stock from "$/app/pages/Stock.svelte";
  import Settings from "$/app/pages/Settings.svelte";
  import TemplateEditor from "$/app/pages/TemplateEditor.svelte";
  import Templates from "$/app/pages/Templates.svelte";
  import Logo from "$/app/components/Logo.svelte";
  import AppFooter from "$/app/components/AppFooter.svelte";
  import FoodIcon from "$/app/components/FoodIcon.svelte";
  import PrinterStatus from "$/app/components/PrinterStatus.svelte";
  import { theme } from "$/app/core/theme.svelte";
  import type { MaterialIcon } from "material-icons";
  import type { LabelKind } from "$/app/core/types";

  const FOOD_ICONS: string[] = ["meat", "sausage", "household"];

  const NAV: [string, string, MaterialIcon | LabelKind][] = [
    ["/fleisch", "Wildfleisch", "meat"],
    ["/bratwurst", "Bratwurst", "sausage"],
    ["/haushalt", "Haushalt", "household"],
    ["/lager", "Lager", "inventory_2"],
    ["/scan", "Scannen", "qr_code_scanner"],
    ["/rezepte", "Rezepte", "menu_book"],
    ["/historie", "Historie", "history"],
    ["/templates", "Templates", "label"],
    ["/stammdaten", "Stammdaten", "category"],
    ["/einstellungen", "Einstellungen", "settings"],
  ];

  let navOpen = $state(false);
  const path = $derived(router.path);
  const editId = $derived(/^\/templates\/(\d+)$/.exec(path)?.[1]);
  // Ziel der QR-Codes auf den Etiketten
  const packCode = $derived(/^\/s\/([A-Za-z0-9]+)$/.exec(path)?.[1]);
  // Wizard bei erneutem Aufruf (z. B. Nachdruck aus der Historie) neu aufbauen
  const pageKey = $derived(`${router.path}?${router.query}`);

  $effect(() => {
    void path;
    navOpen = false;
  });
</script>

<nav class="navbar navbar-expand-lg sticky-top wl-navbar">
  <div class="container-fluid">
    <a class="navbar-brand" href="#/" aria-label="WaidLabel – Start"><Logo size={34} /></a>
    <div class="order-lg-last ms-auto me-2 me-lg-0 d-flex align-items-center gap-2">
      <span class="d-none d-xl-inline"><PrinterStatus compact /></span>
      <PrinterConnector />
      <button
        class="btn btn-sm btn-outline-secondary wl-theme-toggle"
        title={theme.current === "dark" ? "Hellen Modus verwenden" : "Dunklen Modus verwenden"}
        aria-label="Hell/Dunkel umschalten"
        onclick={() => theme.toggle()}>
        <MdIcon icon={theme.current === "dark" ? "light_mode" : "dark_mode"} />
      </button>
    </div>
    <button class="navbar-toggler" aria-label="Menü" onclick={() => (navOpen = !navOpen)}>
      <span class="navbar-toggler-icon"></span>
    </button>
    <div class="collapse navbar-collapse" class:show={navOpen}>
      <ul class="navbar-nav me-auto">
        {#each NAV as [href, label, icon] (href)}
          <li class="nav-item">
            <a class="nav-link {path.startsWith(href) ? 'active' : ''}" href="#{href}" title={label}
              >{#if FOOD_ICONS.includes(icon)}<FoodIcon kind={icon as LabelKind} />{:else}<MdIcon icon={icon as MaterialIcon} />{/if}
              <span class="wl-nav-label">{label}</span></a>
          </li>
        {/each}
      </ul>
    </div>
  </div>
</nav>

<main class="container-xl py-3">
  <BrowserWarning />
  {#key pageKey}
    {#if path === "/"}
      <Home />
    {:else if path === "/fleisch"}
      <MeatWizard />
    {:else if path === "/bratwurst"}
      <SausageWizard />
    {:else if path === "/haushalt"}
      <HouseholdWizard />
    {:else if path === "/lager" || path.startsWith("/lager/")}
      <Stock />
    {:else if path === "/scan"}
      <Scan />
    {:else if path === "/inventur"}
      <Inventory />
    {:else if packCode}
      <StockItemPage code={packCode} />
    {:else if path === "/rezepte"}
      <Recipes />
    {:else if path === "/historie"}
      <History />
    {:else if path === "/templates"}
      <Templates />
    {:else if editId}
      <TemplateEditor id={Number(editId)} />
    {:else if path === "/stammdaten"}
      <MasterData />
    {:else if path === "/einstellungen"}
      <Settings />
    {:else}
      <div class="alert alert-warning">Seite nicht gefunden. <a href="#/">Zur Startseite</a></div>
    {/if}
  {/key}
</main>

<AppFooter />

<AppPrompt />
<AppConfirm />
