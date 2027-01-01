<script lang="ts">
  import BrowserWarning from "$/components/basic/BrowserWarning.svelte";
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import PrinterConnector from "$/components/PrinterConnector.svelte";
  import AppConfirm from "$/components/dialogs/AppConfirm.svelte";
  import AppPrompt from "$/components/dialogs/AppPrompt.svelte";
  import { syncAssets } from "$/app/core/assetSync";
  import { auth } from "$/app/core/auth.svelte";
  import { router } from "$/app/core/router.svelte";
  import Account from "$/app/pages/Account.svelte";
  import Invite from "$/app/pages/Invite.svelte";
  import Login from "$/app/pages/Login.svelte";
  import Users from "$/app/pages/Users.svelte";
  import ConfirmLogin from "$/app/components/ConfirmLogin.svelte";
  import History from "$/app/pages/History.svelte";
  import HouseholdWizard from "$/app/pages/HouseholdWizard.svelte";
  import Home from "$/app/pages/Home.svelte";
  import MasterData from "$/app/pages/MasterData.svelte";
  import MeatWizard from "$/app/pages/MeatWizard.svelte";
  import PrintFromFile from "$/app/pages/PrintFromFile.svelte";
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

  interface NavItem {
    href: string;
    label: string;
    icon: MaterialIcon | LabelKind;
    admin?: boolean;
  }
  const NAV: { title: string; icon: MaterialIcon; items: NavItem[] }[] = [
    {
      title: "Etiketten", icon: "print",
      items: [
        { href: "/fleisch", label: "Wildfleisch", icon: "meat" },
        { href: "/bratwurst", label: "Bratwurst", icon: "sausage" },
        { href: "/haushalt", label: "Haushalt", icon: "household" },
        { href: "/historie", label: "Historie", icon: "history" },
        { href: "/druckdatei", label: "Aus Datei", icon: "upload_file" },
      ],
    },
    {
      title: "Lager", icon: "inventory_2",
      items: [
        { href: "/lager/bestand", label: "Bestand", icon: "inventory_2" },
        { href: "/scan", label: "Scannen", icon: "qr_code_scanner" },
        { href: "/lager/strecke", label: "Strecke", icon: "forest" },
        { href: "/inventur", label: "Inventur", icon: "fact_check" },
        { href: "/lager/chargen", label: "Chargen", icon: "tag" },
        { href: "/lager/orte", label: "Lagerorte", icon: "kitchen" },
      ],
    },
    {
      title: "Verwaltung", icon: "tune",
      items: [
        { href: "/rezepte", label: "Rezepte", icon: "menu_book" },
        { href: "/templates", label: "Templates", icon: "label" },
        { href: "/stammdaten", label: "Stammdaten", icon: "category", admin: true },
        { href: "/einstellungen", label: "Einstellungen", icon: "settings" },
        { href: "/benutzer", label: "Benutzer", icon: "group", admin: true },
      ],
    },
  ];

  let navOpen = $state(false);
  /** aufgeklappte Menügruppe (nur breite Bildschirme) */
  let openGroup = $state("");
  const path = $derived(router.path);
  const editId = $derived(/^\/templates\/(\d+)$/.exec(path)?.[1]);
  // Ziel der QR-Codes auf den Etiketten
  const packCode = $derived(/^\/s\/([A-Za-z0-9]+)$/.exec(path)?.[1]);
  // Wizard bei erneutem Aufruf (z. B. Nachdruck aus der Historie) neu aufbauen
  const pageKey = $derived(`${router.path}?${router.query}`);

  // Seiten ohne eigenen Menüpunkt (Packung, Erfassen, Nachdruck) gehören zum Bestand
  const activeHref = $derived(
    packCode || ["/lager", "/lager/neu", "/lager/druck"].includes(path)
      ? "/lager/bestand"
      : (NAV.flatMap((g) => g.items).find(({ href }) => path === href || path.startsWith(`${href}/`))?.href ?? ""),
  );

  const inviteToken = $derived(/^\/einladung\/([\w-]+)$/.exec(path)?.[1]);

  // Schriften und Logos sind erst nach der Anmeldung abrufbar; einmal je Seitenaufruf
  let synced = false;
  $effect(() => {
    if (auth.status === "in" && !synced) {
      synced = true;
      void syncAssets(auth.isAdmin);
    }
  });

  const closeNav = () => {
    navOpen = false;
    openGroup = "";
  };
  $effect(() => {
    void pageKey;
    closeNav();
  });
