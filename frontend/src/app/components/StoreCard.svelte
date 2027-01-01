<script lang="ts">
  /** Ein eigenes Lager: Name, Freigaben und Orte */
  import { untrack } from "svelte";
  import MdIcon from "$/components/basic/MdIcon.svelte";
  import { appConfirm } from "$/stores/confirm";
  import { Toasts } from "$/utils/toasts";
  import { store } from "../core/datastore";
  import type { Member, ShareLevel, StorageLocation, Store } from "../core/types";

  interface Props {
    data: Store;
    /** alle Plätze; hier erscheinen die dieses Lagers */
    places: StorageLocation[];
    /** die anderen Benutzer */
    members: Member[];
    /** nach jeder Änderung neu laden */
    onChange: () => Promise<void>;
  }
  let { data, places, members, onChange }: Props = $props();

  // bearbeitbare Kopien: bei einem Fehler lädt onChange den Stand vom Server neu
  let locations = $state<StorageLocation[]>([]);
  let name = $state("");
  $effect(() => {
    const own = places.filter((l) => l.store_id === data.id && l.id > 0);
    const current = data.name;
    untrack(() => {
      locations = own.map((l) => ({ ...l }));
      name = current;
    });
  });
  let newNames = $state({ storage: "", external: "" });

  const ALL_LEVELS: [ShareLevel | "", string][] = [
    ["", "niemand (nur ich)"], ["view", "alle dürfen ansehen"], ["take", "alle dürfen ansehen, entnehmen und einlagern"],
  ];

  const ALL_SECTIONS = [
    {
      key: "storage", external: false, title: "Lagerorte", placeholder: "z. B. Kühlschrank Keller",
      text: "Hier wird der Bestand geführt. Liegt eine Packung länger als angegeben, wird sie markiert (leer = keine Warnung).",
    },
    {
      key: "external", external: true, title: "Externe Empfänger", placeholder: "z. B. Name des Freundes",
      text: "Abgegebene Packungen werden vermerkt, der Bestand dort aber nicht geführt.",
    },
  ] as const;
  // Externe gehören zum eigenen Hauptlager; in weiteren nur zeigen, was es dort schon gibt
  const sections = $derived(ALL_SECTIONS.filter((s) => !s.external || data.main || locations.some((l) => l.external)));

  const saveStore = (patch: Partial<Store>) => {
    const { share_all, shares } = data;
    return run(() => store.updateStore(data.id, { name: data.name, share_all, shares, ...patch }));
  };
  const rename = () => {
    const value = name.trim();
    if (!value) name = data.name;
    else if (value !== data.name) void saveStore({ name: value });
  };
  const levelOf = (id: string): ShareLevel | "" => data.shares.find((s) => s.user_id === id)?.level ?? "";
  const share = (id: string, level: ShareLevel | "") =>
    saveStore({ shares: [...data.shares.filter((s) => s.user_id !== id), ...(level ? [{ user_id: id, level }] : [])] });

  const removeStore = async () => {
    const res = await appConfirm({ title: `„${data.name}“ löschen?`, message: "Das Lager verschwindet samt seinen Orten, auch für alle, für die es freigegeben ist.", buttons: ["yes", "no"] });
    if (res === "yes") await run(() => store.deleteStore(data.id));
  };

  const run = async (action: () => Promise<unknown>) => {
    try {
      await action();
    } catch (e) {
      Toasts.error(e);
    }
    await onChange();
  };

  const add = (e: Event, key: "storage" | "external") => {
    e.preventDefault();
    const name = newNames[key].trim();
    if (!name) return;
    return run(async () => {
      await store.createLocation({ name, external: key === "external", max_age_days: null, active: true, store_id: data.id });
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

<div class="card mb-4">
  <div class="card-header d-flex gap-2 align-items-center">
    <MdIcon icon="inventory_2" />
    <input class="form-control fw-semibold" maxlength="100" aria-label="Name des Lagers" bind:value={name} onchange={rename} />
    {#if !data.main}
      <button class="btn btn-outline-danger" title="Lager löschen" aria-label="Lager löschen" onclick={removeStore}><MdIcon icon="delete" /></button>
    {/if}
  </div>
  <div class="card-body">
    <section class="mb-4">
      <h4 class="h6 mb-1">Freigabe</h4>
      {#if members.length}
        <p class="small text-secondary mb-2">
          Wer sieht, was hier liegt? {data.main ? "Übergeben kann dir jeder etwas, auch ohne Freigabe." : ""}
        </p>
        <select class="form-select mb-2" aria-label="Freigabe für alle" bind:value={() => data.share_all ?? "", (v) => void saveStore({ share_all: v || null })}>
          {#each ALL_LEVELS as [value, label] (value)}<option {value}>{label}</option>{/each}
        </select>
        {#if data.share_all !== "take"}
          <ul class="list-group">
            {#each members as m (m.id)}
              <li class="list-group-item d-flex flex-wrap gap-2 align-items-center">
                <span class="me-auto"><MdIcon icon="person" /> {m.display_name}</span>
                <select class="form-select form-select-sm w-auto" aria-label="Freigabe für {m.display_name}" bind:value={() => (data.share_all && levelOf(m.id) === "view" ? "" : levelOf(m.id)), (v) => void share(m.id, v)}>
                  <option value="">{data.share_all ? "nur ansehen" : "kein Zugriff"}</option>
                  {#if !data.share_all}<option value="view">nur ansehen</option>{/if}
                  <option value="take">auch entnehmen und einlagern</option>
                </select>
              </li>
            {/each}
          </ul>
        {/if}
      {:else}
        <p class="small text-secondary mb-0">Sobald es weitere Benutzer gibt, kannst du das Lager hier für sie freigeben.</p>
      {/if}
    </section>
    {#each sections as s (s.key)}
      {@const list = locations.filter((l) => l.external === s.external)}
      <section class="mb-3">
        <h4 class="h6 mb-1">{s.title}</h4>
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
  </div>
</div>
