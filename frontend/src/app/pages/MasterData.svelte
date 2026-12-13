<script lang="ts">
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import { appConfirm } from "$/stores/confirm";
  import { Toasts } from "$/utils/toasts";
  import { store } from "../core/datastore";
  import PictogramManager from "../components/PictogramManager.svelte";
  import AppModal from "$/components/basic/AppModal.svelte";
  import { formatWeight } from "../core/placeholders";
  import { ingredientsFromAmounts, ingredientsFromRecipe, parseAmount, totalGrams } from "../core/recipe";
  import type { MasterItem, MasterKind } from "../core/types";

  type Tab = MasterKind | "pictograms";
  const TABS: [Tab, string][] = [
    ["species", "Tierarten"],
    ["cut", "Zuschnitte"],
    ["sausage_type", "Wurstsorten"],
    ["sausage_style", "Zubereitungen"],
    ["pictograms", "Piktogramme"],
  ];

  let tab = $state<Tab>("species");
  let items = $state<MasterItem[]>([]);
  let selected = $state<Set<number>>(new Set());
  let editing = $state<MasterItem | null>(null);
  let editName = $state("");
  let editRows = $state<{ name: string; amount: string }[]>([]);
  const editTotal = $derived(totalGrams(editRows.map((r) => ({ name: r.name, grams: parseAmount(r.amount) }))));
  let newName = $state("");
  let newGroup = $state("");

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
      const created = await store.createMaster(tab, {
        name: newName.trim(),
        group: tab === "cut" ? newGroup.trim() || null : null,
      });
      newName = "";
      await load();
      // neue Zubereitung: gleich die Zutaten erfassen
      const fresh = items.find((i) => i.id === created.id);
      if (tab === "sausage_style" && fresh) startEdit(fresh);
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
        recipe: item.recipe?.length ? item.recipe : null,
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

  const startEdit = (item: MasterItem) => {
    editing = item;
    editName = item.name;
    editRows = (item.recipe ?? []).map((r) => ({ name: r.name, amount: r.grams !== null ? String(r.grams) : "" }));
    if (editRows.length === 0) editRows = [{ name: "{sorte}", amount: "" }];
  };

  const saveEdit = async () => {
    if (!editing || !editName.trim()) return;
    editing.name = editName.trim();
    if (editRows.some((r) => r.amount.trim() && parseAmount(r.amount) === null)) {
      Toasts.error("Menge nicht erkannt – Angabe in g je kg, z. B. 500");
      return;
    }
    editing.recipe = editRows
      .filter((r) => r.name.trim())
      .map((r) => ({ name: r.name.trim(), grams: parseAmount(r.amount) }));
    await update(editing);
    editing = null;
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
    <button class="btn btn-outline-secondary" onclick={restoreDefaults}><MdIcon icon="restart_alt" /> Standard wiederherstellen</button>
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
  {#if tab === "sausage_style"}
    <p class="small text-secondary">
      Jede Zubereitung hat ein Rezept mit Mengen je 1 kg. Im Bratwurst-Wizard wird es auf die Gesamtmenge der
      Charge hochgerechnet; <code>{"{sorte}"}</code> steht für die gewählte Wurstsorte. Bearbeiten über den Stift.
    </p>
  {/if}
  <form class="input-group mb-3" onsubmit={add}>
    <input class="form-control" placeholder="Neuer Eintrag" bind:value={newName} />
    {#if tab === "cut"}
      <input class="form-control" placeholder="Gruppe (z. B. Keule)" list="cut-groups" bind:value={newGroup} />
      <datalist id="cut-groups">{#each groups as g (g)}<option value={g}></option>{/each}</datalist>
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
        {#if tab === "sausage_style"}
          <button class="btn btn-link text-start text-decoration-none text-body p-0 wl-style" onclick={() => startEdit(item)}>
            <div class="fw-semibold">{item.name}</div>
            <div class="small text-secondary text-truncate">
              {item.recipe?.length ? ingredientsFromRecipe(item.recipe, "{sorte}") : "kein Rezept hinterlegt"}
            </div>
          </button>
        {:else}
          <input class="form-control form-control-sm" style="flex: 1 1 12rem" bind:value={item.name} onchange={() => update(item)} aria-label="Name" />
        {/if}
        {#if tab === "cut"}
          <input class="form-control form-control-sm" style="max-width: 10rem" placeholder="Gruppe" list="cut-groups" bind:value={item.group} onchange={() => update(item)} aria-label="Gruppe" />
        {/if}
        <div class="form-check form-switch mb-0" title="aktiv">
          <input class="form-check-input" type="checkbox" bind:checked={item.active} onchange={() => update(item)} aria-label="aktiv" />
        </div>
        <div class="btn-group btn-group-sm">
          {#if tab === "sausage_style"}
            <button class="btn btn-outline-secondary" onclick={() => startEdit(item)} title="bearbeiten"><MdIcon icon="edit" /></button>
          {/if}
          <button class="btn btn-outline-secondary" onclick={() => move(idx, -1)} title="nach oben"><MdIcon icon="arrow_upward" /></button>
          <button class="btn btn-outline-secondary" onclick={() => move(idx, 1)} title="nach unten"><MdIcon icon="arrow_downward" /></button>
          <button class="btn btn-outline-danger" onclick={() => remove(item)} title="löschen"><MdIcon icon="delete" /></button>
        </div>
      </li>
    {/each}
  </ul>
{/if}

{#if editing}
  <AppModal title="Zubereitung bearbeiten" onClose={() => (editing = null)} size="lg">
    <div class="mb-3">
      <label class="form-label" for="style-name">Name</label>
      <input id="style-name" class="form-control" bind:value={editName} />
    </div>
    <div class="form-label">Rezept – Mengen je 1 kg Wurstmasse</div>
    <ul class="list-group mb-2">
      {#each editRows as row, idx (idx)}
        <li class="list-group-item d-flex gap-2 align-items-center">
          <input class="form-control form-control-sm" bind:value={row.name} placeholder="Zutat" aria-label="Zutat" />
          <div class="input-group input-group-sm" style="max-width: 9rem">
            <input
              class="form-control {row.amount.trim() && parseAmount(row.amount) === null ? 'is-invalid' : ''}"
              inputmode="decimal"
              bind:value={row.amount}
              placeholder="ohne"
              aria-label="Menge je kg" />
            <span class="input-group-text">g</span>
          </div>
          <button class="btn btn-sm btn-outline-danger" title="entfernen" onclick={() => editRows.splice(idx, 1)}><MdIcon icon="delete" /></button>
        </li>
      {/each}
    </ul>
    <div class="d-flex align-items-center gap-2 mb-2">
      <button class="btn btn-sm btn-outline-secondary" onclick={() => editRows.push({ name: "", amount: "" })}><MdIcon icon="add" /> Zutat</button>
      <span class="ms-auto small {Math.abs(editTotal - 1000) > 50 && editTotal > 0 ? 'text-warning-emphasis' : 'text-secondary'}">
        Summe: {formatWeight(editTotal) || "–"} von 1 kg
      </span>
    </div>
    <div class="form-text">
      <code>{"{sorte}"}</code> wird im Wizard durch die Wurstsorte ersetzt (bei „Reh/Wildschwein“ hälftig aufgeteilt).
      Leere Menge = Zutat ohne Mengenangabe (z. B. Gewürze). Vorschau:
      {ingredientsFromAmounts(editRows.filter((r) => r.name.trim()).map((r) => ({ name: r.name, grams: parseAmount(r.amount) })))}
    </div>
    {#snippet footer()}
      <button class="btn btn-secondary" onclick={() => (editing = null)}>Abbrechen</button>
      <button class="btn btn-success" disabled={!editName.trim()} onclick={saveEdit}><MdIcon icon="save" /> Speichern</button>
    {/snippet}
  </AppModal>
{/if}

<style>
  .wl-style {
    flex: 1 1 14rem;
    min-width: 0;
  }
</style>