</script>

<svelte:window
  onclick={(e) => {
    if (!(e.target as Element).closest?.(".wl-nav-group")) openGroup = "";
  }}
  onkeydown={(e) => {
    if (e.key === "Escape") openGroup = "";
  }} />

{#if inviteToken}
  {#key inviteToken}<Invite token={inviteToken} />{/key}
{:else if auth.status === "loading"}
  <div class="text-center py-5"><span class="spinner-border" role="status" aria-label="Wird geladen"></span></div>
{:else if auth.status === "error"}
  <div class="container py-5"><div class="alert alert-danger">
    WaidLabel ist nicht erreichbar. <button class="btn btn-sm btn-outline-secondary ms-2" onclick={() => auth.load()}>Erneut versuchen</button>
  </div></div>
{:else if auth.status === "out"}
  <Login />
{:else}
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
      <a class="btn btn-sm btn-outline-secondary" href="#/konto" title={auth.user?.display_name} aria-label="Mein Konto"><MdIcon icon="account_circle" /></a>
    </div>
    <button class="navbar-toggler" aria-label="Menü" onclick={() => (navOpen = !navOpen)}>
      <span class="navbar-toggler-icon"></span>
    </button>
    <div class="collapse navbar-collapse" class:show={navOpen}>
      <ul class="navbar-nav me-auto">
        {#each NAV as group (group.title)}
          {@const active = group.items.some((i) => i.href === activeHref)}
          {@const isOpen = openGroup === group.title}
          <li class="nav-item wl-nav-group">
            <button class="nav-link wl-nav-toggle" class:active aria-expanded={isOpen} onclick={() => (openGroup = isOpen ? "" : group.title)}>
              <MdIcon icon={group.icon} /> {group.title} <MdIcon icon={isOpen ? "expand_less" : "expand_more"} />
            </button>
            <div class="wl-nav-heading">{group.title}</div>
            <div class="wl-nav-items" class:open={isOpen}>
              {#each group.items.filter((i) => !i.admin || auth.isAdmin) as { href, label, icon } (href)}
                <a class="nav-link" class:active={href === activeHref} aria-current={href === activeHref ? "page" : undefined} href="#{href}" onclick={closeNav}
                  >{#if FOOD_ICONS.includes(icon)}<FoodIcon kind={icon as LabelKind} />{:else}<MdIcon icon={icon as MaterialIcon} />{/if}
                  <span>{label}</span></a>
              {/each}
            </div>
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
    {:else if path === "/druckdatei"}
      <PrintFromFile />
    {:else if path === "/historie"}
      <History />
    {:else if path === "/templates"}
      <Templates />
    {:else if editId && auth.isAdmin}
      <TemplateEditor id={Number(editId)} />
    {:else if path === "/stammdaten" && auth.isAdmin}
      <MasterData />
    {:else if path === "/einstellungen"}
      <Settings />
    {:else if path === "/konto"}
      <Account />
    {:else if path === "/benutzer" && auth.isAdmin}
      <Users />
    {:else}
      <div class="alert alert-warning">Seite nicht gefunden. <a href="#/">Zur Startseite</a></div>
    {/if}
  {/key}
</main>

<AppFooter />
{/if}

<AppPrompt />
<AppConfirm />
<ConfirmLogin />
