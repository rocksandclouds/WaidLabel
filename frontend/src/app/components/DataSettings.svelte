<script lang="ts">
  /** Sichern, Wiederherstellen und Bewegungsdaten löschen */
  import { onMount } from "svelte";
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import SettingsSection from "./SettingsSection.svelte";
  import { appConfirm } from "$/stores/confirm";
  import { appPrompt } from "$/stores/prompt";
  import { Toasts } from "$/utils/toasts";
  import { auth } from "../core/auth.svelte";
  import { store } from "../core/datastore";
  import type { BackupFile, MovementArea } from "../core/types";

  const AREAS: [MovementArea, string, string][] = [
    ["stock", "Bestand", "Packungen und Buchungen; Codes auf vorhandenen Etiketten sind danach unbekannt"],
    ["animals", "Strecke", "erlegte Stücke mit Fotos und Karte"],
    ["batches", "Chargen", "die Nummern beginnen wieder bei der ersten Chargennummer"],
    ["history", "Historie", "bisherige Druckaufträge"],
  ];
  const CONFIRM_WORD = "LÖSCHEN";

  let input: HTMLInputElement;
  let backups = $state<BackupFile[]>([]);
  let picked = $state("");
  let counts = $state<Record<MovementArea, number> | null>(null);
  let areas = $state<MovementArea[]>(AREAS.map(([key]) => key));
  let busy = $state<"" | "restore" | "clear">("");

  const load = async () => {
    try {
      [backups, counts] = await Promise.all([store.listBackups(), store.movementCounts()]);
      if (!backups.some((b) => b.name === picked)) picked = backups[0]?.name ?? "";
    } catch (e) {
      Toasts.error(e);
    }
  };
  onMount(load);

  const when = (b: BackupFile) => new Date(b.created_at).toLocaleString("de-DE", { dateStyle: "medium", timeStyle: "short" });
  const reason = (b: BackupFile) =>
    b.name.includes("vor-loeschen") ? " · vor dem Löschen" : b.name.includes("vor-wiederherstellung") ? " · vor dem Wiederherstellen" : "";

  const restore = async (source: string | File, label: string) => {
    const res = await appConfirm({
      title: "Sicherung wiederherstellen?",
      message: `${label} ersetzt alle aktuellen Daten: Stammdaten, Templates, Einstellungen, Lager und Historie. Der jetzige Stand wird vorher gesichert.`,
      buttons: ["yes", "no"],
      defaultButton: "no",
    });
    if (res !== "yes") return;
    busy = "restore";
    try {
      await store.restoreBackup(source);
      forgetInventory();
      // Schriften, Logos und Einstellungen sind schon geladen: alles neu holen
      location.reload();
    } catch (e) {
      Toasts.error(e);
      busy = "";
    }
  };

  const download = async () => {
    try {
      await auth.ensureFresh();
      location.assign(store.backupUrl());
    } catch (e) {
      Toasts.error(e);
    }
  };

  const upload = () => {
    const file = input.files?.[0];
    input.value = "";
    if (file) void restore(file, `„${file.name}“`);
  };

  /** angefangene Inventur dieses Geräts passt nicht mehr zum Bestand */
  const forgetInventory = () => {
    try {
      localStorage.removeItem("waidlabel.inventory");
    } catch {
      /* ignorieren */
    }
  };

  // Packungen verweisen auf Stück und Charge: ohne den Bestand lassen sich beide nicht löschen
  const toggle = (key: MovementArea) => {
    if (areas.includes(key)) areas = areas.filter((a) => a !== key && (key !== "stock" || a === "history"));
    else areas = [...areas, key, ...(["animals", "batches"].includes(key) && !areas.includes("stock") ? (["stock"] as const) : [])];
  };

  const clear = async () => {
    const names = AREAS.filter(([key]) => areas.includes(key)).map(([key, label]) => `${label} (${counts?.[key] ?? 0})`);
    const word = await appPrompt({
      title: "Bewegungsdaten löschen?",
      message: `Gelöscht werden: ${names.join(", ")}. Zur Bestätigung ${CONFIRM_WORD} eingeben.`,
    });
    if (word === null) return;
    if (word.trim().toLocaleUpperCase("de") !== CONFIRM_WORD) {
      Toasts.error(`Nicht gelöscht: Zur Bestätigung ${CONFIRM_WORD} eingeben`);
      return;
    }
    busy = "clear";
    try {
      await store.clearMovements($state.snapshot(areas));
      if (areas.includes("stock")) forgetInventory();
      Toasts.message("Bewegungsdaten gelöscht, der vorherige Stand ist gesichert");
      await load();
    } catch (e) {
      Toasts.error(e);
    } finally {
      busy = "";
    }
  };
</script>

<SettingsSection id="backup" title="Datenbank sichern und wiederherstellen">
  <h3 class="h6">Sichern</h3>
  <p class="small text-secondary">Eine Datei mit allen Daten aller Benutzer samt Erlegerfotos, auch den privaten. Sie enthält auch Erleger und Erlegeorte, also gut aufbewahren. Passwörter und Passkeys sind nicht dabei.</p>
  <button class="btn btn-success" onclick={download}><MdIcon icon="download" /> Sicherung herunterladen</button>

  <h3 class="h6 mt-4">Wiederherstellen</h3>
  <p class="small text-secondary">Ersetzt alle aktuellen Daten, die Zugänge der Benutzer bleiben. Der jetzige Stand wird vorher automatisch gesichert.</p>
  <input type="file" accept=".zip,.db,application/zip,application/octet-stream" hidden bind:this={input} onchange={upload} />
  <button class="btn btn-outline-secondary" disabled={!!busy} onclick={() => input.click()}><MdIcon icon="upload_file" /> Aus Datei wiederherstellen</button>
  {#if backups.length}
    <label class="form-label mt-3" for="bk-server">Oder automatische Sicherung vom Server</label>
    <div class="d-flex flex-wrap gap-2">
      <select id="bk-server" class="form-select w-auto" style="max-width: 100%" bind:value={picked}>
        {#each backups as b (b.name)}<option value={b.name}>{when(b)}{reason(b)}</option>{/each}
      </select>
      <button class="btn btn-outline-secondary" disabled={!!busy || !picked} onclick={() => { const b = backups.find((x) => x.name === picked); if (b) void restore(b.name, `Die Sicherung vom ${when(b)}`); }}>
        <MdIcon icon="settings_backup_restore" /> Wiederherstellen
      </button>
    </div>
  {/if}
  {#if busy === "restore"}
    <div class="mt-3"><span class="spinner-border spinner-border-sm" role="status"></span> Wird wiederhergestellt …</div>
  {/if}
</SettingsSection>

<SettingsSection id="clear" title="Bewegungsdaten löschen">
  <p class="small text-secondary">
    Zum Beispiel nach dem Testen. Gilt für alle Benutzer. Stammdaten, Rezepte, Templates, Lagerorte und Einstellungen bleiben erhalten. Vorher wird automatisch gesichert.
  </p>
  {#each AREAS as [key, label, info] (key)}
    <div class="form-check mb-2">
      <input class="form-check-input" type="checkbox" id="clear-{key}" checked={areas.includes(key)} onchange={() => toggle(key)} />
      <label class="form-check-label" for="clear-{key}">
        {label}{counts ? ` (${counts[key]})` : ""}<span class="d-block small text-secondary">{info}</span>
      </label>
    </div>
  {/each}
  <button class="btn btn-outline-danger mt-2" disabled={!!busy || !areas.length || !counts} onclick={clear}><MdIcon icon="delete_forever" /> Löschen …</button>
</SettingsSection>
