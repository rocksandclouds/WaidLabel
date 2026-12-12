<script lang="ts">
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import { appConfirm } from "$/stores/confirm";
  import { Toasts } from "$/utils/toasts";
  import { store } from "../core/datastore";
  import PictogramManager from "../components/PictogramManager.svelte";
  import type { MasterItem, MasterKind, Recipe } from "../core/types";

  type Tab = MasterKind | "recipes" | "pictograms";
  const TABS: [Tab, string][] = [
    ["species", "Tierarten"],
    ["cut", "Zuschnitte"],
    ["sausage_type", "Wurstsorten"],
    ["sausage_style", "Zubereitungen"],
    ["recipes", "Zutaten-Rezepte"],
    ["pictograms", "Piktogramme"],
  ];

  let tab = $state<Tab>("species");
  let items = $state<MasterItem[]>([]);
  let recipes = $state<Recipe[]>([]);
  let newName = $state("");
  let newGroup = $state("");

  const groups = $derived([...new Set(items.map((i) => i.group).filter(Boolean))] as string[]);

  const load = async () => {
    try {
      if (tab === "pictograms") return;
      if (tab === "recipes") recipes = await store.listRecipes();
      else items = await store.listMaster(tab, true);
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
    if (tab === "recipes" || tab === "pictograms" || !newName.trim()) return;
    try {
      await store.createMaster(tab, { name: newName.trim(), group: tab === "cut" ? newGroup.trim() || null : null });
      newName = "";
      await load();
    } catch (err) {
      Toasts.error(err);
    }
  };

  const update = async (item: MasterItem) => {
    if (tab === "recipes" || tab === "pictograms") return;
    try {
      await store.updateMaster(tab, item.id, { name: item.name, active: item.active, group: item.group || null });
    } catch (e) {
      Toasts.error(e);
      await load();
    }
  };

  const remove = async (item: MasterItem) => {
    if (tab === "recipes" || tab === "pictograms") return;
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
    if (tab === "recipes" || tab === "pictograms") return;
    const j = idx + dir;
    if (j < 0 || j >= items.length) return;
    [items[idx], items[j]] = [items[j], items[idx]];
    try {
      await store.reorderMaster(tab, items.map((i) => i.id));
    } catch (e) {
      Toasts.error(e);
    }
  };

  const addRecipe = async () => {
    try {
      recipes = [...recipes, await store.createRecipe({ sausage_type: "", sausage_style: "", ingredients: "" })];
    } catch (e) {
      Toasts.error(e);
    }
  };

  const updateRecipe = async (r: Recipe) => {
    try {
      await store.updateRecipe(r.id, { sausage_type: r.sausage_type, sausage_style: r.sausage_style, ingredients: r.ingredients });
    } catch (e) {
      Toasts.error(e);
    }
  };

  const removeRecipe = async (r: Recipe) => {
    const res = await appConfirm({ title: "Rezept löschen?", buttons: ["yes", "no"] });
    if (res !== "yes") return;
    try {
      await store.deleteRecipe(r.id);
      recipes = recipes.filter((x) => x.id !== r.id);
    } catch (e) {
      Toasts.error(e);
    }
  };
</script>

<h2 class="h4 mb-3"><MdIcon icon="category" /> Stammdaten</h2>

<ul class="nav nav-tabs mb-3">
  {#each TABS as [key, label] (key)}
    <li class="nav-item">
      <button class="nav-link {tab === key ? 'active' : ''}" onclick={() => (tab = key)}>{label}</button>
    </li>
  {/each}
</ul>

{#if tab === "pictograms"}
  <PictogramManager />
{:else if tab === "recipes"}
  <p class="small text-secondary">Zutaten werden im Bratwurst-Wizard automatisch übernommen, wenn Sorte und Zubereitung passen.</p>
  {#each recipes as r (r.id)}
    <div class="card mb-2">
      <div class="card-body py-2">
        <div class="row g-2 mb-2">
          <div class="col-sm-5"><input class="form-control form-control-sm" placeholder="Sorte (z. B. Reh)" bind:value={r.sausage_type} onchange={() => updateRecipe(r)} /></div>
          <div class="col-sm-5"><input class="form-control form-control-sm" placeholder="Zubereitung" bind:value={r.sausage_style} onchange={() => updateRecipe(r)} /></div>
          <div class="col-sm-2 text-end"><button class="btn btn-sm btn-outline-danger" onclick={() => removeRecipe(r)}><MdIcon icon="delete" /></button></div>
        </div>
        <textarea class="form-control form-control-sm" rows="2" placeholder="Zutaten" bind:value={r.ingredients} onchange={() => updateRecipe(r)}></textarea>
      </div>
    </div>
  {/each}
  <button class="btn btn-success" onclick={addRecipe}><MdIcon icon="add" /> Rezept hinzufügen</button>
{:else}
  <form class="input-group mb-3" onsubmit={add}>
    <input class="form-control" placeholder="Neuer Eintrag" bind:value={newName} />
    {#if tab === "cut"}
      <input class="form-control" placeholder="Gruppe (z. B. Keule)" list="cut-groups" bind:value={newGroup} />
      <datalist id="cut-groups">{#each groups as g (g)}<option value={g}></option>{/each}</datalist>
    {/if}
    <button class="btn btn-success" disabled={!newName.trim()}><MdIcon icon="add" /> Hinzufügen</button>
  </form>

  <ul class="list-group">
    {#each items as item, idx (item.id)}
      <li class="list-group-item d-flex gap-2 align-items-center {item.active ? '' : 'opacity-50'}">
        <input class="form-control form-control-sm" bind:value={item.name} onchange={() => update(item)} aria-label="Name" />
        {#if tab === "cut"}
          <input class="form-control form-control-sm" style="max-width: 10rem" placeholder="Gruppe" list="cut-groups" bind:value={item.group} onchange={() => update(item)} aria-label="Gruppe" />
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
