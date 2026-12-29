<script lang="ts">
  import { onMount } from "svelte";
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import { appConfirm } from "$/stores/confirm";
  import { Toasts } from "$/utils/toasts";
  import { store } from "../core/datastore";
  import type { StorageLocation } from "../core/types";

  let locations = $state<StorageLocation[]>([]);
  let newNames = $state({ storage: "", external: "" });

  const SECTIONS = [
    {
      key: "storage", external: false, title: "Lagerorte", placeholder: "z. B. Kühlschrank Keller",
      text: "Hier wird der Bestand geführt. Liegt eine Packung länger als angegeben, wird sie markiert (leer = keine Warnung).",
    },
    {
      key: "external", external: true, title: "Externe Empfänger", placeholder: "z. B. Name des Freundes",
      text: "Abgegebene Packungen werden vermerkt, der Bestand dort aber nicht geführt.",
    },
  ] as const;

  const load = async () => {
    try {
      locations = await store.listLocations();
    } catch (e) {
      Toasts.error(e);
    }
  };
  onMount(load);

  const run = async (action: () => Promise<unknown>) => {
    try {
      await action();
    } catch (e) {
      Toasts.error(e);
    }
    await load();
  };

  const add = (e: Event, key: "storage" | "external") => {
    e.preventDefault();
    const name = newNames[key].trim();
    if (!name) return;
    return run(async () => {
      await store.createLocation({ name, external: key === "external", max_age_days: null, active: true });
      newNames[key] = "";
    });
  };

  const update = ({ id, name, external, max_age_days, active }: StorageLocation) =>
    run(() => store.updateLocation(id, { name, external, max_age_days: max_age_days || null, active }));

  const remove = async (loc: StorageLocation) => {
    const res = await appConfirm({ title: `„${loc.name}“ löschen?`, message: "Tipp: Deaktivieren blendet nur aus.", buttons: ["yes", "no"] });
    if (res === "yes") await run(() => store.deleteLocation(loc.id));
  };

  const move = (list: StorageLocation[], idx: number, dir: -1 | 1) => {
    const ids = list.map((l) => l.id);
    [ids[idx], ids[idx + dir]] = [ids[idx + dir], ids[idx]];
    return run(() => store.reorderLocations(ids));
  };
</script>

{#each SECTIONS as s (s.key)}
  {@const list = locations.filter((l) => l.external === s.external)}
  <section class="mb-4">
    <h3 class="h6 mb-1">{s.title}</h3>
    <p class="small text-secondary mb-2">{s.text}</p>
    <form class="input-group mb-2" onsubmit={(e) => add(e, s.key)}>
      <input class="form-control" maxlength="100" placeholder={s.placeholder} aria-label="Neu: {s.title}" bind:value={newNames[s.key]} />
      <button class="btn btn-success" disabled={!newNames[s.key].trim()}><MdIcon icon="add" /> Hinzufügen</button>
    </form>
    <ul class="list-group">
      {#each list as loc, idx (loc.id)}
        <li class="list-group-item d-flex flex-wrap gap-2 align-items-center {loc.active ? '' : 'opacity-50'}">
          <input class="form-control form-control-sm" style="flex: 1 1 12rem" maxlength="100" aria-label="Name" bind:value={loc.name} onchange={() => update(loc)} />
          {#if !s.external}
            <div class="input-group input-group-sm" style="width: 10.5rem" title="Alterswarnung">
              <span class="input-group-text">max.</span>
              <input class="form-control" type="number" min="1" step="1" placeholder="–" aria-label="Alterswarnung in Tagen" bind:value={loc.max_age_days} onchange={() => update(loc)} />
              <span class="input-group-text">Tage</span>
            </div>
          {/if}
          <div class="form-check form-switch mb-0" title="aktiv">
            <input class="form-check-input" type="checkbox" aria-label="aktiv" bind:checked={loc.active} onchange={() => update(loc)} />
          </div>
          <div class="btn-group btn-group-sm">
            <button class="btn btn-outline-secondary" title="nach oben" aria-label="nach oben" disabled={idx === 0} onclick={() => move(list, idx, -1)}><MdIcon icon="arrow_upward" /></button>
            <button class="btn btn-outline-secondary" title="nach unten" aria-label="nach unten" disabled={idx === list.length - 1} onclick={() => move(list, idx, 1)}><MdIcon icon="arrow_downward" /></button>
            <button class="btn btn-outline-danger" title="löschen" aria-label="löschen" onclick={() => remove(loc)}><MdIcon icon="delete" /></button>
          </div>
        </li>
      {/each}
    </ul>
  </section>
{/each}
