<script lang="ts">
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import { appConfirm } from "$/stores/confirm";
  import { Toasts } from "$/utils/toasts";
  import { auth } from "../core/auth.svelte";
  import { store } from "../core/datastore";
  import PictogramManager from "../components/PictogramManager.svelte";
  import type { MasterItem, MasterKind } from "../core/types";

  type Tab = Exclude<MasterKind, "sausage_style"> | "pictograms";
  const TABS: [Tab, string][] = [
    ["species", "Tierarten"],
    ["animal_type", "Wildtypen"],
    ["cut", "Zuschnitte"],
    ["sausage_type", "Wurstsorten"],
    ["household_item", "Haushalt"],
    ["pictograms", "Piktogramme"],
  ];

  let tab = $state<Tab>("species");
  let items = $state<MasterItem[]>([]);
  let selected = $state<Set<number>>(new Set());
  let newName = $state("");
  let newGroup = $state("");

  /** Bereiche mit Gruppen (gliedern die Schnellauswahl im Wizard) */
  const grouped = $derived(tab === "cut" || tab === "household_item" || tab === "animal_type");
  const GROUP_HINT: Partial<Record<Tab, string>> = {
    cut: "Gruppe (z. B. Keule)",
    household_item: "Gruppe (z. B. Backen)",
    animal_type: "Tierart (z. B. Reh)",
  };
  const groups = $derived([...new Set(items.map((i) => i.group).filter(Boolean))] as string[]);

  const load = async () => {
    try {
      selected = new Set();
      if (tab === "pictograms") return;
      items = await store.listMaster(tab, true);
    } catch (e) {
      Toasts.error(e);
    }
  };

  $effect(() => {
    void tab;
    load();
  });

  const add = async (e: Event) => {
    e.preventDefault();
    if (tab === "pictograms" || !newName.trim()) return;
    try {
      await store.createMaster(tab, {
        name: newName.trim(),
        group: grouped ? newGroup.trim() || null : null,
      });
      newName = "";
      await load();
    } catch (err) {
      Toasts.error(err);
    }
  };

  const update = async (item: MasterItem) => {
    if (tab === "pictograms") return;
    try {
      await store.updateMaster(tab, item.id, {
        name: item.name,
        active: item.active,
        group: item.group || null,
      });
    } catch (e) {
      Toasts.error(e);
      await load();
    }
  };

  const remove = async (item: MasterItem) => {
    if (tab === "pictograms") return;
    const res = await appConfirm({ title: `„${item.name}“ löschen?`, message: "Tipp: Deaktivieren blendet nur aus.", buttons: ["yes", "no"] });
    if (res !== "yes") return;
    try {
      await store.deleteMaster(tab, item.id);
      await load();
    } catch (e) {
      Toasts.error(e);
    }
  };

  const move = async (idx: number, dir: -1 | 1) => {
    if (tab === "pictograms") return;
    const j = idx + dir;
    if (j < 0 || j >= items.length) return;
    [items[idx], items[j]] = [items[j], items[idx]];
    try {
      await store.reorderMaster(tab, items.map((i) => i.id));
    } catch (e) {
      Toasts.error(e);
    }
  };

  const TAB_LABEL = Object.fromEntries(TABS) as Record<Tab, string>;

  const allSelected = $derived(items.length > 0 && items.every((i) => selected.has(i.id)));

  const toggle = (id: number) => {
    const next = new Set(selected);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    selected = next;
  };

  const toggleAll = () => {
    selected = allSelected ? new Set() : new Set(items.map((i) => i.id));
  };

  const removeSelected = async () => {
    if (tab === "pictograms" || selected.size === 0) return;
    const res = await appConfirm({
      title: `${selected.size} Einträge löschen?`,
      message: "Tipp: Deaktivieren blendet Einträge nur aus.",
      buttons: ["yes", "no"],
    });
    if (res !== "yes") return;
    try {
      await store.deleteMasterMany(tab, [...selected]);
      await load();
    } catch (e) {
      Toasts.error(e);
    }
  };

  const restoreDefaults = async () => {
    if (tab === "pictograms") return;
    const res = await appConfirm({
      title: `${TAB_LABEL[tab]}: Standard wiederherstellen?`,
      message: "Alle Einträge dieses Reiters werden durch die mitgelieferten Startwerte ersetzt. Eigene Einträge und Änderungen gehen verloren.",
      buttons: ["yes", "no"],
    });
    if (res !== "yes") return;
    try {
      items = await store.restoreMaster(tab);
      Toasts.message("Startwerte wiederhergestellt");
    } catch (e) {
      Toasts.error(e);
    }
  };
</script>

<div class="d-flex flex-wrap align-items-center gap-2 mb-3">
  <h2 class="h4 mb-0 me-auto"><MdIcon icon="category" /> Stammdaten</h2>
  {#if tab !== "pictograms"}
    {#if auth.isAdmin}<button class="btn btn-outline-secondary" onclick={restoreDefaults}><MdIcon icon="restart_alt" /> Standard wiederherstellen</button>{/if}
  {/if}
</div>

<ul class="nav nav-tabs mb-3">
  {#each TABS as [key, label] (key)}
    <li class="nav-item">
      <button class="nav-link {tab === key ? 'active' : ''}" onclick={() => (tab = key)}>{label}</button>
    </li>
  {/each}
</ul>

{#if tab === "pictograms"}
  <PictogramManager />
{:else}
  <form class="input-group mb-3" onsubmit={add}>
    <input class="form-control" placeholder="Neuer Eintrag" bind:value={newName} />
    {#if grouped}
      <input class="form-control" placeholder={GROUP_HINT[tab]} list="item-groups" bind:value={newGroup} />
      <datalist id="item-groups">{#each groups as g (g)}<option value={g}></option>{/each}</datalist>
    {/if}
    <button class="btn btn-success" disabled={!newName.trim()}><MdIcon icon="add" /> Hinzufügen</button>
  </form>

  {#if items.length}
    <div class="d-flex align-items-center gap-2 mb-2 px-3">
      <input class="form-check-input mt-0" type="checkbox" checked={allSelected} onchange={toggleAll} aria-label="alle auswählen" />
      <span class="small text-secondary me-auto">{selected.size ? `${selected.size} ausgewählt` : "alle auswählen"}</span>
      {#if selected.size}
        <button class="btn btn-sm btn-outline-danger" onclick={removeSelected}><MdIcon icon="delete" /> Ausgewählte löschen ({selected.size})</button>
      {/if}
    </div>
  {/if}

  <ul class="list-group">
    {#each items as item, idx (item.id)}
      <li class="list-group-item d-flex flex-wrap gap-2 align-items-center {item.active ? '' : 'opacity-50'}">
        <input class="form-check-input mt-0" type="checkbox" checked={selected.has(item.id)} onchange={() => toggle(item.id)} aria-label="auswählen" />
        <input class="form-control form-control-sm" style="flex: 1 1 12rem" bind:value={item.name} onchange={() => update(item)} aria-label="Name" />
        {#if grouped}
          <input class="form-control form-control-sm" style="max-width: 10rem" placeholder="Gruppe" list="item-groups" bind:value={item.group} onchange={() => update(item)} aria-label="Gruppe" />
        {/if}
        <div class="form-check form-switch mb-0" title="aktiv">
          <input class="form-check-input" type="checkbox" bind:checked={item.active} onchange={() => update(item)} aria-label="aktiv" />
        </div>
        <div class="btn-group btn-group-sm">
          <button class="btn btn-outline-secondary" onclick={() => move(idx, -1)} title="nach oben"><MdIcon icon="arrow_upward" /></button>
          <button class="btn btn-outline-secondary" onclick={() => move(idx, 1)} title="nach unten"><MdIcon icon="arrow_downward" /></button>
          <button class="btn btn-outline-danger" onclick={() => remove(item)} title="löschen"><MdIcon icon="delete" /></button>
        </div>
      </li>
    {/each}
  </ul>
{/if}
